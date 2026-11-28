"""Bringing data from older versions into the current storage (used by the admin command)."""
from typing import Callable

from ..repositories import legacy as repo
from . import accounts, projects


def get_or_create_account(email: str, name: str, ask_password: Callable[[], str]) -> tuple[dict, str]:
    """The account for this email: existing one, copied from the old database (same password), or new.
    Returns (account, how): how is 'existing', 'old-database' or 'new'."""
    email = accounts.normalize_email(email)
    user = accounts.get_by_email(email)
    if user:
        return user, "existing"
    old = repo.find_user(email)
    if old:
        return accounts.create_with_hash(email, name or old["name"], old["password_hash"]), "old-database"
    return accounts.sign_up(email, name, ask_password(), accepted_terms=False), "new"


def import_ads(owner_id: int) -> dict:
    """Puts every old-style ad (a folder with project.json, not yet in the database) under owner_id."""
    report = {"imported": [], "skipped": 0, "unreadable": []}
    for pid, f, state in repo.project_files():
        if projects.exists(pid):
            report["skipped"] += 1
            continue
        if state is None:
            report["unreadable"].append(str(f))
            continue
        state["id"] = pid
        state.setdefault("created", f.stat().st_mtime)
        projects.import_state(state, owner_id)
        report["imported"].append((pid, state.get("name", "")))
    report["interrupted_fixed"] = projects.recover_interrupted() if report["imported"] else 0
    return report
