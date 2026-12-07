# The Makefile: short commands

## What it is
`make` is a small tool, installed on almost every Linux and Mac machine, that runs commands written in a file
called `Makefile`. Each command has a short name (a **target**):

```make
test-back: ## backend tests (pytest)
	cd backend && $(PY) -m pytest -q -p no:cacheprovider
```

Typing `make test-back` runs the line under it. `make` alone lists every target with its description (the text
after `##`).

## Why we have one
- **Shorter:** `make dev` instead of two terminals, `cd backend`, activating the virtual environment,
  `python run.py`, `cd frontend`, `npm run dev`.
- **The same commands for everyone:** you, a new developer, the server, and CI (the automatic checks on GitHub)
  all run the same `make check`. If it passes on your machine, it passes there.
- **Fewer mistakes:** `make deploy` always pulls, rebuilds and restarts in the right order, with
  `--remove-orphans`, which is easy to forget.

## The commands
| Command | What it does |
|---|---|
| `make` | lists the commands |
| `make install` | creates `backend/.venv`, installs the Python and npm packages, copies `.env.example` to `.env` if there is none |
| `make dev` | backend (8000) + frontend (5173) in one terminal |
| `make backend` / `make frontend` | one server only |
| `make test`, `make test-back`, `make test-front` | the tests |
| `make typecheck`, `make build` | the frontend type check, the production build |
| `make check` | everything that must pass before a pull request: tests + build |
| `make clean` | deletes caches and build output (`__pycache__`, `.pytest_cache`, `frontend/dist`) |
| `make cli ARGS="list-users"` | the admin commands (`make cli ARGS=--help` lists them) |
| `make up`, `make down`, `make ps` | Docker: start with a rebuild, stop, see what runs |
| `make logs` / `make logs S=backend` | follow the logs of everything / of one service |
| `make deploy` | on the server: `git pull`, rebuild, restart |
| `make backup` | the database into `backups/chouflyad-<date>.sql` (ignored by git: copy it off the server) |
| `make cli-docker ARGS="list-users"` | the admin commands inside the running backend container |

**Passing values:** `make logs S=backend`, `make cli ARGS="give-pack --email a@b.c --pack starter"`.
**Another Python:** `make test-back PY=/path/to/python` (by default `backend/.venv` if it exists, else `python3`).

## How `make dev` runs two servers in one terminal
It starts both in the background, then waits:
- **`Ctrl+C`** stops both;
- **if one crashes** (for example port 8000 is already taken), the other is stopped too, and `make` shows the
  error, so you never have half the app running without noticing.

## Things to know
- **Recipe lines start with a tab**, not spaces. With spaces, `make` fails with "missing separator".
- **`.PHONY`** lists the targets that are names of commands, not files. Without it, a file called `test` in the
  folder would make `make test` do nothing ("up to date").
- **`$$`** in a Makefile is a single `$` for the shell (`$(...)` belongs to make itself).
- **Windows** has no `make` by default. The README keeps the normal commands; on Windows use those, or WSL.

## Words to know
| Word | Meaning |
|---|---|
| Target | the name after `make` (`dev`, `test`) |
| Recipe | the commands under a target |
| Prerequisite | targets run first: `check: test build` runs the tests, then the build |
| Phony target | a target that is a command name, not a file to create |
