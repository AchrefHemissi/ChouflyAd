"""Accounts: sign-up, log-in, consent, download my data, delete my account (business rules only)."""
import json
import tempfile
import time
import zipfile
from pathlib import Path

from ..infrastructure import config, security
from ..repositories import media_files
from ..repositories import users as repo
from ..repositories.users import EmailTaken  # noqa: F401  (re-exported for callers)
from . import credits, limits, projects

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


def normalize_email(email: str) -> str:
    return email.strip().lower()


def public(u: dict | None) -> dict | None:
    """What the app may show about an account."""
    if u is None:
        return None
    return {"id": u["id"], "email": u["email"], "name": u["name"], "created_at": u["created_at"],
            "terms_accepted": u["terms_accepted_at"] is not None, "voice_consent": u["voice_consent_at"] is not None,
            "is_admin": u["email"].lower() in config.ADMIN_EMAILS}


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
    return repo.set_password_hash(normalize_email(email), security.hash_password(password))


# ---------------------------------------------------------------- consent
def give_consent(uid: int, kind: str) -> dict:
    return public(repo.set_timestamp(uid, CONSENT_COLUMNS[kind], time.time()))


# ---------------------------------------------------------------- my data
def export_zip(uid: int) -> Path:
    """Builds a zip with the account, each ad's progress and all its files. The caller deletes it after sending."""
    u = repo.get(uid)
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
