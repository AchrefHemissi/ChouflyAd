"""Accounts: sign-up, log-in, consent, download my data, delete my account (business rules only)."""
import json
import logging
import tempfile
import time
import zipfile
from pathlib import Path

import itsdangerous

from ..infrastructure import config, mailer, security
from ..repositories import media_files
from ..repositories import users as repo
from ..repositories.users import EmailTaken  # noqa: F401  (re-exported for callers)
from . import background, credits, emails, limits, projects

log = logging.getLogger("choufly.accounts")

CONSENT_COLUMNS = {"terms": "terms_accepted_at", "voice": "voice_consent_at"}


class BadCredentials(Exception):
    pass


class TooManyAttempts(Exception):
    """Too many wrong passwords: `params` says how long to wait ({"wait": seconds, "minutes"})."""

    def __init__(self, params: dict):
        super().__init__("too_many_attempts")
        self.params = params


class BadPassword(Exception):
    pass


class AdsBusy(Exception):
    pass


class BadResetLink(Exception):
    """The "choose a new password" link was changed, has expired, or was already used."""


def normalize_email(email: str) -> str:
    return email.strip().lower()


def public(u: dict | None) -> dict | None:
    """What the app may show about an account."""
    if u is None:
        return None
    return {"id": u["id"], "email": u["email"], "name": u["name"], "created_at": u["created_at"],
            "terms_accepted": u["terms_accepted_at"] is not None, "voice_consent": u["voice_consent_at"] is not None,
            "is_admin": u["email"].lower() in config.ADMIN_EMAILS,
            "password_changed_at": u.get("password_changed_at")}    # the login cookie compares it (deps.session_user)


# ---------------------------------------------------------------- reading
def get(uid: int) -> dict | None:
    return public(repo.get(uid))


def get_by_email(email: str) -> dict | None:
    return public(repo.get_by_email(normalize_email(email)))


def list_users() -> list[dict]:
    return repo.list_with_ad_counts()


# ---------------------------------------------------------------- sign-up / log-in / password
def sign_up(email: str, name: str, password: str, accepted_terms: bool) -> dict:
    now = time.time()
    user = public(repo.insert(normalize_email(email), name, security.hash_password(password), now,
                              now if accepted_terms else None))
    credits.give_trial(user["id"])      # the free trial: TRIAL_CREDITS credits, watermark on the video
    return user


def create_with_hash(email: str, name: str, password_hash: str) -> dict:
    """For admin tools: create an account with an existing password hash (e.g. from an older version)."""
    return public(repo.insert(normalize_email(email), name, password_hash, time.time(), None))


def log_in(email: str, password: str, client_key: str) -> dict:
    """Checks the password, counting the wrong ones (services/limits.py). Raises TooManyAttempts or BadCredentials."""
    email = normalize_email(email)
    tries = limits.login_tries(email, client_key)
    if wait := tries.blocked():
        raise TooManyAttempts(wait)
    user, pw_hash = repo.get_password_hash(email)
    if not user:
        security.burn_time(password)   # same timing for unknown emails
    if not user or not security.verify_password(password, pw_hash):
        tries.wrong()
        raise BadCredentials()
    tries.right()
    return public(user)


def check_password(email: str, password: str) -> bool:
    _, pw_hash = repo.get_password_hash(normalize_email(email))
    return bool(pw_hash) and security.verify_password(password, pw_hash)


def set_password(email: str, password: str) -> bool:
    """A new password: the other devices are logged out, and any reset link already sent stops working."""
    return repo.set_password_hash(normalize_email(email), security.hash_password(password), time.time())


# ---------------------------------------------------------------- forgot password
# The link carries the account, the moment its password last changed and a deadline, signed with SECRET_KEY:
#   - nobody can make one or change it;
#   - it works once: using it changes the password, so the moment it carries no longer matches;
#   - it expires: a deadline ("valid until"), so a clock going back never extends or breaks it (see #14).
# Nothing is stored for it. The token goes after a "#" in the link: browsers never send that part to the server,
# so it never lands in nginx's logs; the page reads it and sends it once, with the new password.

def _reset_signer() -> itsdangerous.URLSafeSerializer:
    return itsdangerous.URLSafeSerializer(config.SECRET_KEY, salt="password-reset")


def _password_moment(u: dict) -> float:
    return u.get("password_changed_at") or 0.0


def reset_link(u: dict) -> str:
    deadline = int(time.time()) + config.RESET_LINK_MINUTES * 60
    token = _reset_signer().dumps({"u": u["id"], "p": _password_moment(u), "d": deadline})
    return f"{config.APP_URL}/reset-password#{token}"


def ask_password_reset(email: str, lang: str) -> None:
    """Emails a link only if this email has an account. The caller answers the same either way, and just as
    fast: the email goes out from a helper thread, so the answer's speed doesn't tell who has an account."""
    u = repo.get_by_email(normalize_email(email))
    if not u:
        log.info("password reset asked for an email with no account: nothing sent")
        return
    msg = emails.password_reset(lang, u["name"], reset_link(u), config.RESET_LINK_MINUTES)
    log.info("password reset link sent user=%s", u["id"])
    background.start(background.to_thread(mailer.send, u["email"], msg["subject"], msg["text"], msg["html"]))


def reset_password(token: str, password: str) -> dict:
    """Sets the new password if the link is good. Raises BadResetLink. Returns the account, to log in with."""
    try:
        data = _reset_signer().loads(token)
        uid, moment, deadline = int(data["u"]), float(data["p"]), int(data["d"])
    except (itsdangerous.BadData, KeyError, TypeError, ValueError):
        raise BadResetLink()
    u = repo.get(uid)
    if time.time() > deadline or not u or _password_moment(u) != moment:
        raise BadResetLink()                       # expired, account gone, or the link was already used
    repo.set_password_hash(u["email"], security.hash_password(password), time.time())
    log.info("password reset done user=%s", uid)
    return public(repo.get(uid))


# ---------------------------------------------------------------- consent
def give_consent(uid: int, kind: str) -> dict:
    return public(repo.set_timestamp(uid, CONSENT_COLUMNS[kind], time.time()))


# ---------------------------------------------------------------- my data
def export_zip(uid: int) -> Path:
    """Builds a zip with the account, each ad's progress and all its files. The caller deletes it after sending."""
    u = {k: v for k, v in repo.get(uid).items() if k != "password_changed_at"}    # nothing about the password
    tmp = tempfile.NamedTemporaryFile(prefix="choufly-export-", suffix=".zip", dir=config.DATA_DIR, delete=False)
    tmp.close()
    path = Path(tmp.name)
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("account.json", json.dumps(u, ensure_ascii=False, indent=2))
        z.writestr("credits.json", json.dumps({**credits.status(uid), "history": credits.history(uid)},
                                              ensure_ascii=False, indent=2))
        z.writestr("README.txt", "chouflyAd data export\n\naccount.json: your account\n"
                   "credits.json: your credit packs and the credits each step used\n"
                   "ads/<id>/progress.json: each ad (script, scenes, statuses)\n"
                   "ads/<id>/...: the ad's photos, recordings, images, clips and videos\n")
        for pid in projects.ids_for(uid):
            state = projects._for_viewer(projects.public_state(projects.load(pid)))   # as the app shows it: no provider costs or internal errors
            z.writestr(f"ads/{pid}/progress.json", json.dumps(state, ensure_ascii=False, indent=2))
            for f, rel in media_files.list_files(pid, skip_dirs={"tmp"}, skip_names={"project.json"}):
                z.write(f, f"ads/{pid}/{rel}")
    return path


def delete_account(uid: int, password: str) -> None:
    """Deletes the account, every ad and every file. Raises TooManyAttempts, BadPassword or AdsBusy."""
    tries = limits.delete_account_tries(uid)
    if wait := tries.blocked():
        raise TooManyAttempts(wait)
    u = repo.get(uid)
    if not u or not check_password(u["email"], password):
        tries.wrong()
        raise BadPassword()
    tries.right()
    ids = projects.ids_for(uid)
    if any(projects.is_busy(projects.load(pid)) for pid in ids):
        raise AdsBusy()
    for pid in ids:
        projects.delete_project(pid)
    repo.delete(uid)
