"""Admin commands.  python -m app.cli <command> --help

  import-legacy --email you@x.com   put every ad made with an older version under this account
  create-user   --email you@x.com   create an account (asks for the password)
  reset-password --email you@x.com  set a new password
  list-users                        accounts and how many ads each has
"""
import argparse
import getpass
import json
import sqlite3
import sys
import time

from . import config, db, security
from .schemas import EMAIL_RE
from .services import store, users


def _ask_password() -> str:
    while True:
        pw = getpass.getpass("New password (8+ characters): ")
        if len(pw) < 8:
            print("Too short, try again.")
            continue
        if getpass.getpass("Repeat it: ") != pw:
            print("They don't match, try again.")
            continue
        return pw


def _legacy_hash(email: str) -> tuple[str, str] | None:
    """(name, password_hash) for this email in the database used before this version, if any."""
    if not config.LEGACY_DB_PATH.is_file():
        return None
    try:
        con = sqlite3.connect(config.LEGACY_DB_PATH)
        row = con.execute("SELECT name, password_hash FROM users WHERE email = ?", (email,)).fetchone()
        con.close()
        return (row[0], row[1]) if row else None
    except sqlite3.Error:
        return None


def _get_or_create(email: str, name: str = "") -> dict:
    email = email.strip().lower()
    user = users.get_by_email(email)
    if user:
        print(f"Using the existing account {email}.")
        return user
    old = _legacy_hash(email)
    if old:
        print(f"Account {email} found in the old database: same password as before.")
        return users.create(email, name or old[0], old[1])
    print(f"No account {email} yet. Creating it.")
    return users.create(email, name, security.hash_password(_ask_password()))


def cmd_import_legacy(a) -> int:
    user = _get_or_create(a.email, a.name)
    found = sorted(config.MEDIA_DIR.glob("*/project.json"))
    imported = skipped = broken = 0
    for f in found:
        pid = f.parent.name
        if store.exists(pid):
            skipped += 1
            continue
        try:
            state = json.loads(f.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            print(f"  ! could not read {f}, skipped")
            broken += 1
            continue
        state["id"], state["owner_id"] = pid, user["id"]
        state.setdefault("created", f.stat().st_mtime)
        store.insert(state)
        store.ensure_media_dirs(pid)
        print(f"  + {pid}  {state.get('name', '')}")
        imported += 1
    print(f"\nDone: {imported} ad(s) imported into {user['email']}, {skipped} already in the database"
          + (f", {broken} unreadable" if broken else "") + ".")
    if imported:
        n = store.recover_interrupted()
        if n:
            print(f"{n} of them had a step still marked 'running'; it's now marked interrupted so you can redo it.")
        print("The old project.json files were left in place as a backup; the app no longer reads them.")
    return 0


def cmd_create_user(a) -> int:
    try:
        u = users.create(a.email, a.name, security.hash_password(_ask_password()))
    except users.EmailTaken:
        print("An account with this email already exists.")
        return 1
    print(f"Created {u['email']} (id {u['id']}).")
    return 0


def cmd_reset_password(a) -> int:
    if not users.get_by_email(a.email):
        print("No account with this email.")
        return 1
    users.set_password(a.email, security.hash_password(_ask_password()))
    print("Password changed.")
    return 0


def cmd_list_users(_) -> int:
    rows = users.list_with_counts()
    if not rows:
        print("No accounts yet.")
    for r in rows:
        when = time.strftime("%Y-%m-%d", time.localtime(r["created_at"]))
        print(f"{r['id']:>4}  {r['email']:<40} {r['ads']:>3} ad(s)   created {when}   {r['name']}")
    return 0


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="python -m app.cli", description="chouflyAd admin commands")
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("import-legacy", help="put every ad made with an older version under this account")
    s.add_argument("--email", required=True)
    s.add_argument("--name", default="")
    s.set_defaults(fn=cmd_import_legacy)
    s = sub.add_parser("create-user", help="create an account")
    s.add_argument("--email", required=True)
    s.add_argument("--name", default="")
    s.set_defaults(fn=cmd_create_user)
    s = sub.add_parser("reset-password", help="set a new password for an account")
    s.add_argument("--email", required=True)
    s.set_defaults(fn=cmd_reset_password)
    sub.add_parser("list-users", help="accounts and their number of ads").set_defaults(fn=cmd_list_users)
    a = p.parse_args(argv)
    if getattr(a, "email", None) and not EMAIL_RE.match(a.email.strip()):
        print("That email address doesn't look valid.")
        return 2
    db.migrate()
    return a.fn(a)


if __name__ == "__main__":
    sys.exit(main())
