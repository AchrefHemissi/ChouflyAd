# Data and privacy

Where everything is saved, how to import older ads, and what is kept about users.

[← Back to the README](../README.md)

## Data and privacy

### Where things are saved

| What | Where | Notes |
|---|---|---|
| Accounts, and every ad's progress (script, scenes, statuses, costs) | the database: `backend/data/chouflyad.db` (SQLite) on your computer, PostgreSQL on a server | the schema is created and upgraded automatically at startup (Alembic migrations) |
| Photos, recordings, AI voices, images, clips, final videos | `backend/projects/<ad id>/` (the media folder, `MEDIA_DIR`) | the database stores only the paths |

Back up **both** together. To delete an ad, hover over its card in the app and click the ✕: its database row and
media folder are removed, and this can't be undone.

If the server stops while something is generating, that step is marked **"Interrupted, try again"** at the next start.

### Bring the ads you made before under your account

Ads made with an older version (before this storage) are only folders with a `project.json`. Import them once:

```bash
python -m app.cli import-legacy --email you@example.com      # or: make cli ARGS="import-legacy --email you@example.com"
```

- If you already had an account with that email, it keeps the **same password**. If not, the command creates the
  account and asks for a password.
- Every old ad goes under that email. Running it again skips ads already imported. The old `project.json` files stay
  as a backup.

Other admin commands: `python -m app.cli list-users`, `create-user --email …`, `reset-password --email …`.

### Users' data and privacy

- **Consent:** sign-up requires accepting the terms and privacy policy; the first recording asks the user to confirm
  the voice is theirs (or that they have written permission). Both are saved with a date. The server refuses
  recordings without it. Accounts created before this (or with `create-user` / `import-legacy`) are asked to accept
  the terms once when they open the app.
- **Download my data:** account menu › *Mon compte* › *Télécharger mes données*: a zip with the account, each ad's
  progress and all its files.
- **Delete my account:** same window; needs the password, removes the account, every ad and every file from your
  server. Copies already sent to fal.ai / ElevenLabs / Anthropic follow those companies' own retention rules.
- **Legal pages:** `/privacy` and `/terms`, in French, English and Arabic. They are **drafts**: fill in every
  highlighted `[à compléter]` (legal name, address, contact email, host, retention times, prices…), remove the red
  "provisional" note, and have a Tunisian lawyer review them before opening to the public (Organic Law 2004-63, INPDP).
- **Logs** contain IP addresses; the Docker setup keeps at most 3 × 10 MB of app logs.
