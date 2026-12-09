# avaibe · LinkedIn Intelligence

> **Two repositories.** This one is the backend (Django API, the `server` folder on the laptop). The screens are in
> **avaibe-linkedin-frontend** (the `frontend` folder). Paths such as `server/` and `frontend/` refer to those two
> folders side by side, as on the laptop.

A web app for companies to grow **relevant LinkedIn reach** for their company page: who sees the posts (its
target market, decision-makers, target industries; set per company in Settings → Market), what to post next, a publishing queue with approval, and leads.

| Part | Stack | Folder |
|---|---|---|
| Backend | Python · Django 6 · Django REST Framework · PostgreSQL | `server/` |
| Frontend | React · Vite · Tailwind v4 · shadcn/ui · React Query | `frontend/` |

**Before changing anything, read [CLAUDE.md](CLAUDE.md) (the rules) and [docs/architecture.md](docs/architecture.md)
(where code goes).** Sign-in, roles and the auth tables: [docs/auth.md](docs/auth.md). Hosting: [DEPLOY.md](DEPLOY.md).
LinkedIn API versions: [docs/linkedin-api-versions.md](docs/linkedin-api-versions.md).

## Run it on the laptop (Windows)

From the folder above `server/` and `frontend/`:

```powershell
.\start-dev.ps1
```

It opens two windows: the API on port 8002 and the React app on **http://localhost:5175**. The database screens (staff
only) are at http://localhost:5175/admin/.

### First-time setup

1. **PostgreSQL** (18). Create the database:
   ```powershell
   & "C:\Program Files\PostgreSQL\18\bin\psql.exe" -U postgres -c "CREATE DATABASE avaibe_django_test2;"
   ```
2. **Backend**
   ```powershell
   cd server
   python -m venv .venv
   .\.venv\Scripts\pip install -r requirements-dev.txt    # runtime + lint + dead-code check
   copy .env.example .env                                 # then fill in DATABASE_URL and DJANGO_SECRET_KEY
   .\.venv\Scripts\python manage.py migrate
   ```
3. **Frontend**: `cd frontend` then `npm install`.
4. Open the app and **Create an account**. Without a mail server, local development shows the confirmation link on
   screen. To give the already-imported AVAIBE company its first owner instead:
   `.\.venv\Scripts\python manage.py create_owner --company avaibe --email you@avaibe.com --name "First Last"`.

### Commands (in `server/`)

| What | Command |
|---|---|
| API | `.\.venv\Scripts\python manage.py runserver 127.0.0.1:8002` |
| Database changes after editing models | `.\.venv\Scripts\python manage.py makemigrations` then `migrate` |
| Database screens (/admin) for an existing account | `.\.venv\Scripts\python manage.py grant_staff you@company.com` |
| Tests (SQLite; never touches your `.env` database) | `.\.venv\Scripts\python manage.py test` |
| Lint (same as CI) | `.\.venv\Scripts\ruff check .` |
| Mock LinkedIn API + demo page (development only) | `$env:MOCK_LINKEDIN="1"` before `runserver`, then `manage.py seed_demo_linkedin`. To try Connect against the mock: `LINKEDIN_AUTH_BASE` = the mock's address, any `LINKEDIN_CLIENT_ID`/`SECRET`, and a `TOKEN_ENCRYPTION_KEY` (see .env.example) |

## What it does

- **LinkedIn API:** `python manage.py linkedin_tokens` connects a page with tokens a page admin made in LinkedIn's
  developer portal (when the person running the app isn't a page admin); otherwise Settings → General → Connect.

- **Data:** a page connected to LinkedIn (Settings → General) syncs its posts, their numbers, page totals per day and
  demographics from LinkedIn's API every few hours while the app is in use (one full sync a day, quick ones between;
  Settings → LinkedIn shows the API calls against LinkedIn's daily limits). Pages without a connection import
  LinkedIn's page exports (content, followers, visitors) or CSV. Posts get snapshots at
  1h, 6h, 24h, 48h and 7d; page totals per day; follower and visitor demographics.
- **Relevant reach:** target-market, target-industry and decision-maker shares of each post's and the page's audience (shares are
  minimums; dimensions are never added together).
- **Dashboard and Data:** KPIs against the previous period, best posts, formats, posts per week, audience.
- **Suggestions:** each says what, when and for whom, why (evidence from your data), how it can help or hurt reach,
  confidence and how to measure it. Claude adds strategy ideas and brand trends on request.
- **Calendar:** posts, planned posts, the public holidays of the company's target countries (from the `holidays`
  library; extra countries' holidays as notes), events, and the best posting times per day.
- **Publishing queue:** draft → approved (for a planned time) → posted. Text, image, link and poll posts go out by
  themselves at the planned time (when approved with "Post automatically", the default) or with **Post now** (also
  from a Claude idea: Review & post); carousels and videos show a reminder, are posted on LinkedIn by hand and
  **marked as posted** with the link. Either way the post is tracked under the same ID (P-0042). Posting needs the
  page connected to LinkedIn with posting allowed, and scheduled posting needs the outside timer (DEPLOY.md).
- **Create post:** an editor with a LinkedIn-style preview, carousel builder, and Claude's review and chat.
- **Leads and sales:** a leads log (business facts only, no personal details), pipeline and results by post.
- **Brand:** knowledge base for Claude, competitors.
- **Accounts:** real sign-in (email + password, or Microsoft), self-service sign-up with email confirmation, one
  company per person, an Owner and admins, invitations, transfer of ownership, deleting your account. See docs/auth.md.
- **Time zones:** analysis, dates and posting slots use the company's time zone (Settings → Market); each person can
  show times in the company's zone, their device's or UTC.

## Definitions

- **Engagements** = reactions + comments + reposts + clicks; **engagement rate** = engagements ÷ impressions
- **Click rate** = clicks ÷ impressions
- **Labels** = percentile within the page's own history (cut-offs editable in Settings)
- **Trend** = change vs the previous period beyond the threshold (default ±10%)
