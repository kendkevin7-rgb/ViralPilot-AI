# Development Status — ViralPilot AI

**Last updated:** 2026-12-15
**Current phase:** Phases 1–7 implemented (mock-first providers; live integrations pending)
**Overall status:** All product modules from the master specification are implemented and verified
against automated tests, including frontend unit/component tests, a Playwright browser suite and a
GitHub Actions CI pipeline. Live social, trend, analytics and payment integrations remain
intentionally explicit 503 failures until credentials/approvals exist; mock providers are labeled in
the UI.

## Verification summary

| Gate | Result |
| --- | --- |
| Backend tests (`pytest`) | **58 passed**, exit 0 |
| Backend lint (`ruff check app tests seed.py`) | All checks passed |
| Frontend lint (`npm run lint`) | No warnings or errors |
| Frontend unit/component tests (`npm run test`, Vitest + Testing Library) | **31 passed** (4 files) |
| Frontend production build (`npm run build`) | Success (27 routes; `/studio/[id]` dynamic) |
| Browser E2E (`npx playwright test`) | **5 passed** (landing, auth guard, login, studio nav, campaigns/notifications) |
| HTTP API smoke against a fresh seeded DB | **38 checks passed** (campaigns, notifications, bulk scheduling, worker, token refresh, analytics, trends, assistant, mock billing) |
| Database migrations (`alembic upgrade head`) | Phase 1–4 schema + `8aef4c3e8fd0` analytics/assistant/billing/campaigns/notifications applied |
| Demo seed (`seed.py --demo`) | Verified on a fresh temporary DB: mock accounts, analytics, campaigns and notifications created |
| CI pipeline (`.github/workflows/ci.yml`) | Backend lint+tests, frontend lint+unit tests+build, then Playwright E2E on push/PR |
| Docker images / compose | **Not built** — Docker unavailable in this environment |

Phase 1 smoke details: demo login, `/auth/me`, organization listing and dashboard; new user
registration; FREE-plan profile creation then quota rejection (HTTP 402); invitation creation with dev
link and public preview validation; super-admin login, `/admin/stats`, `/admin/users` pagination;
non-admin rejection from admin endpoints (403). Refresh-protected routes were exercised through the
Next.js rewrite proxy.

Phase 2 smoke details (live API, cleaned up afterwards): create campaign → generate Instagram + X
variants → verify platform limits and provider labels → edit a variant → approve it (campaign remains
`GENERATED` until all variants are approved) → upload a PNG → download it with auth → delete the asset
→ delete the campaign → confirm usage events were removed for the smoke project. Usage was restored
to 0 and no demo campaigns remain.

## Phase 1 completed

### Backend
- Project structure with routers, services, models, schemas and core modules separated.
- SQLAlchemy models: `User`, `RefreshToken`, `OneTimeToken`, `Organization`,
  `OrganizationMember`, `Invitation`, `Subscription`, `BusinessProfile`, `AuditLog`.
- Alembic environment and initial migration, applied locally.
- Registration/login/logout, JWT access tokens, opaque rotating refresh tokens with reuse detection,
  email verification/resend, forgot/reset/change password.
- Organization listing/settings, member listing and role updates, last-owner protection,
  owner/admin-only invitations, invitation preview/accept, audit logs.
- Business profile CRUD with primary-profile handling and backend plan quotas.
- Dashboard summary with real counts and onboarding checklist.
- Super-admin stats and user/organization management, self-disable protection.
- Uniform error envelope, validation messages, rate limiting, security headers, CORS, structured
  logging, production-readiness checks.
- Console/SMTP email backends; dev-only invite URL when console backend + debug.
- Seed script for super administrator and optional demo workspace.

### Frontend
- Public landing page with honest phase labels and no fabricated metrics.
- Login, register, forgot/reset password and email verification flows.
- Invitation preview/accept page with unauthenticated redirect handling.
- Protected workspace shell with sidebar, organization switcher and sign-out.
- Dashboard, 3-step onboarding, team management, business profile settings, organization settings,
  account settings and super-admin console.
- Typed API client with single-flight token refresh, API error handling, auth provider and resource
  hook.
- Reusable UI primitives (buttons, fields, cards, badges, alerts, modal, toasts, spinner, empty state),
  dark/light theme persisted locally, responsive layout.

### Documentation and infra
- `README.md` with setup, environment and commands.
- `docs/ARCHITECTURE.md`, `docs/API.md`, `docs/SECURITY.md`, `docs/DEPLOYMENT.md`.
- Dockerfiles for backend/frontend, compose file, compose env template, `.dockerignore` files.
- PowerShell helper scripts for running backend/frontend and seeding.

## Phase 2 completed — AI Ad Studio

### Backend
- New enums (`AdPlatform`, `AdObjective`, `AdStatus`, `AdAssetKind`) and models:
  `AdProject`, `AdVariant`, `AdAsset`, `AIUsageEvent`; Alembic revision `167cf47a7ea8`.
- Pydantic contracts for campaign CRUD, generation, variant editing/approval, assets, AI usage and
  provider status.
- Provider abstraction in `app/services/ai/`:
  - `AIProvider`/`AdBrief`/`GeneratedContent` interface with per-platform formats and clipping.
  - `MockTemplateProvider` (`mock-template`): deterministic, tone/objective-aware copy templates,
    clearly identified as **not an LLM**.
  - `OpenAICompatibleProvider`: optional `/chat/completions` client with JSON response validation,
    timeout handling and explicit provider errors. When `AI_PROVIDER=openai_compatible` is set without
    an API key, the system falls back to the template engine and reports the actual provider in
    `/ai/provider` and `/ai/usage`.
  - `build_provider()` selects the provider from environment configuration.
- `ad_service`: campaign CRUD, tenant-scoped lookups, generation, variant editing with platform limits,
  approval/unapproval, status recomputation, asset handling and audit records.
- Quota accounting: one `AIUsageEvent` per generated platform variant; monthly window in UTC; HTTP 402
  `plan_limit_reached` when the plan limit would be exceeded; usage survives campaign deletion.
- Asset storage under `UPLOAD_DIR/<organization>/<project>/` with UUID filenames, MIME allowlist,
  20 MB default limit and authenticated file streaming (never a public static path).
- Dashboard summary now includes live `ai_usage`; `/ai/usage` and `/ai/provider` expose provider state.
- Role enforcement: OWNER/ADMIN/MARKETING_MANAGER/CONTENT_CREATOR can create, edit, generate and
  manage assets; approval requires OWNER/ADMIN/MARKETING_MANAGER; project deletion requires
  OWNER/ADMIN; ANALYST is read-only; non-members get 404.

### Frontend
- `/studio` campaign list with provider/usage banner, honest template-mode messaging, campaign cards
  (status, objective, platforms, variant/asset counts) and a new-campaign modal.
- `/studio/[id]` campaign workspace: brief summary, platform selector with remaining-quota guard,
  generation, editable variant cards with platform character counters, approval controls, asset
  upload/preview/download/delete, brief editing, and delete confirmation.
- Read-only and role-specific UI states, 402 upgrade messaging, provider mode labeling, and toasts
  for every mutation.
- Sidebar “AI Ad Studio” navigation; dashboard live AI usage stat, studio quick actions and Phase 2
  banner; landing page marks the studio live without fabricating metrics.
- Typed studio contracts, `FormData` support in the API client, authenticated blob fetch/download for
  private assets.

### Verification and docs
- `tests/test_ad_studio.py` covers lifecycle, platform limits, editing/approval reset, quota 402,
  upload validation and RBAC/tenant isolation (5 tests; 29 total).
- `ruff` is clean for `app` and `tests`; frontend lint and production build pass.
- README, architecture, API, security, deployment and compose examples updated for Phase 2.

## Phase 3 completed — Social accounts and publishing

### Backend
- New enums (`SocialAccountStatus`, `PublishingStatus`, `PublishingAttemptStatus`) and models:
  `SocialAccount`, `OAuthCredential`, `PublishingJob`, `PublishingAttempt`; Alembic revision
  `9e56d6f6b10e` applied locally.
- Secret encryption in `app/core/crypto.py` using Fernet. `TOKEN_ENCRYPTION_KEY` is required in
  production; development falls back to a key derived from `JWT_SECRET` and logs the tradeoff.
  OAuth tokens are stored only as encrypted payloads and are never returned by the API.
- Social provider abstraction in `app/services/social/`:
  - `MockSocialProvider` (`SOCIAL_PROVIDER_MODE=mock`, default): deterministic local OAuth callback,
    account names branded as demo accounts, `is_mock=true`, health checks and simulated publishing.
    No real platform is contacted.
  - `LiveSocialProvider`: explicitly raises `ProviderNotConfiguredError` for every operation until
    real, policy-compliant platform adapters are implemented. It never fakes success.
  - JWT-signed, expiring OAuth state (`aud=viralpilot-ai-oauth-state`) binds the flow to
    organization, user and platform; the public callback redirects to the frontend with an outcome.
- Plan quotas enforced on connection: `FREE` allows 1 social account; extra connections return
  HTTP 402 `plan_limit_reached`. Disconnected/re-auth accounts free a slot; secrets are deleted on
  disconnect.
- `social_service`: overview, connect start/complete, disconnect, health check, ownership checks and
  audit records. Roles OWNER/ADMIN/MARKETING_MANAGER manage connections; all members may read.
- `publishing_service`: schedule approved variants across connected accounts of the same platform,
  per-account jobs with idempotency (SHA-256 of org + client key + account), list/get/cancel/retry,
  status transitions, attempt history and stale-job recovery. Only approved variants may be
  scheduled; mismatched platforms are rejected.
- In-process publisher worker thread started in the app lifespan (disabled in tests):
  claims due jobs with a conditional status update, publishes through the selected provider,
  records attempts, retries with exponential backoff (`PUBLISHING_MAX_ATTEMPTS`,
  `PUBLISHING_RETRY_BASE_SECONDS`, `PUBLISHING_RETRY_MAX_SECONDS`), and recovers jobs stuck in
  `PUBLISHING` after a crash.
- New endpoints: social overview/connect/disconnect/check, public OAuth callback, publishing
  options/list/create/get/cancel/retry, and `GET /health/ready` with a database probe.
- Publishing roles: OWNER/ADMIN/MARKETING_MANAGER/CONTENT_CREATOR can schedule, cancel and retry;
  ANALYST is read-only; tenant boundaries return 404.
- `tests/test_social_publishing.py` (5 tests) covers mock OAuth + encrypted-at-rest secrets + health/
  disconnect/reconnect, plan quota 402, schedule validation/idempotency/range/cancel/retry, worker
  success/retry/final-failure/manual-retry with fake providers, and RBAC/tenant isolation.

### Frontend
- `/social`: provider-mode banner (mock clearly labeled), plan usage bar, per-platform cards for
  Instagram, Facebook, TikTok, X, LinkedIn and WhatsApp, connect/reconnect, health check, disconnect
  confirmation and OAuth callback toasts.
- `/publishing`: month calendar in device timezone, unified job list with statuses, scheduling modal
  (approved variant → matching connected accounts → local time converted to UTC), job detail modal
  with copy snapshot, attempt history, external post ID and cancel/retry actions.
- Sidebar entries for Social Accounts and Publishing; typed contracts and shared helpers for status
  labels, tones, timezone conversion and date formatting.
- Role-aware UI mirrors backend permissions; mock accounts and simulated publishing are labeled in
  every relevant view.

### Verification and docs
- At Phase 3 completion: 34 backend tests passed; `ruff` clean; frontend lint clean and production
  build succeeded (20 routes). Phase 4 closed at 37 tests / 21 routes; the backend suite is now 58 tests / 27 routes, plus 31 frontend unit tests and 5 Playwright specs.
  27 routes after Phases 5–7.
- README, API, architecture, security, deployment and status docs updated for Phase 3 scope.
- Live OAuth publishing to real networks remains intentionally unimplemented; the mock provider is
  the only working provider, and the UI says so.

## Phase 4 completed — Trend intelligence

### Backend
- New enums (`TrendCategory`, `TrendDirection`) and models `TrendRecord`, `TrendObservation`;
  Alembic revision `3f904b2ea743` applied locally.
- Pydantic contracts for trend overview/list items, detail with observation history, refresh input,
  recommendations and public observation snapshots.
- Trend provider abstraction in `app/services/trends/`:
  - `MockTrendProvider` (`mock-trends`, default): deterministic, organization-seeded synthetic
    signals per platform; every record is `is_mock=true` and labeled as simulation. No external call.
  - `LiveTrendProvider` (stub): raises `TrendProviderNotConfiguredError`; the API returns HTTP 503
    `trend_provider_not_configured` instead of inventing signals.
- `trend_service`: builds business context from the primary profile (industry, city) plus recent
  campaign product names; computes relevance, a documented momentum score (growth, engagement,
  search interest when available, consistency, freshness, relevance) and a data-point-based
  confidence (reduced for mock signals); upserts records, appends observation snapshots and writes
  a `trends.refreshed` audit record.
- Query filters: platform, category, direction, country, name search and last-seen date range, with
  a 200-row cap. Detail returns the 30 most recent observations.
- Recommendations rank by relevance + score, explain each pick and flag whether the platform is
  connected. Insufficient data produces an empty list instead of fabricated entries.
- Plan feature gate: `trend_intelligence` enabled from Professional upward; other plans receive
  HTTP 402 `plan_upgrade_required`. OWNER/ADMIN/MARKETING_MANAGER may refresh; all members may read;
  ANALYST stays read-only; cross-tenant IDs return 404.
- `tests/test_trends.py` (3 tests) covers plan gating, refresh/scoring/filter/search/detail history,
  recommendations, RBAC and tenant isolation.

### Frontend
- `/trends` dashboard: provider-mode banner with the API data note, last-update timestamp, plan gate
  with honest upgrade messaging, platform/category/direction filters, name search, score, growth,
  confidence and relevance cards, and an empty state that never invents data.
- Detail modal with full metric breakdown, search interest marked unavailable when absent, a
  momentum-history bar chart from recorded observations, source/mock labeling and a link into the
  ad studio.
- Recommendation cards show the reasoning, relevance, momentum score and platform-connection status;
  the refresh action is available to owners, administrators and marketing managers only.
- Sidebar “Trend Intelligence” entry; dashboard quick action and roadmap updated for Phase 4;
  landing page marks trend intelligence live while naming the mock provider honestly.
- Typed trend contracts and `src/lib/trends.ts` helpers for categories, directions, roles, plan
  inclusion and number formatting.

### Verification and docs
- Phase 4 closed with 37 backend tests passing; `ruff` clean; frontend lint clean and production
  build succeeding. The backend suite is 58 tests / 27 routes after Phases 5–7; the frontend adds 31 unit tests and 5 Playwright specs.
- README, API, architecture, deployment and status docs were updated for Phase 4 and again for
  Phases 5–7.
- Live trend data remains intentionally unimplemented; the mock provider is the only working
  provider and the UI says so. No trend value is fabricated outside the labeled mock mode.

## Phase 5 completed — Analytics

### Backend
- `AnalyticsSnapshot`, `EngagementMetric` and `AudienceInsight` models plus organization/date indexes.
- Analytics provider abstraction: deterministic mock provider and a live stub that returns 503
  `analytics_provider_not_configured`; WhatsApp metrics stay unavailable instead of zero.
- Overview (deltas, daily series, platform breakdown, metric availability), post performance
  (top/bottom), best-time windows with basis/confidence/disclaimer, audience activity and CSV export.
- Ingestion upserts daily snapshots, per-post metrics and 7×24 audience slots; manager-only endpoint.
- Follower-milestone notification hook; plan gates (`advanced_analytics`, `report_export`).
- Tests: ingestion, unavailable metrics, CSV gating and role access.

### Frontend
- `/analytics` dashboard: stat cards, daily chart (metric selector), platform cards, post rankings,
  best-time cards, 7×24 heatmap, refresh/ingest and CSV download.
- Plan gate for below-Professional workspaces with upgrade path.

## Phase 6 completed — AI marketing assistant

### Backend
- `AssistantMessage` persistence with USER/ASSISTANT roles, evidence, data gaps and suggested actions.
- Provider abstraction: deterministic `mock-evidence` and optional OpenAI-compatible provider using
  the existing AI configuration.
- Grounded context builder over profile, platforms, trends, analytics, best times, posts and campaigns.
- AI usage metered separately as `platform="ASSISTANT"` against the plan quota.
- Plan gate `ai_assistant`; manager-only history clearing; tenant isolation and tests.

### Frontend
- `/assistant` chat UI with persisted history, evidence citations, gap badges, suggested actions,
  workspace context panel, suggestions and clear-history confirmation.

## Phase 7 completed — Commercialization

### Backend
- `Subscription` usage counters, `Invoice` and `BillingEvent` models; plan catalog in `core/plans.py`.
- Billing provider abstraction: mock provider activates plans immediately and records a labeled paid
  invoice; live stub returns 503 `billing_provider_not_configured`.
- Checkout with owner-only access and downgrade validation (`409 plan_limit_exceeded`).
- Webhook with constant-time secret check and `(provider, event_id)` idempotency; applies plan changes
  and emits subscription notifications.
- Tests: trial/plan catalog, mock checkout + invoice, webhook idempotency/replay, downgrade guard.

### Frontend
- `/billing`: current plan, subscription state, usage bars, invoices, plan comparison and owner-only
  checkout confirmation; mock/live provider honesty messaging.

## Campaigns and notifications completed

- Campaign CRUD with objective/date/audience/budget and status lifecycle; attach/detach publishing
  jobs; aggregated reach, engagement, rate and per-platform results; comparison table; paid disclaimer.
- Notification model/service/router with unread counts, read/read-all and plan-independent access.
- Hooks: publish success/failure, upcoming posts, account disconnects, trend discovery, follower
  milestones and subscription events; manager emails for failures/disconnects/billing.
- Header notification bell polls unread counts; `/notifications` inbox with filters.
- Bulk scheduling endpoint (1–20 slots × up to 10 accounts) with per-slot idempotency.
- Manual OAuth token refresh endpoint for mock connections; automatic refresh remains pending.
- Content library aggregates approved ad variants for copy/reuse and links to publishing.

## Quality hardening and final verification (2026-12-15)

- Added a Vitest + React Testing Library suite for the frontend: `src/lib/utils.test.ts`,
  `src/lib/plans.test.ts`, `src/lib/publishing.test.ts` and `src/components/ui/ui.test.tsx`
  (**31 tests**) covering formatting helpers, plan/role gates, status maps, timezone parsing and the
  core UI primitives (Badge, Card, Alert, EmptyState, Button, Input, Spinner). `npm run test` runs it.
- Added a Playwright (Chromium) suite (`frontend/e2e/smoke.spec.ts`, **5 specs**) covering the landing
  page, the anonymous auth guard, demo login, studio navigation and the campaigns/notifications pages.
  `playwright.config.ts` provisions a dedicated `e2e.db`, migrates + seeds (`--demo --plan BUSINESS`)
  and starts the API and Next.js dev server automatically; locally it reuses running servers.
- Added GitHub Actions CI (`.github/workflows/ci.yml`): backend job (ruff + pytest), frontend job
  (lint + Vitest + production build) and an E2E job that installs Chromium, runs Playwright and
  uploads the report on failure.
- Ran a 38-check live HTTP smoke against a freshly migrated/seeded database covering campaigns CRUD
  and validation, generate/approve, bulk scheduling with per-slot idempotency, worker publishing and
  attempt history, social token refresh/health checks, campaign attach/detach/results, notifications
  list/read/read-all, analytics overview/best-times/audience/ingest and CSV gating, trends
  refresh/recommendations/detail, assistant message/history/clear and mock billing checkout.
- Refreshed stale marketing copy: the landing hero badge ("Phase 1–7 complete"), analytics feature
  badge ("Live · mock"), workspace mockup badge, plans section billing wording, dashboard studio
  badge ("Live"), organization/team upgrade notices now point to the labeled mock billing flow.

## Free-tier readiness (2026-12-15)

- Added a pluggable storage layer (`app/services/storage.py`): `STORAGE_BACKEND=local` keeps the
  previous `UPLOAD_DIR` behavior; `STORAGE_BACKEND=s3` targets any S3-compatible bucket (AWS S3,
  Cloudflare R2, Backblaze B2, MinIO). Assets stream through the authenticated download route in both
  modes, path traversal is blocked, and oversized/empty uploads fail with the same 413/422 contract.
  Production startup and `S3Storage` construction fail fast when bucket/credentials are missing.
- Added 7 storage tests (58 backend tests total): local save/read/delete roundtrip, size and empty-file
  rejections, traversal blocking, S3 configuration validation and factory defaults.
- Documented free testing/deployment options: Groq/Gemini/OpenRouter for AI and Brevo/Resend/Gmail
  SMTP examples in `backend/.env.example`; a full Vercel + Render + Neon + Cloudflare R2 walkthrough
  in `docs/DEPLOYMENT.md §10`.

## Known issues and limitations

1. **Docker configuration is unverified** because Docker was not available locally. Build and run it
   on a Docker-capable host before treating it as a deployment guarantee.
2. **Tokens are stored in `localStorage`** for the SPA-style client. XSS would expose them. The
   hardening path is httpOnly/Secure/SameSite cookies + CSRF protection + strict CSP.
3. **SQLite is the dev default**. Multiple API replicas and write-heavy load require PostgreSQL.
4. **Rate limiting is in-memory**; counters are per process. Use Redis-backed slowapi storage or an
   edge limiter before horizontal scaling.
5. **Email is console-first in local development**. Verification/reset/invitation links are printed
   to logs; SMTP must be configured for real delivery.
6. **Browser E2E coverage is a starting suite, not exhaustive.** Playwright covers landing, the
   anonymous auth guard, demo login, studio navigation and the campaigns/notifications pages. Bulk
   scheduling, analytics, assistant and billing flows are covered by API tests and the HTTP smoke, not
   yet by browser specs; extend the suite before relying on UI-level regression protection.
7. **The default AI provider is a template engine**, not a language model. The optional
   OpenAI-compatible provider is implemented but was not exercised against a live third-party API in
   this environment (no key configured); free-tier endpoints (Groq/Gemini/OpenRouter) are documented
   in `.env.example` for the first live test. Add provider contract tests/mocks before relying on it.
8. **Upload safety is basic**: MIME allowlist + size limit + UUID storage + authenticated serving.
   Files are not virus-scanned or re-encoded. For public production, add object storage, malware
   scanning, image re-encoding, and consider `Content-Disposition: attachment` for downloads.
9. **Assets default to the local filesystem** (`UPLOAD_DIR`, lost on redeploy on stateless hosts).
   `STORAGE_BACKEND=s3` now supports S3-compatible buckets (R2/B2/MinIO) and has been verified at the
   configuration/unit level, but no live bucket was exercised in this environment. Restrict bucket
   CORS and keys to the media path before production.
10. **No MFA, device/session management UI, or breached-password checks** yet.
11. **Live billing is not enabled.** The mock provider activates plans and records mock invoices;
    a Rwanda-compatible payment gateway, merchant credentials and webhook verification must be
    implemented and tested before charging real customers.
12. **Only the mock social provider is functional.** Real OAuth apps for Instagram, Facebook,
    TikTok, X, LinkedIn and WhatsApp Business must be registered with each platform, their review
    processes completed, and production adapters implemented in `LiveSocialProvider`. No content is
    currently sent to any real network.
13. **The publisher runs as an in-process thread**, not a durable queue. It does not coordinate
    across multiple API replicas and disappears with the process; move to a shared queue (Celery/
    RQ/arq + Redis) before horizontal scaling. Stale-job recovery mitigates single-process crashes
    only after restart.
14. **Token refresh is manual only.** `POST /social-accounts/{id}/refresh` rotates mock credentials
    and live adapters must override the provider method; there is no background refresh before
    publish, so expired live tokens still surface as `NEEDS_REAUTH`. Automatic refresh scheduling is
    pending.
15. **`TOKEN_ENCRYPTION_KEY` rotation is not supported.** Changing the key makes existing encrypted
    credentials unreadable; a key-versioning and re-encryption migration is required.
16. **Health readiness exists (`/health/ready`)** but returns only a DB probe; it does not check the
    publisher worker, provider configuration or queue depth.
17. **Growth of audit logs and uploaded files** has no retention/cleanup policy yet.
18. **Publishing time changes are not supported**; a scheduled job must be cancelled and rescheduled.
19. A latent bug found during Phase 1 smoke testing — slowapi header injection failed when rate
    limiting was enabled because decorated endpoints lacked a `Response` parameter — was fixed by
    adding the parameter to all limited auth endpoints. Tests run with the limiter disabled, so this
    only surfaced in live verification; consider enabling the limiter in a dedicated test.
20. Dev test data exists in `backend/viralpilot.db` (demo + smoke accounts). Remove the database and
    re-run migrations/seed for a clean local state if desired.
21. **Only the mock trend provider is functional.** Real trend data needs authorized platform APIs or
    a licensed data provider; `TREND_PROVIDER_MODE=live` returns 503 until an adapter is implemented.
22. **Trend refresh is request-driven**, not scheduled. There is no background ingestion job, so
    signals only update when a manager presses refresh; large provider payloads could exceed the
    request timeout.
23. **Momentum scoring is heuristic** and has not been backtested against real engagement outcomes.
    Weights and the confidence formula are documented in code and docs but are not personalized
    learning models.
24. **Trend history grows without retention limits**; observations are append-only and there is no
    compaction or pruning policy yet.
25. **Trend geographic filtering is coarse**: relevance uses the organization country and primary
    profile city/industry; competitor monitoring and per-network search-interest data are not
    implemented. Recommendation cards link to the studio but do not prefill a brief.
26. **Only the mock analytics provider is functional.** Live platform analytics APIs require approved
    apps and rate limits; `ANALYTICS_PROVIDER_MODE=live` returns 503 until implemented. Mock snapshots
    are deterministic and labeled.
27. **Best-time confidence is heuristic.** Historical performance is preferred, but small samples fall
    back to audience activity or a rule of thumb, and the UI repeats that this is not a guarantee.
28. **The AI assistant's mock provider does not use an LLM.** It assembles answers from workspace
    evidence; the OpenAI-compatible provider was not exercised against a live third-party endpoint in
    this environment. Prompt-injection and output-safety review remain production tasks.
29. **Campaign attribution is post-level only.** Results aggregate attached publishing jobs; paid ad
    spend, multi-touch attribution and revenue conversion tracking are out of scope.
30. **Notifications have no delivery guarantees.** In-app rows are transactional, but emails use the
    console/SMTP backend without retries or a delivery log. The bell polls; there is no WebSocket push.

## Immediate next steps

- Implement real platform adapters behind `SocialProvider` (start with one network), including app
  review, scopes, automatic token refresh and provider-specific error mapping.
- Replace the in-process publisher thread with a durable shared queue and add idempotent delivery
  tests across restarts/replicas.
- Connect authorized trend and analytics data sources behind their provider interfaces; add scheduled
  ingestion, backfill, retention and provider contract tests.
- Implement a live billing provider compatible with Rwanda/East Africa, including verified webhooks,
  reconciliation, tax/invoice requirements and dunning.
- Expand the Playwright suite across bulk scheduling, analytics, assistant, campaigns, notifications
  and billing flows.
- Move uploads behind object storage; add image re-encoding, malware scanning, audit/media retention.
- Extend CI with dependency/secret scanning and verify Docker builds on a Docker-capable host.

## Roadmap (per master specification)

### Phase 2 — AI advertisement studio — **implemented**
- Provider-agnostic AI client, prompt templates, usage metering by plan.
- Product/asset uploads, caption/headline/CTA generation, channel variants.
- Draft review/approval workflow; generated content never auto-published.

### Phase 3 — Social accounts, scheduling, publishing — **implemented with mock provider**
- Connection flows for Instagram, Facebook, TikTok, X, LinkedIn and WhatsApp Business through a
  provider abstraction; the mock provider exercises the full flow locally. Live adapters are not
  implemented and fail explicitly rather than simulating success.
- Encrypted credential storage, connection health checks, plan-enforced account quotas.
- Scheduled publishing with per-account jobs, idempotency, retries with backoff, attempt history,
  honest failure states and an in-process worker (durable queue still pending).
- Calendar UI, approval gating, publishing audit trail.

### Phase 4 — Trend intelligence — **implemented with mock provider**
- Provider abstraction, normalized trend records, observation history, source/timestamp/confidence
  metadata and a plan-gated refresh endpoint.
- Documented momentum scoring with visible confidence; business-aware recommendations; trend
  dashboard with filters and detail history.
- No fabricated trend values; the mock provider is labeled as simulation, and insufficient data is
  shown as such. Scheduled live ingestion remains pending.

### Phase 5 — Analytics — **implemented with mock provider**
- Metric ingestion per provider, cross-platform reporting, audience activity and CSV export.
- Best-time-to-post recommendations with visible data coverage, basis and confidence.
- Unavailable metrics labeled, never treated as zero; live analytics APIs remain pending.

### Phase 6 — Advanced AI — **implemented with mock/evidence provider**
- Marketing assistant grounded in the organization's own profile, trends, analytics, posts and
  campaigns, with cited evidence and explicit data gaps.
- Suggested actions and workspace context; optional OpenAI-compatible phrasing provider.

### Phase 7 — Commercialization — **implemented with mock billing**
- Plan catalog, usage counters, mock checkout, invoices, webhook idempotency and downgrade guards.
- Local payment provider for Rwanda/East Africa, public API and multi-instance production hardening
  (PostgreSQL, Redis, observability, CDN/WAF, backups) remain pending.

## How to reset local data

```powershell
# from backend/ — destructive, local only
Remove-Item viralpilot.db, viralpilot.db-shm, viralpilot.db-wal -ErrorAction SilentlyContinue
Remove-Item -Recurse -Force uploads -ErrorAction SilentlyContinue
.\.venv\Scripts\python.exe -m alembic upgrade head
.\.venv\Scripts\python.exe seed.py --demo
# Optional: unlock Professional-only modules locally (mock billing is enabled by default).
.\.venv\Scripts\python.exe seed.py --demo --plan PROFESSIONAL
```
