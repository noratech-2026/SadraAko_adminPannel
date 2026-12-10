# CLAUDE.md — sadra-ako-admin (back office BFF)

Staff panel only. Contract: `../sadra-ako/README-SadraAko-Django-Architecture.md` (§ admin BFF) and ADR 0001/0002
in the core repo.

## Non-negotiable

1. **No models, no migrations, no database credentials.** `DATABASES = {}`. All data via the core internal API
   (`apps/core_api/client.py`). Need a new field or rule? Change the core (with its approval gates), not this repo.
2. **The core decides.** Views only render and translate core errors (403 → denied page, 409/422 → toast).
   Navigation hiding is a convenience; never rely on it for security.
3. **Tokens never reach the browser.** They live in the Redis session; `/me` is loaded on every request so
   revocation is immediate.
4. **UI parity** with the prototype `/admin` (visual reference). Same design system and markup; HTMX + small
   vanilla JS (`static/js/admin.js`). React only as an island (core ADR 0009). No Django-admin look.
5. Report honestly: commands run, real results, what was not verified.

Learnings (HTMX redirects, toasts, throttled login in tests, dev cache): core
`.claude/references/project-learnings.md`. What is next and what to read first: core `docs/roadmap.md`.

## Commands

```bash
uv run pytest && uv run ruff check . && uv run ruff format --check . && uv run python manage.py check
npm run build
make up   # core stack must be running
```
