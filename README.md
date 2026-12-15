# ViralPilot AI

AI-powered social media marketing platform for businesses, creators and agencies.
**Current status: Phases 1–7 implemented and verified in mock-first mode.**
Phase 1 (secure workspace foundation), Phase 2 (ad copy generation and approval), Phase 3
(social connections, encrypted credentials, scheduling and publishing simulation), Phase 4
(trend intelligence), Phase 5 (cross-platform analytics), Phase 6 (grounded AI assistant) and
Phase 7 (billing and commercialization) are implemented. Campaign management and notifications are
also live. External integrations remain mock-only until credentials and platform approvals are
available; the UI labels every simulated provider.

- Phase 1: accounts, organizations, roles, invitations, business profiles and admin console.
- Phase 2: product briefs, platform-specific ad variants for Instagram, Facebook, TikTok, X, LinkedIn
  and WhatsApp, editing, approval workflow, asset uploads and monthly AI quotas.
- Phase 3: social account connections, encrypted OAuth credentials, plan-enforced account quotas,
  publishing calendar with month/week/day views, bulk scheduling, idempotent scheduling, retries,
  attempt history, health checks and manual token refresh.
- Phase 4: normalized trend records, deterministic momentum scoring, confidence, filters,
  business-aware recommendations and a trend dashboard.
- Phase 5: analytics ingestion, platform breakdowns, daily trends, post performance, best-time
  windows, audience activity heatmap and CSV exports (Business plan).
- Phase 6: evidence-backed AI marketing assistant over the workspace's own profile, trends,
  analytics, posts and campaigns, with explicit data gaps.
- Phase 7: plan catalog, usage counters, mock checkout, invoices, webhook idempotency and downgrade
  guards; live payments fail explicitly until a Rwanda-compatible provider is configured.
- Campaigns: objective/date-based campaigns, attach publishing jobs, aggregate results and compare
  campaigns.
- Notifications: publishing outcomes, failures, upcoming posts, account disconnects, trend
  discoveries, follower milestones and subscription events, with manager emails.
- Backend: FastAPI + SQLAlchemy + Alembic, 58 automated tests passing.
- Frontend: Next.js 15 App Router + Tailwind CSS, lint/build passing (27 routes), 31 unit/component
  tests (Vitest) and a 5-spec Playwright browser suite.
- CI: GitHub Actions runs backend lint/tests, frontend lint/unit tests/build and the Playwright suite.
- Docs: [Architecture](docs/ARCHITECTURE.md) · [API](docs/API.md) · [Security](docs/SECURITY.md) · [Deployment](docs/DEPLOYMENT.md) · [Status](DEVELOPMENT_STATUS.md)

> **AI provider honesty:** the default provider is a deterministic template engine (`mock-template`),
> not an LLM. Configure `AI_PROVIDER=openai_compatible` with an API key to generate copy with a model.
> The UI labels template mode clearly and never claims model-generated output in either mode.

> **Social provider honesty:** the only working social provider is the local mock
> (`SOCIAL_PROVIDER_MODE=mock`). It exercises the full connect → schedule → publish flow without
> contacting any real network, and the UI labels it as simulation. Live adapters are not implemented
> and fail explicitly instead of pretending to succeed.

> **Trend provider honesty:** the only working trend provider is the deterministic mock
> (`TREND_PROVIDER_MODE=mock`). Signals are synthetic, labeled `is_mock`, and shown as simulation in
> the UI. `live` mode fails explicitly (**503** `trend_provider_not_configured`) until an authorized
> platform API or licensed data provider is connected. Scores describe momentum, not guaranteed
> virality.

> **Analytics provider honesty:** `ANALYTICS_PROVIDER_MODE=mock` returns deterministic synthetic
> snapshots labeled `is_mock`; WhatsApp metrics are unavailable rather than zero. `live` mode fails
> explicitly (**503** `analytics_provider_not_configured`) until platform analytics APIs are approved.
> Best-time windows state whether they use historical performance, audience activity or a general
> rule of thumb, and they are never a guarantee.

> **Assistant provider honesty:** the default assistant is a deterministic evidence builder
> (`mock-evidence`) that cites only workspace data. `AI_PROVIDER=openai_compatible` reuses the
> OpenAI-compatible chat provider for phrasing, but evidence and data-gap rules remain enforced.
> Missing data is reported instead of invented.

> **Billing provider honesty:** `BILLING_PROVIDER_MODE=mock` activates plan changes immediately and
> records a clearly labeled mock invoice; no card is charged. `live` mode fails explicitly with
> **503** `billing_provider_not_configured` until merchant credentials and a Rwanda-compatible
> payment gateway are approved.

---

## What works today

### Authentication & accounts
- Registration with strong-password validation; creates a user, an organization, an owner membership and a FREE subscription atomically.
- Login with bcrypt password verification.
- Short-lived JWT access tokens and opaque, rotating refresh tokens stored as hashes in the database (reuse detection revokes all active refresh tokens for that user).
- Email verification, resend verification, forgot/reset password, change password, logout.
- Active-account enforcement (disabled users are locked out).

### Organizations, roles & team
- Multi-tenant organizations with slug generation; users can belong to several organizations.
- Roles: `OWNER`, `ADMIN`, `MARKETING_MANAGER`, `CONTENT_CREATOR`, `ANALYST`.
- Invitations with expiring single-use tokens, preview page, accept flow and audit trail.
- Last-owner protection and role-rank rules so lower roles cannot escalate privileges.
- Organization settings (name, description, website, country, timezone).
- Team overview with plan-aware member limits.

### Business profiles
- Create, edit, delete business profiles scoped to an organization.
- Industry, country, city, website, target audience, brand tone and description.
- Primary-profile rules and free-plan profile quotas enforced by the backend.
- Plan limits are exposed to the UI so quota messaging is real, not decorative.

### Cross-platform analytics (Phase 5)
- Organization-scoped daily snapshots and per-post engagement metrics through an analytics provider
  abstraction (`mock` by default, explicit live failure).
- Reach, impressions, views, engagement, follower growth, clicks and conversions with visible metric
  availability; unavailable metrics stay `null` and are never coerced to zero.
- Platform breakdowns, daily trend chart, top/bottom post performance, best-time windows with
  basis/confidence/disclaimer, audience activity heatmap and follower milestones.
- Deterministic mock ingestion. WhatsApp metrics are unavailable by design. CSV export requires the
  Business plan; analytics requires Professional or above.

### AI marketing assistant (Phase 6)
- Chat history persisted per organization with USER/ASSISTANT messages, cited evidence, data gaps and
  suggested actions.
- Grounded context from the business profile, connected platforms, trends, analytics snapshots,
  best-time windows, published posts and campaigns.
- Mock evidence provider by default; the optional OpenAI-compatible provider shares the AI
  configuration. Assistant generations are metered as `platform="ASSISTANT"` against the AI quota.
- Plan-gated to Professional+; clearing history is manager-only.

### Campaign management
- Create, edit, pause/complete and delete campaigns with objective, date range, audience, budget,
  currency and notes.
- Attach or detach publishing jobs and aggregate reach, engagement, rate and platform results.
- Compare campaigns side by side; paid ad spend is explicitly excluded from results.

### Billing & subscriptions (Phase 7)
- Plan catalog, subscription state, usage counters (profiles, members, social accounts, AI
  generations), invoices and provider status.
- Owner-only checkout. Mock checkout activates the plan and records a mock paid invoice; the mock
  webhook is idempotent via `(provider, event_id)`.
- Downgrade guard blocks changes that would exceed lower-plan limits (`409 plan_limit_exceeded`).
- Live payments are not enabled; the provider fails explicitly until configured.

### Notifications
- In-app inbox with unread counts, per-item read and mark-all-read; the header bell polls unread
  counts.
- Hooks for publish success/failure, upcoming posts, disconnected accounts, trend discoveries,
  follower milestones and subscription events.
- Manager emails for publishing failures, account disconnects and subscription changes through the
  console/SMTP email backend.

### Dashboard
- Real counts: members, profiles, active invitations and current plan.
- Live AI generation usage for the current month, sourced from metered generation events.
- Onboarding/setup checklist derived from actual account state.
- Module cards for analytics, assistant, campaigns, billing and notifications — all backed by real
  endpoints, with mock providers clearly labeled.

### AI Ad Studio (Phase 2)
- Campaign briefs with product name, description, price, promotion, audience, objective and tone.
- One brief → platform-specific variants for Instagram, Facebook, TikTok, X, LinkedIn and WhatsApp.
- Platform-aware copy limits for headlines, captions, descriptions, CTAs and hashtags; short-video
  scripts for video-capable platforms.
- Editable variants with live character counters, approval and approval-withdrawal, and automatic
  approval reset when copy or the brief changes.
- Creative asset uploads (JPEG/PNG/WebP images, MP4/WebM/MOV video, 20 MB max) with authenticated
  preview/download and deletion.
- Monthly AI generation quota enforced per platform variant; HTTP 402 with a clear upgrade message.
  Deleting a project does not refund usage.
- Provider abstraction: deterministic `mock-template` engine (default, clearly labeled, no network)
  or an optional OpenAI-compatible `/chat/completions` provider configured by the operator.
- Full audit trail for campaign creation, generation, edits, approvals, uploads and deletions.

### Social accounts & publishing (Phase 3)
- Connect Instagram, Facebook, TikTok, X, LinkedIn and WhatsApp accounts through a provider
  abstraction. The default mock provider simulates authorization locally; connections are labeled
  `is_mock` and no real platform is contacted.
- OAuth credentials are encrypted at rest with Fernet (`TOKEN_ENCRYPTION_KEY` required in production)
  and never returned by the API; disconnecting deletes the stored secret.
- Plan-enforced account quotas (FREE = 1). Connections and callbacks are tenant-scoped; roles
  OWNER/ADMIN/MARKETING_MANAGER manage accounts, all members can view.
- Health checks mark accounts `CONNECTED`, `NEEDS_REAUTH` or `ERROR` without fabricating success.
- Manual token refresh (`POST .../{account_id}/refresh`). Mock tokens rotate locally; live providers
  fail explicitly until refresh is implemented.
- Bulk scheduling creates one job per account across up to 20 time slots, with per-slot idempotency.
- Schedule approved ad variants to connected accounts of the same platform, one job per account,
  with client idempotency keys and timezone-aware timestamps.
- In-process publisher worker claims due jobs, records every attempt, retries with exponential
  backoff, and surfaces terminal failures honestly. Live providers fail explicitly until adapters
  are implemented.
- Month calendar in the device timezone, job list, schedule modal, detail view with copy snapshot,
  attempt history, external post ID and cancel/retry actions.
- Full audit trail for connections, disconnections, scheduling, cancellations and retries.

### Trend intelligence (Phase 4)
- Normalized `trend_records` per organization/platform/category plus `trend_observations` history
  snapshots with source, timestamps, data-point counts and confidence.
- Provider abstraction (`app/services/trends/`): deterministic `mock-trends` provider (default,
  clearly labeled, no network) and a `live-trends` stub that fails explicitly until an authorized
  data source exists.
- Momentum scoring combines growth, engagement, search interest when available, consistency,
  freshness and business relevance (primary profile industry/city and recent campaign products).
  Search interest is shown as unavailable, never as zero.
- Business-aware recommendations explain each pick (industry/city match, rising direction,
  unmatched platform, unavailable search interest) and flag whether the platform is connected.
- `/trends` dashboard: provider-mode banner, last-updated timestamp, plan gate with honest upgrade
  messaging, platform/category/direction/search filters, score/confidence/relevance cards,
  momentum-history detail modal and a refresh action for owners, administrators and marketing
  managers.
- Plan feature gate: `trend_intelligence` is included from Professional upward and enforced by the
  backend with HTTP 402; analysts keep read-only access.
- Full audit trail for refreshes (`trends.refreshed`) with provider, platform list and upsert counts.

### Super-admin console
- Platform stats, searchable/paginated organizations and users.
- Enable/disable user accounts.
- Strict `SUPER_ADMIN` guard on the API and in the UI.

### Platform foundations
- Uniform JSON errors (`detail`, `error_type`, optional `errors`), structured logging, audit log.
- Rate limiting on auth endpoints (20/min) and globally (240/min).
- Security headers, CORS allowlist, production-readiness guard for JWT secret/debug mode.
- Alembic migrations for the Phase 1 schema, Phase 2 AI Ad Studio, Phase 3 social/publishing and
  Phase 4 trend tables.
- Console email backend for local development; SMTP backend ready for real delivery.
- Responsive dark/light UI with accessible forms, toasts, modal focus handling and empty states.

## Not implemented yet

All Phase 1–7 product modules are implemented. Remaining work is primarily real integrations and
production hardening:

| Area | Status |
| --- | --- |
| Live social OAuth/publishing adapters | Not implemented; `SOCIAL_PROVIDER_MODE=live` returns 503 |
| Live trend data source + scheduled ingestion | Not implemented; `TREND_PROVIDER_MODE=live` returns 503 |
| Live analytics APIs | Not implemented; `ANALYTICS_PROVIDER_MODE=live` returns 503 |
| Live payments for Rwanda/East Africa | Not implemented; `BILLING_PROVIDER_MODE=live` returns 503 |
| Durable job queue and multi-replica publisher | Pending; in-process worker only |
| Docker build verification, production observability, dependency/secret scanning | Pending |
| Public API and agency/multi-brand enhancements | Future scope |

Mock providers are clearly labeled throughout the UI. AI copy is never auto-published; a manager
must approve it, and scheduled publishing only reaches a real platform once its live adapter exists.

---

## Stack

| Layer | Choice |
| --- | --- |
| Backend | Python 3.12+, FastAPI 0.128, SQLAlchemy 2.0, Alembic, Pydantic 2 |
| Auth | bcrypt, PyJWT, opaque rotating refresh tokens |
| Database | SQLite (dev/tests), PostgreSQL-ready via `DATABASE_URL` |
| Frontend | Next.js 15.5 App Router, React 19, TypeScript 5.9, Tailwind CSS 3.4 |
| UI | lucide-react icons, bespoke component library, CSS-variable theming |
| Rate limiting | slowapi (in-memory; move to Redis for multi-instance deployments) |
| Email | console outbox (dev) / SMTP |
| AI copy | Deterministic template engine (default) or OpenAI-compatible provider |
| AI assistant | Deterministic evidence provider (default) or OpenAI-compatible phrasing provider |
| Analytics | Provider abstraction; deterministic mock snapshots (default) or explicit live-provider stub |
| Billing | Provider abstraction; mock checkout/invoice (default) or explicit live-provider stub |
| Social integrations | Provider abstraction; mock provider (default) or explicit live-provider stub |
| Trend intelligence | Provider abstraction; deterministic mock provider (default) or explicit live-provider stub |
| Secrets at rest | Fernet encryption for OAuth credentials (`TOKEN_ENCRYPTION_KEY`) |
| Scheduling | SQLite-backed jobs + in-process publisher thread with retries (Redis/Celery pending) |
| Media storage | Local filesystem (`UPLOAD_DIR`), served through authenticated API routes |

## Repository layout

```
ViralPilot-AI/
├── backend/
│   ├── alembic/                # migration environment + initial schema
│   ├── app/
│   │   ├── api/
│   │   │   ├── deps.py         # auth, org context, role guards, pagination
│   │   │   └── v1/             # health, auth, users, organizations, invitations, profiles,
│   │   │                       # dashboard, ads, ai, social, publishing, trends, analytics,
│   │   │                       # assistant, campaigns, billing, notifications, admin routers
│   │   ├── core/               # config, database, security, crypto, errors, email,
│   │   │                       # rate limit, plans, logging
│   │   ├── models/             # SQLAlchemy models
│   │   ├── schemas/            # Pydantic request/response contracts
│   │   ├── services/           # auth, organization, business, ads, social, publishing, trends,
│   │   │                       # analytics, assistant, campaign, billing, notification, audit
│   │   │   ├── ai/             # provider interface, template engine, OpenAI-compatible client
│   │   │   ├── analytics/      # provider interface, deterministic mock, live-provider stub
│   │   │   ├── assistant/      # evidence provider, mock + OpenAI-compatible phrasing provider
│   │   │   ├── billing/        # provider interface, mock billing, live-provider stub
│   │   │   ├── social/         # provider interface, mock provider, live-provider stub
│   │   │   └── trends/         # provider interface, mock provider, live-provider stub
│   │   └── main.py
│   ├── tests/                  # 58 pytest tests
│   ├── uploads/                # local ad assets (git-ignored, created on demand)
│   ├── seed.py                 # super admin + optional demo workspace
│   ├── requirements*.txt
│   └── .env.example
├── frontend/
│   ├── src/app/                # App Router pages (public, auth, workspace, studio, social,
│   │                           # publishing, trends, analytics, assistant, campaigns, content,
│   │                           # billing, notifications)
│   ├── src/components/         # UI primitives + app shell + notification bell
│   ├── src/lib/                # API client, auth provider, resources, module helpers, utils
│   ├── src/types/              # TypeScript mirrors of API contracts
│   ├── e2e/                    # Playwright browser specs
│   ├── vitest.config.mts       # Vitest unit/component test config
│   └── .env.local.example
├── docs/                       # architecture, API, security, deployment
├── scripts/                    # PowerShell dev/seed helpers
├── .github/workflows/ci.yml    # lint, tests, build and E2E pipeline
├── docker-compose.yml
├── .env.example                # compose environment template
└── DEVELOPMENT_STATUS.md
```

---

## Quick start (Windows PowerShell)

Prerequisites: Python 3.12+ and Node.js 20+ (verified with Python 3.14 and Node 24).

### 1. Backend

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
Copy-Item .env.example .env
python -c "import secrets; print(secrets.token_urlsafe(48))"
# Paste the output into JWT_SECRET in backend/.env

alembic upgrade head
python seed.py --demo
uvicorn app.main:app --reload --port 8000
```

API: <http://127.0.0.1:8000> · docs: <http://127.0.0.1:8000/docs> · health: `/api/v1/health`.

### 2. Frontend (second terminal)

```powershell
cd frontend
npm install
npm run dev
```

Open <http://localhost:3000>. The Next.js rewrite proxies `/api/v1/*` to
`http://127.0.0.1:8000`; override with `BACKEND_ORIGIN` in `frontend/.env.local` if needed.

### Demo account (`python seed.py --demo`)

| Email | Password |
| --- | --- |
| `demo@viralpilot.ai` | `ViralPilot2026!` |

The demo account is for local development only. Create your own super administrator by setting
`SUPERADMIN_EMAIL` / `SUPERADMIN_PASSWORD` (10+ characters) in `backend/.env` and running
`python seed.py` again.

Billing uses a mock provider locally: plan changes activate immediately and record a mock invoice.
To preview feature-gated modules with the demo workspace, run:

```powershell
python seed.py --demo --plan PROFESSIONAL
```

A fresh `--demo` seed also creates two mock connected accounts, 14 days of labeled analytics
snapshots, audience heatmap slots, two campaigns and sample notifications so Phases 5–7 have visible
data immediately. All seeded metrics are mock data and are labeled as such.

### macOS/Linux

```bash
cd backend
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
cp .env.example .env   # set a JWT_SECRET
alembic upgrade head
python seed.py --demo
uvicorn app.main:app --reload --port 8000
```

Frontend commands are identical.

## Environment variables

Backend (`backend/.env`, see `.env.example`):

| Variable | Purpose |
| --- | --- |
| `ENVIRONMENT`, `DEBUG` | Runtime mode; production refuses default JWT secret or `DEBUG=true` |
| `JWT_SECRET` | Signing key, 16+ chars (32+ required in production) |
| `DATABASE_URL` | `sqlite:///./viralpilot.db` or a PostgreSQL DSN |
| `BACKEND_CORS_ORIGINS` | Comma-separated allowed origins |
| `FRONTEND_BASE_URL` | Used to build email/invitation links |
| `ACCESS_TOKEN_EXPIRE_MINUTES`, `REFRESH_TOKEN_EXPIRE_DAYS` | Token lifetimes |
| `EMAIL_BACKEND`, `SMTP_*`, `EMAIL_FROM` | Console or SMTP delivery |
| `STORAGE_BACKEND` | `local` (default) or `s3` for any S3-compatible bucket (AWS S3, Cloudflare R2, B2, MinIO) |
| `UPLOAD_DIR`, `MAX_UPLOAD_SIZE_MB` | Local ad asset directory (default `uploads`) and per-file limit (default 20) |
| `S3_BUCKET`, `S3_ENDPOINT_URL`, `S3_REGION`, `S3_ACCESS_KEY_ID`, `S3_SECRET_ACCESS_KEY` | Bucket settings used when `STORAGE_BACKEND=s3` |
| `AI_PROVIDER` | `mock` (deterministic template engine, default) or `openai_compatible` |
| `AI_API_BASE`, `AI_API_KEY`, `AI_MODEL` | OpenAI-compatible endpoint, key and model when `AI_PROVIDER=openai_compatible` |
| `AI_TIMEOUT_SECONDS` | Provider request timeout (default 45) |
| `ANALYTICS_PROVIDER_MODE` | `mock` (default, deterministic synthetic snapshots) or `live` (fails explicitly until analytics APIs exist) |
| `BILLING_PROVIDER_MODE` | `mock` (default, immediate local activation + mock invoice) or `live` (fails explicitly until configured) |
| `BILLING_WEBHOOK_SECRET` | Required `X-Mock-Billing-Secret` header for the mock webhook (development default documented in `.env.example`) |
| `TOKEN_ENCRYPTION_KEY` | Fernet key for OAuth credentials; **required in production** (dev derives from `JWT_SECRET`) |
| `SOCIAL_PROVIDER_MODE` | `mock` (default, local simulation) or `live` (fails explicitly until adapters exist) |
| `SOCIAL_STATE_EXPIRE_MINUTES` | OAuth state lifetime (default 15) |
| `TREND_PROVIDER_MODE` | `mock` (default, deterministic synthetic signals) or `live` (fails explicitly until a data source exists) |
| `BACKEND_BASE_URL` | Public API base used for OAuth callback URLs |
| `PUBLISHER_WORKER_ENABLED` | Start the in-process publisher (default true; tests disable it) |
| `PUBLISHER_POLL_SECONDS`, `PUBLISHER_BATCH_SIZE` | Worker polling interval and batch size |
| `PUBLISHING_MAX_ATTEMPTS`, `PUBLISHING_RETRY_BASE_SECONDS`, `PUBLISHING_RETRY_MAX_SECONDS` | Retry policy for publishing jobs |
| `SUPERADMIN_EMAIL`, `SUPERADMIN_PASSWORD` | Optional bootstrap admin for `seed.py` |
| `RATE_LIMIT_AUTH`, `RATE_LIMIT_DEFAULT` | slowapi limits |

Frontend (`frontend/.env.local`, optional):

| Variable | Purpose |
| --- | --- |
| `BACKEND_ORIGIN` | Server-side proxy target (default `http://127.0.0.1:8000`) |
| `NEXT_PUBLIC_API_URL` | API base used by the browser client (default `/api/v1`) |

Never commit `.env` files; only the `*.example` templates are tracked.

**Free-tier testing:** real AI works with any OpenAI-compatible free tier (Groq, Gemini, OpenRouter);
real email works with Brevo/Resend/Gmail SMTP. Example values are commented in `backend/.env.example`.
A full free deployment walkthrough (Vercel + Render + Neon + Cloudflare R2) is in
[docs/DEPLOYMENT.md §10](docs/DEPLOYMENT.md#10-free-tier-demo-deployment-vercel--render--neon--r2).

---

## Testing & quality gates

```powershell
# Backend (from backend/)
.\.venv\Scripts\python.exe -m pytest

# Frontend (from frontend/)
npm run lint
npm run test        # Vitest unit + component tests
npm run build
npm run test:e2e    # Playwright browser suite (starts API + web if not running)
```

The E2E suite needs the Chromium browser once: `npx playwright install chromium`. Locally it reuses
already-running dev servers; in CI it provisions a fresh `e2e.db`, seeds the demo workspace and
starts both servers itself.

Current results: **58 backend tests**, **31 frontend unit/component tests** and **5 Playwright
specs** pass; frontend lint is clean and the production build (27 routes) succeeds. A scripted HTTP
smoke test has verified login, refresh-protected endpoints, signup, profile creation, quota
enforcement (HTTP 402), invitations/preview, admin stats and role denial end-to-end through the
Next.js proxy. Phase 2 was additionally exercised over HTTP: campaign creation, two-platform
generation, variant editing, approval, asset upload/download/delete and project deletion, with usage
cleanup afterwards. Phase 3 is covered by automated tests: mock OAuth and encrypted credentials,
quota enforcement, scheduling validation/idempotency, worker success/retry/failure paths, RBAC and
tenant isolation. Phase 4 is covered by automated tests: plan gating, refresh/scoring/filtering,
observation history, recommendations, read-only analyst access and tenant isolation. Phases 5–7 are
covered by tests for analytics ingestion/reporting, assistant evidence and quota accounting, billing
checkout/webhook idempotency/downgrade guards, campaign lifecycle and results, notification hooks,
bulk scheduling and credential refresh. A 38-check HTTP smoke (run against a fresh database) also
verified campaigns, notifications, bulk scheduling with worker publishing, token refresh, analytics
ingest, trends, assistant and mock billing end-to-end through the API.

GitHub Actions (`.github/workflows/ci.yml`) runs all of the above on every push and pull request:
backend lint/tests, frontend lint/unit tests/build, then the Playwright suite against real servers.

## Docker

Docker files are included. Docker was not available in the development environment used to build
Phases 1–7, so the images have not been built locally — verify them on a Docker-capable machine.
Compose persists SQLite and uploaded ad assets in the `backend_data` volume (`/data`) and passes the
AI, social, trend, analytics, billing and publishing environment variables through from the root
`.env`.

```powershell
Copy-Item .env.example .env
# Set a strong JWT_SECRET in .env
docker compose up --build
```

Frontend: <http://localhost:3000> · API: <http://localhost:8000/docs>. See
[docs/DEPLOYMENT.md](docs/DEPLOYMENT.md) for production guidance.

## Useful scripts

```powershell
.\scripts\dev-backend.ps1     # start API with reload
.\scripts\dev-frontend.ps1    # start Next.js dev server
.\scripts\seed.ps1 --demo     # run the seeder
```

## Documentation

- [Architecture, diagrams and data model](docs/ARCHITECTURE.md)
- [API reference and auth flows](docs/API.md)
- [Security model and production checklist](docs/SECURITY.md)
- [Deployment guide](docs/DEPLOYMENT.md)
- [Development status, known limitations and roadmap](DEVELOPMENT_STATUS.md)
- Interactive OpenAPI: `/docs` (development only)

## Engineering principles

Real data only, backend-enforced business rules, tenant-scoped queries, no simulated provider
success, no secrets in the repository, meaningful errors, responsive and accessible UI, and
documented tradeoffs. Third-party integrations will follow each platform's developer policies.
