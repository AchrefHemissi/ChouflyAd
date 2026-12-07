# 007: Small rules

- **Date:** 2026-12-06 / 2026-12-07
- **Status:** Done

## The container user is `sbou3i`
The backend container doesn't run as `root` (if someone broke in, they would not own the whole container). Its user
is `sbou3i` (uid 1000), first written `Sbou3i`. Some Linux tools reject user names with capital letters, so it was
made all lowercase. The uid stayed 1000, so files already on a server keep the right owner.
The nginx container also runs as a normal user (its "unprivileged" image).

## No cache or build files in git
Never commit files that the computer makes by itself:
- Python: `__pycache__/`, `.pytest_cache/`;
- Node: `node_modules/`, `dist/`, `*.tsbuildinfo`;
- secrets: `.env`;
- local data: `data/`, `backend/projects/`.

They are listed in `.gitignore`. Before every commit, check `git status` and stage files by name, not with
`git add -A`.

**Why:** they are big, they change all the time, they differ between computers, and some contain private data
(customers' photos and voices, keys).

## Copies from before the `backend/` folder keep their data
Older copies of the project kept the database and media at the repository root (`data/`, `projects/`). The backend
now looks in `backend/data` and `backend/projects`.

So nobody "loses" their ads after pulling, the backend keeps using the old folders while they still hold data (and
says so in its log), until they are moved. The command is in the main README, "Updating from an older version". The
old `projects/` folder is git-ignored too, so customers' files can't be committed by accident.
