# Contributing

Thanks for looking. chouflyAd is an open-source workflow for AI video ads in Tunisian Derja, and it changes as the
models do, so improvements to the workflow are the most useful kind: a better model for a step, a sharper prompt rule,
a bug in how a role behaves. [The agents](docs/agents.md) and the [benchmark](docs/benchmark.md) explain what exists.

By contributing you agree that your work is released under the [AGPL-3.0](LICENSE) and that you keep your copyright.

## Run it

Test mode is free and needs no keys:

```bash
make install    # Python and npm packages, .env from .env.example
make dev        # backend on 8000, frontend on 5173
make check      # every test, the type check and the build: the same as CI
```

Python 3.12, Node 22 and FFmpeg. Windows and real mode (with your own provider keys): [setup guide](docs/setup.md).

## Before you open a pull request

1. **One change per branch**, from `main`: `feat/<words>` or `fix/<words>`. Never commit to `main`.
2. **`make check` passes.** CI runs the same checks on every pull request.
3. **A test that would fail without your change.** A bug fix starts with a test that shows the bug. Tests never call
   a paid service: they run in `MOCK_MODE`.
4. **Stage files by name**, never `git add .`. Never commit `.env`, `data/`, `projects/`, caches or build output.
5. **One plain sentence** in the commit message and the pull request, saying what changed for the user.

## The rules that matter most

The full list is in [CLAUDE.md](CLAUDE.md) (it is written for AI coding agents, and applies to people too).

- **Keep the layers.** `presentation/` → `services/` → `repositories/` → `infrastructure/`, each calling only the one
  below. `tests/test_architecture.py` enforces it: if it fails, move the code, never loosen the test.
- **Money.** Nothing that costs credits starts without the user's tap. Paid steps hold credits first and release them
  on failure. Never pay twice for the same thing: reuse saved answers when the inputs have not changed.
- **Prompts stay on the server** and are never shown to sellers. The seller's own words are never rewritten unasked.
- **Errors** are `AppError("short_code")` with a translated `err_<code>` text, never a provider's message or a key.
- **UI text** is a key in `frontend/src/lib/texts.ts`, in French, English and Arabic. Arabic is right-to-left.
- **Settings** live in `config.py`, read from `.env`, with a safe default, and are added to `.env.example`.

## Trying a different model

Every AI role is a setting ([the agents](docs/agents.md#try-other-models)). If you change one, run a few real ads
and describe what you saw: cost, quality and what broke. The [example run](docs/example-baggy-ad.md) shows the level of
detail that helps. Please do not use your own face, someone else's voice, or a real person's likeness without their
written permission.

## Security

Do not open a public issue for a vulnerability. Use GitHub's private vulnerability reporting (the repository's
**Security** tab, *Report a vulnerability*). How past audits were done and what is still open:
[docs/security](docs/security/README.md).

## Where things are

[Development guide](docs/development.md) (a tour of the code), [decisions](docs/decisions/) (why it is built this way),
[roadmap](docs/roadmap.md).
