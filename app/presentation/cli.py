"""Admin commands (the logic; the entry point is app/cli.py).  python -m app.cli <command> --help

  import-legacy --email you@x.com   put every ad made with an older version under this account
  create-user   --email you@x.com   create an account (asks for the password)
  reset-password --email you@x.com  set a new password
  list-users                        accounts and how many ads each has
  give-pack --email you@x.com --pack agence   give an account a pack of credits (essai, starter, pro, agence)
  credits --email you@x.com         an account's credits and packs
  costs [--days 30]                 what the AI providers cost us, per user
  confirm-costs [--days 2]          check our fal costs against fal's billing records

Presentation layer, like the routers: it only reads input, calls services and prints.
"""
import argparse
import getpass
import sys
import time

from .schemas import EMAIL_RE
from ..services import accounts, costs, credits, legacy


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


def cmd_import_legacy(a) -> int:
    user, how = legacy.get_or_create_account(a.email, a.name, _ask_password)
    print({"existing": f"Using the existing account {user['email']}.",
           "old-database": f"Account {user['email']} found in the old database: same password as before.",
           "new": f"Created the account {user['email']}."}[how])
    r = legacy.import_ads(user["id"])
    for pid, name in r["imported"]:
        print(f"  + {pid}  {name}")
    for f in r["unreadable"]:
        print(f"  ! could not read {f}, skipped")
    print(f"\nDone: {len(r['imported'])} ad(s) imported into {user['email']}, {r['skipped']} already in the database"
          + (f", {len(r['unreadable'])} unreadable" if r["unreadable"] else "") + ".")
    if r["interrupted_fixed"]:
        print(f"{r['interrupted_fixed']} had a step still marked 'running'; it's now marked interrupted so you can redo it.")
    if r["imported"]:
        print("The old project.json files were left in place as a backup; the app no longer reads them.")
    return 0


def cmd_create_user(a) -> int:
    try:
        u = accounts.sign_up(a.email, a.name, _ask_password(), accepted_terms=False)
    except accounts.EmailTaken:
        print("An account with this email already exists.")
        return 1
    print(f"Created {u['email']} (id {u['id']}). They'll be asked to accept the terms when they first open the app.")
    return 0


def cmd_reset_password(a) -> int:
    if not accounts.get_by_email(a.email):
        print("No account with this email.")
        return 1
    accounts.set_password(a.email, _ask_password())
    print("Password changed.")
    return 0


def cmd_list_users(_) -> int:
    rows = accounts.list_users()
    if not rows:
        print("No accounts yet.")
    for r in rows:
        when = time.strftime("%Y-%m-%d", time.localtime(r["created_at"]))
        print(f"{r['id']:>4}  {r['email']:<40} {r['ads']:>3} ad(s)   created {when}   {r['name']}")
    return 0


def _user(email: str) -> dict | None:
    u = accounts.get_by_email(email)
    if not u:
        print(f"No account with the email {email}.")
    return u


def cmd_give_pack(a) -> int:
    u = _user(a.email)
    if not u:
        return 1
    g = credits.give_pack(u["id"], a.pack, source="admin", note=a.note)
    st = credits.status(u["id"])
    print(f"Gave the {a.pack} pack ({g['credits']} credits, valid 12 months) to {u['email']}. "
          f"Balance: {st['balance']} credits ≈ {st['ads_left']} ads.")
    return 0


def cmd_credits(a) -> int:
    u = _user(a.email)
    if not u:
        return 1
    st = credits.status(u["id"])
    print(f"{u['email']}: {st['balance']} credits ≈ {st['ads_left']} ads ({st['held']} set aside for running steps)")
    for g in st["grants"]:
        until = time.strftime("%Y-%m-%d", time.localtime(g["expires_at"]))
        print(f"  {g['pack']:<8} {g['left']:>5}/{g['credits']:<5} {'expired' if g['expired'] else 'until ' + until}  ({g['source']})")
    return 0


def cmd_costs(a) -> int:
    sm = costs.summary(a.days)
    print(f"Last {sm['days']} days: ${sm['total_usd']:.2f} = {sm['total_tnd']:.2f} TND "
          f"(1 $ = {sm['usd_to_tnd']} TND + {sm['bank_fee_pct']}% bank fee). Test mode, not charged: ${sm['test_usd']:.2f}")
    for p in sm["providers"]:
        print(f"  {p['provider']:<11} {p['calls']:>5} calls  ${p['cost_usd']:>8.2f}  confirmed {p['confirmed']}")
    print("Per user:")
    for u in sm["users"]:
        who = u["email"] or "(deleted account)"
        print(f"  {who:<32} {u['ads']:>3} ads {u['calls']:>5} calls  ${u['cost_usd']:>8.2f}  {u['cost_tnd']:>8.2f} TND")
    return 0


def cmd_confirm_costs(a) -> int:
    r = costs.confirm_fal(a.days)
    print(f"Checked {r['checked']} fal calls, confirmed {r['confirmed']}.")
    for d in r["differences"]:
        print(f"  differs: {d['step']} request {d['request_id']}: ours ${d['ours']:.4f}, fal ${d['fal']:.4f}")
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
    s = sub.add_parser("give-pack", help="give an account a pack of credits")
    s.add_argument("--email", required=True)
    s.add_argument("--pack", required=True, choices=sorted(credits.PACKS))
    s.add_argument("--note", default="")
    s.set_defaults(fn=cmd_give_pack)
    s = sub.add_parser("credits", help="an account's credits and packs")
    s.add_argument("--email", required=True)
    s.set_defaults(fn=cmd_credits)
    s = sub.add_parser("costs", help="what the AI providers cost us, per user")
    s.add_argument("--days", type=int, default=30)
    s.set_defaults(fn=cmd_costs)
    s = sub.add_parser("confirm-costs", help="check our fal costs against fal's billing records")
    s.add_argument("--days", type=int, default=2)
    s.set_defaults(fn=cmd_confirm_costs)
    a = p.parse_args(argv)
    if getattr(a, "email", None) and not EMAIL_RE.match(a.email.strip()):
        print("That email address doesn't look valid.")
        return 2
    return a.fn(a)


if __name__ == "__main__":
    sys.exit(main())
