# Backend structure

How the Django backend is organised, where new code goes, and the decisions that shape it. Follow this for every
change. `core/tests/test_architecture.py` checks the rules marked **(tested)** on every test run and in CI, so a
change that breaks them fails the build.

One Django app (`core`) holds the database and all production code, organised in layers. Development-only code is in
a second app (`dev_tools`) that is never installed in production. The app label stays `core`, so table names don't
depend on which file a model lives in.

## Layout

```
config/                     Project wiring, no business logic
  settings/base.py          Shared settings (everything comes from the environment or .env)
  settings/dev.py           manage.py default: DEBUG on, dev_tools installed
  settings/prod.py          gunicorn / Docker / Render: stops at start-up if a required value is missing
  settings/test.py          `manage.py test`: SQLite unless TEST_DATABASE_URL is set
  urls.py                   /admin/, /api/ (and /mock-linkedin/ when MOCK_LINKEDIN=1)

core/
  api/                      HTTP layer: the only code that sees `request`
    urls.py                 Every /api/ route (the paths the React app calls)
    views/<area>.py         Thin views: check access, validate input, call a service, return the response
    errors.py               fail(status, detail), the {"detail": ...} error format; turns AuthError into a reply
    params.py               parse(Schema, body), int_param(), choice_param()
  auth/                     Who is asking and what they may do
    authentication.py       Access-token cookie (DRF authentication); IsSignedIn
    permissions.py          require_superadmin(), check_account(), allowed_account_ids(), default_account_id()
    cookies.py              The access and refresh cookies
    client_ip.py            The visitor's address behind the proxies (TRUSTED_PROXY_COUNT)
    admin_backend.py        Login of the database screens (/admin), with the app's lockout
    middleware.py           Clears the per-request company for settings
  serializers.py            Response shapes for posts and snapshots (post_out, snapshot_out)
  services/                 Business logic: everything the app *does*
    auth/                   Passwords, tokens, sign-in, sign-up, invitations, companies, team, Microsoft sign-in,
                            account deletion, emails, limits on attempts (see docs/auth.md)
    analytics/              performance.py (posts as rows, classification), reports.py (overview, formats, best
                            times, groups, consistency), metrics.py (engagements, rates, audience shares), timing
                            model, segments, similar posts, rule-based suggestions
    ai/                     Claude features: ideas, trends, post assistant, chat, compare, usage, shared context
    imports/                LinkedIn export files, CSV import, Excel plan import
    planner.py              The publishing queue: approve, withdraw, files, Mark as posted
    linkedin_publish.py     Posts a planned text / image / link / poll post on the company page through LinkedIn's
                            Posts API and tracks it in Data: Post now, or publish_due() for scheduled posts (called by
                            the outside timer through POST /api/linkedin/scheduled; each post is tried once only)
    leads.py                Leads: qualification and the rules for saving one
    calendar.py             Content calendar (posts, planned posts and timing advice for a date range)
    calendar_data.py        Calendar dates per country: public holidays from the `holidays` library, plus the app's
                            own periods, events and awareness days
    knowledge.py            Knowledge base: sources, chunks, search
    linkedin_sync.py        Pulling a connected company page from LinkedIn's Community Management API into the app's
                            tables; posts imported from an export earlier are matched, not added again
    linkedin_connection.py  Connecting a page to LinkedIn (OAuth, choosing the page), keeping its tokens fresh, and
                            syncing in a background thread: after connecting, on "Sync now", and when the app opens and
                            the last sync is over 6 hours old (the hosting has no scheduler). The first sync of each UTC
                            day is full (~20 calls); the others are quick (~3 calls: newest posts, fresh posts' numbers)
    linkedin_usage.py       Counting the app's LinkedIn API calls (SyncRun) against LinkedIn's daily limits, which it
                            doesn't report: Settings -> LinkedIn, and pausing automatic syncs (429 today, or over budget)
    settings_store.py       Settings edited on the Settings page, per company (audience, performance, brand, market)
    market.py               A company's market profile, resolved: target countries, industries and cities, time zone,
                            currency, work days, posting hours. Saved values win; empty ones come from the presets
    suggestion_decisions.py The team's current decision per suggestion (Implemented / Later / Not implemented), tidied so
                            suggestions can come back
    suggestion_tracking.py  The lasting record of implemented / not-implemented suggestions: the page's numbers 30 days
                            before and after, and the team's verdict (worked / no change / didn't work)
    topics.py               Tags imported posts with a topic, industry and CTA from the caption, using the company's
                            own topics (market profile)
  schemas/<area>.py         What data is accepted (Pydantic): request bodies, and rows of imported files. One file per
                            view (signin, signup, companies, team, posts, planner...); fields.py has the shared field
                            types and cleaning rules. schemas/__init__.py lists which class is in which file
  integrations/             External APIs. Clients only: no models, no business rules
    claude.py               Anthropic SDK: client(), api_errors(), pricing, token accounting
    microsoft.py            Microsoft Entra ID (MSAL) client
    brevo.py                Sending email through Brevo's API over HTTPS (a Django email backend)
    mail_domain.py          Whether an email's domain can receive mail (DNS)
    linkedin/community_api.py   Community Management API reader (real API or the mock). Its API version and how to
                                move to a newer one: docs/linkedin-api-versions.md
    linkedin/oauth.py           LinkedIn's sign-in (OAuth 2.0): the consent address, code and refresh-token swaps
    linkedin/standardized.py    LinkedIn's fixed codes (company size)
  models/<area>.py          Database models, one file per area; all re-exported from core/models/__init__.py
  common/                   Small helpers with no app dependencies: timeutil.py (UTC storage, the company's local time,
                            posting slots), text.py, crypto.py (LinkedIn tokens encrypted at rest), middleware.py (X-Request-ID and one log line per API call)
  constants/<topic>.py      Fixed values, each list once: post formats, goals, checkpoints, planned statuses, lead
                            sources and stages, page kinds (SHOWN_KINDS), roles, genders, password limit...
                            markets.py: country and industry presets, the only place country or industry values belong
  conf.py                   App configuration read from the environment (API keys, LinkedIn/Microsoft settings)
  management/commands/      create_owner (first owner of an existing company), grant_staff (database screens)
  admin.py                  The database screens (/admin), staff only
  tests/test_<area>.py      Tests, one module per area; factories.py has the shared builders

dev_tools/                  Development only (never installed in production)
  mock_linkedin/            Local stand-in for LinkedIn's API with synthetic data
  management/commands/      seed_demo_linkedin, generate_mock_linkedin, compare_demo
```

## The layer rule (tested)

Imports only point down this list. A layer may use anything below it, never anything above it.

```
api (views, urls)               the only layer that knows about HTTP requests and responses
auth · serializers              who is asking; response shapes
services                        business logic; raises its own errors, never HTTP ones
schemas                         what data is accepted (Pydantic); no logic, no database
integrations                    talk to LinkedIn, Microsoft and Claude; know nothing about our tables
models                          the database
common · conf · constants       helpers, configuration, fixed values
```

What this means in practice:

- **Views stay thin.** A view checks who may do it (`require_superadmin`, `check_account`), validates the input with
  a schema, calls one or more services, and returns the result. Loops over database rows, state changes, parsing or
  calculations belong in a service. Pattern: `core/api/views/planner.py` (view) and `core/services/planner.py`.
- **Services never import from `core.api`, `core.auth` or `core.serializers`** and never call `fail()`. When
  something the user did is wrong, raise a service error and let the view (or `core/api/errors.py`) turn it into
  the HTTP status: `AuthError` (sign-in and team, mapped centrally), `PlannerError`, `LeadError`, `claude.AIError`,
  `PlanFileError`.
- **Only `core/integrations/` talks to external APIs.** Use `claude.client()` and `with claude.api_errors():`,
  `integrations.microsoft.msal_app()`, `community_api.LinkedInAPI`.
- **Fixed values live in `core/constants/` (tested: it imports nothing from the app).** A schema, model or service
  that needs a list of allowed values (formats, statuses, sources, roles...) imports it from there; never type the
  list out again. Schemas turn them into field types once, in `core/schemas/fields.py`.
- **Settings are read in one place (tested).** `core` reads the environment only in `core/conf.py`; Django settings
  live in `config/settings/`. Never `os.environ` / `os.getenv` elsewhere in `core`.
- **`core` never imports `dev_tools` (tested).** Tests may.
- **No dead code (tested).** A function, class or method nothing uses fails the build (vulture). Delete it; don't
  keep it "for later". Git has the history.

## Decisions (tested where marked)

These were decided by the product owner. Changing one is a product decision, not a refactor: ask first.

- **Company pages only.** Founder and personal profiles are hidden everywhere (`SHOWN_KINDS` in
  `core/constants/accounts.py`); rows made earlier are kept but never shown, analysed or reachable through the API.
- **Two roles per company:** one super admin (`companies.super_admin_id`, shown as "Owner") and any number of admins.
  In code the role is always called `superadmin`; "Owner" is only the label on screen.
- **No profile publishing (tested).** Company pages only: since 2026-12-08 the app posts text, image, link and poll
  posts on a connected page (Post now, `linkedin_publish.py`, LinkedIn permission `w_organization_social`), and since
  2026-12-09 by itself at the planned time when approved that way. The host has no scheduler, so cron-job.org calls
  `POST /api/linkedin/scheduled` every 5 minutes with `SCHEDULER_TOKEN`. A scheduled post is claimed before it is sent
  and tried once only (a lost LinkedIn answer must never post it twice); one more than 30 minutes late is not sent and
  is flagged for the team. Carousels and videos are posted on LinkedIn by hand, then marked as posted.
- **People's data is not copied around.** Who did something is a link to the person (`users.id`, `SET_NULL`), never a
  copied email. Emails and addresses used for limits are stored only as keyed hashes (`RateEvent`). A name is stored
  once (`first_name` + `last_name`). Confirmed sign-ups keep no personal details.
- **Every page and knowledge source belongs to a company** (`NOT NULL` in the database).
- **No fake sign-in.** No local mode, no demo login, no sample-data build. Everyone uses a real account.
- **Removed for good (tested):** profile publishing (`LinkedInConnection`, `OAuthState`, member posting), the
  plain-email sign-in log (`LoginAttempt`), the one-off FastAPI import (`import_legacy`).

## Where does my code go?

| I need to... | Put it in |
|---|---|
| Add an API endpoint | a view in `core/api/views/<area>.py` + a route in `core/api/urls.py` + the frontend's `lib/apiConfig.ts` |
| Accept a new request body or file row | a Pydantic class in `core/schemas/<area>.py` (the file named after the view); list it in `core/schemas/__init__.py` |
| Add a fixed list of values (statuses, kinds...) | `core/constants/<topic>.py`; a field type for it in `core/schemas/fields.py` |
| Add or change a table | `core/models/<area>.py`, export it from `core/models/__init__.py`, then `makemigrations` |
| Calculate, decide, import, change state | a function in `core/services/...` |
| Call LinkedIn, Microsoft or Claude | `core/integrations/...` (client code), called from a service |
| Add a Claude feature | a new module in `core/services/ai/` using `core.integrations.claude` |
| Check roles or account access | `require_superadmin()` / `check_account()` in the view |
| Read a new environment variable | `core/conf.py` (app values) or `config/settings/base.py` (Django settings), plus `.env.example` |
| Add something only for local testing or demos | `dev_tools/` |

## Recipe: a new endpoint

Example: `GET /api/posts/<id>/summary`.

1. **Service** (`core/services/<area>.py`): the logic, taking plain values and returning plain data.
   ```python
   def post_summary(post: Post, length: str) -> dict: ...
   ```
2. **Schema** (only for a request body) in `core/schemas/<area>.py`:
   ```python
   class SummaryIn(BaseModel):
       model_config = ConfigDict(extra="forbid")
       length: Literal["short", "long"] = "short"
   ```
3. **View** (`core/api/views/<area>.py`):
   ```python
   @api_view(["POST"])
   def post_summary(request, post_id: int):
       post = _get_post(post_id, request.user)   # 404 if the post's account isn't the person's company's
       body = parse(SummaryIn, request.data)      # 422 with field errors if invalid
       return Response(summaries.post_summary(post, body.length))
   ```
   Company setup (team, pages, settings) also calls `require_superadmin(request.user)` first.
4. **Route** in `core/api/urls.py`: `path("posts/<int:post_id>/summary", posts.post_summary)`.
5. **Test** in `core/tests/test_<area>.py`: make pages with `make_account(...)` and call the endpoint inside
   `with as_owner():` (`core/tests/factories.py`), or sign a real person in with `sign_in(APIClient(), user)`.

Every endpoint must check account access (`check_account`, or a getter that filters by `allowed_account_ids`).
Hiding something in the UI is not access control.

## Recipe: a model change

1. Edit or add the model in `core/models/<area>.py` (and export new ones from `core/models/__init__.py`).
2. `.\.venv\Scripts\python manage.py makemigrations`, then read the generated file. Give it a name that says what
   changes (`0033_remove_profile_publishing`), and a docstring saying why.
3. A migration that changes data and then alters a table in the same run calls
   `schema_editor.execute("SET CONSTRAINTS ALL IMMEDIATE")` on PostgreSQL (see 0033–0037), or PostgreSQL refuses with
   "pending trigger events".
4. Rehearse it on a copy of real data before pushing: restore a dump of the local database into a scratch database,
   run `migrate` against it, and check the result. Pushing runs the migration on the live database at deploy.
5. CI fails if a model change has no migration (`makemigrations --check`).

## Conventions

- **Errors** keep one shape for the React app: `{"detail": "..."}` with the HTTP status. 422 for invalid input, 404
  for things the person may not see (never 403 for those, so nobody can probe which accounts exist).
- **Market**: nothing assumes a country, industry or customer. `market.profile()` resolves the company's market
  (saved values, then presets); analytics, wording and Claude prompts (`ai/context.fill()`) read it. A test fails the build
  on "UAE", "Asia/Dubai" or "AED" outside the presets and the calendar's own dates.
- **Time**: store UTC; dates, "today" and posting slots use the company's time zone and posting hours (its market
  profile), set per request by `market.use_company()` (`core/common/timeutil.py`). API fields say `_local`, never a country.
- **Secrets** only in the environment or `.env` (never committed). New variables go in `.env.example` with a comment.
- **Logging**: `log = logging.getLogger(__name__)`. Every line carries the request ID. Never log tokens, keys,
  emails or other personal data.
- **Claude and LinkedIn calls** happen only when someone clicks something, never on page load. Every Claude call is
  stored as an `AIRun` with tokens and cost, and counts toward the daily limit.
- **Tests replace external APIs** with `mock.patch` on the module function (e.g. `core.integrations.claude.configured`).
  Tests never call real LinkedIn, Microsoft or Anthropic.
- **Docs change with the code.** A change that adds, removes or renames an endpoint, setting, table or rule updates
  this file, `docs/auth.md`, `README.md` or `.env.example` in the same commit.

## Running and checking

```powershell
.\.venv\Scripts\pip install -r requirements-dev.txt
.\.venv\Scripts\python manage.py runserver 127.0.0.1:8002     # dev settings
.\.venv\Scripts\python manage.py test                         # test settings (SQLite), includes the structure tests
.\.venv\Scripts\ruff check .                                  # lint (CI runs the same); --fix sorts imports
```

Before pushing, also run the tests on PostgreSQL (CI does): set `TEST_DATABASE_URL` to a throwaway database on the
local server, e.g. `postgresql://postgres:<password>@localhost:5432/avaibe_ci_check`.

CI (`.github/workflows/ci.yml`) runs on every pull request and push to main: ruff, `manage.py check`, migrations in
sync, the tests on PostgreSQL (with the structure and dead-code checks), and a start-up check of the production
settings.

## Production

- Render runs `gunicorn config.wsgi` with `DJANGO_SETTINGS_MODULE=config.settings.prod` (see `render.yaml`), and
  `migrate` at every start.
- The `Dockerfile` builds the same thing for any container host: non-root user, migrations at start, health check.
- `config/settings/prod.py` refuses to start without `DJANGO_SECRET_KEY`, `DATABASE_URL`, `ALLOWED_HOSTS`,
  `FRONTEND_URL` (https), `EMAIL_HOST` and `DEFAULT_FROM_EMAIL`.
- `GET /api/health` returns 200 when the database is reachable, 503 otherwise. `?whoami=1` shows the address the app
  sees for the caller and the X-Forwarded-For path, to set `TRUSTED_PROXY_COUNT` (see DEPLOY.md).
