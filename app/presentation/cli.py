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
from ..services import accounts, costs, credits, legacy, projects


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


def cmd_compare_lipsync(a) -> int:
    """Same scene, several lip-sync models, one side-by-side video."""
    from ..services import compare
    from ..services.errors import AppError
    if a.list:
        u = _user(a.list)
        if not u:
            print(f"No account with the email {a.list}.")
            return 1
        for s in projects.summaries_for(u["id"]):
            print(f"  {s['id']}  {s['name']}")
        return 0
    if not a.ad:
        print("Give the ad with --ad <id> (see them with --list <your email>).")
        return 1
    try:
        p = projects.load(a.ad)
    except Exception:  # noqa: BLE001
        print(f"No ad with the id {a.ad}. See them with --list <your email>.")
        return 1
    names = list(compare.MODELS)
    if a.models:
        want = [m.strip().lower() for m in a.models.split(",")]
        names = [n for n in names if any(w in n.lower() for w in want)]
    try:
        j = compare.pick_scene(p, a.scene)
        folder = projects.pdir(a.ad) / "compare"
        folder.mkdir(exist_ok=True)
        secs = compare.test_audio(p, j, folder / "voice.mp3")      # local: nothing sent, nothing paid
    except AppError as e:
        print(f"Can't test this ad: {e.code} {e.params or ''}")
        return 1
    est = compare.estimate(secs, names)
    print(f"Ad: {p['name']} · scene {j + 1} · {secs:.1f} s of voice\n")
    for name, usd in est:
        print(f"  {name:<32} ≈ ${usd:.2f}")
    print(f"  {'total':<32} ≈ ${sum(u for _, u in est):.2f}  (billed by fal)\n")
    if not a.yes and input("Go? type yes: ").strip().lower() not in ("yes", "y", "oui"):
        print("Nothing sent.")
        return 0
    print("Sending to every model at once. This can take several minutes…")
    try:
        r = compare.run(a.ad, a.scene, names)
    except AppError as e:
        print(f"Stopped: {e.code} {e.params or ''}")
        return 1
    for name, f, err in r["results"]:
        print(f"  {'✓' if f else '✗'} {name}" + (f"  ({err})" if err else ""))
    if r["video"]:
        print(f"\nSide by side: {r['video']}")
        print(f"Each clip:    {r['folder']}")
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
    s = sub.add_parser("compare-lipsync", help="try several lip-sync models on one scene of an ad, side by side")
    s.add_argument("--ad", help="the ad's id")
    s.add_argument("--scene", type=int, help="the talking scene to test (default: the first one)")
    s.add_argument("--models", help="only these, e.g. 'v2,heygen' (default: all)")
    s.add_argument("--list", metavar="EMAIL", help="list this account's ads and their ids")
    s.add_argument("--yes", action="store_true", help="don't ask before sending")
    s.set_defaults(fn=cmd_compare_lipsync)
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
