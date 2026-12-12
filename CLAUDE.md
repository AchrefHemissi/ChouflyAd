# Rules for writing code in chouflyAd

These rules are strict. Follow them in every change, however small. If a rule blocks what you're asked to do, say
so and ask: don't quietly break it. Why the project is built this way: `docs/decisions/` and `README.md` → "For
developers".

## Before writing code
- Read the code you're changing and the code around it first. Follow the patterns already there; don't bring in
  a new style, library or folder without asking.
- Make the smallest change that does the job. No refactors, renames or "cleanups" that weren't asked for.
- Unsure what the user wants and the code doesn't settle it: ask before writing.

## Git and pull requests
- One branch per ticket, named `feat/<ticket>-<words>` or `fix/<ticket>-<words>`, from the branch the work goes
  into (today: `feat/editor` for the editor epic #44, `main` otherwise). Never commit on `main`.
- Commit messages: one plain sentence saying what changed for the user, ending with the ticket, e.g.
  `Copilot streams its reply as it writes it (#54)`.
- Stage files by name (`git add path/to/file`), never `git add -A` or `git add .`, and check `git status` first.
  Never commit `.env`, `data/`, `projects/`, caches or build output (decision 007).
- `make check` must pass before every commit (backend tests, frontend tests, type check, build).
- Never force-push, never rewrite history that is pushed, never merge a pull request unless the user asks.

## Backend (FastAPI, `backend/app/`)
- Respect the layers: `presentation/` → `services/` → `repositories/` → `infrastructure/`. Each calls only the one
  below. `tests/test_architecture.py` enforces it: if it fails, move the code, never loosen the test.
- A new URL goes in `presentation/routers/`, its rules in `services/`, its storage in `repositories/`. A table
  change needs `infrastructure/models.py` plus an Alembic migration.
- Errors: raise `AppError("short_code", **params)`. Never send a provider's message, a traceback or a key to the
  browser. Every new code gets a translated text `err_<code>` in `frontend/src/lib/texts.ts` (fr, en, ar).
- Request bodies are validated with a schema in `presentation/schemas.py` (lengths, enums, ranges).
- Slow work runs on the job loop (`services/background.py`): `await` inside it, `background.run()` from
  non-async code, `to_thread()` for blocking calls. Never block the loop.
- Every setting lives in `infrastructure/config.py`, read from `.env`, with a safe default and a comment; add it to
  `.env.example` too.

## AI, money and prompts
- Nothing that costs credits or money starts without the user's tap. Paid steps hold credits first, capture them
  only on success, and release them on failure (`services/credits.py`).
- Never pay twice for the same thing: reuse saved answers and files when the inputs haven't changed.
- Prompts stay on the server: never sent to the browser or shown to sellers (#41).
- Tests never call a paid service: they run in `MOCK_MODE`. Calls to real AI services only when the user agrees,
  on a test ad, never on their real account.
- The seller's own words are never rewritten without being asked.

## Frontend (React + TypeScript, `frontend/src/`)
- No hard-coded text in the UI: every string is a key in `lib/texts.ts`, in all three languages (French, English,
  Tunisian Derja in Arabic letters). Write them in plain, short words a seller understands.
- Arabic is right-to-left: use `dir="auto"` on user text and logical CSS (`margin-inline-start`, not `margin-left`).
- Colours, radii and fonts come from the theme variables in `styles/base.css` (`var(--acc)`, `var(--line)`…),
  so light and dark both work. No raw colours.
- Animations stop when `html[data-motion=off]` is set.
- Every button and input has a label a screen reader can read (`aria-label` for icon buttons).
- Ad state goes through the store (`app/ad/store.ts`); API calls through `lib/api.ts`, which shows errors as
  translated toasts.
- `tsc` must pass with no `any` added and no `// @ts-ignore`.

## Tests
- Every change comes with a test that would fail without it: pytest for the backend, vitest for frontend logic.
- A bug fix starts with a test that shows the bug.
- Test names say the behaviour in plain words, e.g. `test_new_scenes_add_up_to_the_length`.
- For screen changes, also look at the page (run it, take a screenshot) before saying it works.

## Code style
- Plain, short names. Comments say *why*, in simple English, not what the next line does.
- Each module starts with a short docstring saying what it is for.
- No dead code, no commented-out code, no unused imports, no `print` debugging left in.
- Keep functions short; when one grows past a screen, split it.

## Security and privacy
- Never print, log or commit secrets. Check a key only by its name or whether it is set.
- Check ownership on every route that reads or changes an ad (`deps.owned_project`).
- Never send users' personal details (name, email) to an outside service.
- Only ask for the data a feature needs.

## When reporting back
- Say what changed, how it was checked, and what was *not* checked. If a test failed or a step was skipped, say so.
