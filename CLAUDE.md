# Rules for working on this backend

Read this first, every time. The structure was set up deliberately; keep it that way. Details and recipes are in
[docs/architecture.md](docs/architecture.md); sign-in and roles in [docs/auth.md](docs/auth.md); hosting in
[DEPLOY.md](DEPLOY.md). The product context is [docs/product-brief.md](docs/product-brief.md).

## Where code goes

- Layers, top to bottom: `api` → `auth`, `serializers` → `services` → `schemas` → `integrations` → `models` →
  `common`, `conf`, `constants`. Imports only point down. **Tested** (`core/tests/test_architecture.py`).
- Fixed values (formats, statuses, sources, roles, limits) are written once, in `core/constants/`, and imported from
  there. Schemas live in one file per view; `core/schemas/__init__.py` says which class is where.
- Views are thin: access check, `parse(Schema, ...)`, call a service, return. Logic, loops over rows and state
  changes go in `core/services/`. Services raise their own errors (`AuthError`, `PlannerError`, `LeadError`...),
  never `fail()`.
- External APIs only in `core/integrations/`. Environment variables only in `core/conf.py` (**tested**).
- One place for each thing. Before writing a helper, search for an existing one; if two copies appear, merge them.
- Development-only code lives in `dev_tools/`; `core` never imports it (**tested**).
- No fixed market: a country, time zone, currency, industry or customer name is never written into the code. Read the
  company's market profile (`core/services/market.py`); presets go in `core/constants/markets.py`; Claude prompts use
  `context.fill()` placeholders (**tested**).

## Decisions that are not yours to change

Ask the product owner before touching any of these:

- **Company pages only.** No founder or personal profiles in features, endpoints or screens (`SHOWN_KINDS`).
- **Two roles:** one super admin per company ("Owner" on screen, `superadmin` in code) and admins. No other roles.
- **Posting to LinkedIn: company pages only.** Since 2026-12-08 (asked for by the product owner) the app posts text,
  image, link and poll posts on a connected company page (`linkedin_publish.py`): with Post now, or, since 2026-12-09
  (agreed by the product owner), by itself at the planned time when the post was approved that way. The host has no
  scheduler: an outside timer (cron-job.org) calls `POST /api/linkedin/scheduled`. A scheduled post is tried once
  only, never retried. Carousels and videos are posted by hand and marked as posted. Profile publishing was removed
  for good (**tested**).
- **No fake sign-in, demo login or sample-data mode.**
- **Personal data:** link to people by `users.id`, never copy emails or names into other tables; hash emails and IP
  addresses used for limits; never log personal data, tokens or keys.

## No dead code, no leftovers

- Delete code that nothing uses, in the same change that makes it unused. The dead-code check fails the build
  (**tested**). No commented-out code, no "kept for reference" files, no compatibility shims.
- An endpoint the frontend no longer calls is removed from both repos.
- Docs change with the code: a new or removed endpoint, setting, table or rule updates `docs/architecture.md`,
  `docs/auth.md`, `README.md` or `.env.example` in the same commit.

## Database

- Every model change gets a migration with a clear name and a docstring saying why. Data changes followed by schema
  changes in one migration need `SET CONSTRAINTS ALL IMMEDIATE` on PostgreSQL.
- Rehearse migrations on a copy of real data before pushing: the push runs them on the live database.
- The live database (Neon) holds real customers' data: list rows before deleting anything, never run demo seeds
  against it, never print its connection string.

## Before saying it's done

```powershell
.\.venv\Scripts\ruff check .
.\.venv\Scripts\python manage.py makemigrations --check --dry-run
.\.venv\Scripts\python manage.py test                       # SQLite, includes the structure and dead-code checks
# and on PostgreSQL, as CI does: $env:TEST_DATABASE_URL = "postgresql://...localhost:5432/avaibe_ci_check"
```

Commit and push only when asked. Pushing the backend redeploys the live API (Render) and runs its migrations.
