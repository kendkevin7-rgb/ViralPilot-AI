# ViralPilot AI — Architecture

**Scope of this document:** the implemented Phases 1–4: workspace foundation, AI Ad Studio, social
accounts/publishing, and trend intelligence. Real social network adapters and live trend data
sources are **not** implemented; mock providers are the only working implementations, and they are
labeled as simulation everywhere. Later modules (analytics, billing) are listed as extension points
only.

## 1. System context

```mermaid
flowchart LR
    U[Business user / team] -->|HTTPS| W[Next.js 15 web app]
    W -->|/api/v1 JSON<br/>Bearer access token| A[FastAPI API]
    A --> S[(SQLAlchemy ORM)]
    S --> DB[(SQLite dev<br/>PostgreSQL prod)]
    A --> M[Email transport<br/>console outbox / SMTP]
    A --> L[Structured logs<br/>+ audit log]
    A --> FS[(Asset storage<br/>local or S3/R2)]
    A -->|optional HTTPS| AI[OpenAI-compatible<br/>AI provider]
    A --> P[Social provider abstraction<br/>mock now / live adapters pending]
    A --> T[Trend provider abstraction<br/>mock now / live sources pending]
    J[In-process publisher<br/>worker thread] --> P
    A --> J
    subgraph Future extension points
      Q[Durable queue / Celery + Redis]
      AN[Analytics ingestion]
    end
    Q -.-> J
    A -.-> AN
```

The AI provider is optional. Without configuration the API runs a deterministic local template
engine and performs no network calls. The web app is a separate deployable; the browser calls the
backend through a same-origin Next.js rewrite (`/api/v1/*` → backend). Direct cross-origin API access
is possible and controlled by the CORS allowlist.

## 2. Technology decisions

| Decision | Rationale |
| --- | --- |
| **FastAPI + Pydantic v2** | Typed request/response contracts, automatic OpenAPI, strong validation and dependency injection. |
| **SQLAlchemy 2.0 + Alembic** | Explicit models, transactional services, migration history from day one; PostgreSQL-ready. |
| **SQLite for dev/tests** | Zero-setup local development. Production should use PostgreSQL; SQLite is not a target for concurrent multi-instance writes. |
| **JWT access + opaque refresh tokens** | Access tokens are stateless and short-lived (30 min). Refresh tokens are 48 random bytes (384 bits) stored only as SHA-256 hashes, rotated on every use, with reuse detection. |
| **bcrypt password hashing** | Mature, adaptive hashing. Cost is configurable (12 in dev/prod, 4 in tests for speed). |
| **Next.js App Router** | Co-located server/client rendering, simple route protection UX, typed API client. User-specific pages are client-rendered. |
| **Tailwind + CSS variables** | Dark/light theming without a UI framework dependency; consistent design tokens. |
| **slowapi rate limiting** | Low-friction protection for auth endpoints. In-memory storage is single-instance; Redis is required when scaling horizontally. |
| **AI provider abstraction** | `AIProvider` isolates generation from HTTP routing. The default template engine is deterministic, offline and testable; an OpenAI-compatible provider can be enabled by configuration without code changes. The effective provider is always reported to the UI. |
| **Trend provider abstraction** | `TrendProvider` normalizes external signals; the deterministic mock provider exercises the full workflow offline. Scoring and relevance stay server-side so adapters cannot inject unsupported claims, and live mode fails explicitly until an authorized source is connected. |
| **Analytics provider abstraction** | `AnalyticsProvider` upserts daily account snapshots, per-post metrics and audience activity. The mock is deterministic and labeled; live mode fails with 503 until platform APIs exist. Nullable metrics encode "unavailable", never zero. |
| **Assistant provider abstraction** | `AssistantProvider` receives a bounded evidence bundle and returns answer text, evidence citations, gaps and actions. `mock-evidence` is deterministic; an OpenAI-compatible provider can phrase answers but cannot bypass evidence rules. |
| **Billing provider abstraction** | `BillingProvider` isolates checkout, invoices and webhook event parsing. Mock activates plans locally with labeled invoices; live fails until a Rwanda-compatible gateway is configured. Plan changes and downgrade guards remain server-side. |
| **Pluggable asset storage** | `STORAGE_BACKEND=local` keeps uploaded creatives under `UPLOAD_DIR`; `STORAGE_BACKEND=s3` stores them in any S3-compatible bucket (AWS S3, Cloudflare R2, B2, MinIO) so stateless hosts keep media across redeploys. Files always stream through authenticated API routes in both modes. |
| **Console email backend** | Development can complete verification/reset flows without SMTP. The same interface sends real mail through SMTP in production. |
| **localStorage token storage** | Simple SPA-style session management and explicit refresh handling. Tradeoff: XSS could read tokens; the production hardening path is httpOnly cookies. Documented in [SECURITY.md](SECURITY.md). |

## 3. Backend layering

```
app/api/v1/*          HTTP routers: validation, status codes, auth dependencies
app/api/deps.py       Cross-cutting dependencies: current user, org context, roles, pagination
app/services/*        Business rules and transactions
app/services/ai/*     AI provider interface, template engine, OpenAI-compatible client
app/models/*          SQLAlchemy persistence models
app/schemas/*         Pydantic API contracts (never expose ORM models directly)
app/core/*            Config, DB session, security primitives, errors, email, plans, rate limits
```

Rules applied:

- Routers do not contain multi-step business decisions; services own registration, invitations,
  role changes, profile quotas and audit writes.
- Every tenant-scoped query filters by the `organization_id` resolved by `get_org_context`; there is
  no client-supplied tenant override.
- Errors are normalized to `{ "detail": str, "error_type": str, "errors": [...]? }`.
- Audit records are written for security-relevant mutations and auth events.

### Request lifecycle (tenant-scoped write)

```mermaid
sequenceDiagram
    participant B as Browser
    participant N as Next.js proxy
    participant F as FastAPI
    participant D as Dependencies
    participant S as Service
    participant DB as Database
    B->>N: POST /api/v1/organizations/{id}/business-profiles + Bearer JWT
    N->>F: Forward request
    F->>D: decode JWT, load active user
    D->>DB: load organization + membership
    D-->>F: OrgContext(role=OWNER/ADMIN/MANAGER)
    F->>S: create_profile(org, payload)
    S->>DB: enforce plan quota + primary rules
    S->>DB: INSERT profile, write audit log
    S-->>F: profile
    F-->>B: 201 JSON
```

## 4. Authentication and session model

```mermaid
sequenceDiagram
    participant C as Client
    participant API as API
    participant DB as DB
    C->>API: POST /auth/login {email,password}
    API->>DB: verify bcrypt hash, active account
    API->>DB: store refresh token hash (expiry, UA/IP)
    API-->>C: access JWT (30 min) + opaque refresh token (14 days)
    C->>API: POST /auth/refresh {refresh_token}
    API->>DB: look up hash; reject revoked/expired
    API->>DB: revoke old token, issue new hash
    API-->>C: new access + refresh pair
```

- Access JWT contains subject, issuer, audience, expiry and token type; decode failures yield 401.
- Refresh tokens are revocable server-side. Reusing a rotated token revokes all active refresh tokens for that user.
- Logout revokes the presented refresh token. Changing/resetting a password revokes active refresh
  tokens (users must sign in again).
- Email verification and password reset use single-purpose, single-use, expiring DB token hashes.
- Invitations are separate single-use tokens bound to an email and organization.

## 5. Multi-tenancy and RBAC

Tenant isolation is enforced by membership, not by a global "current org" header:

1. URL contains `organization_id`.
2. `get_org_context` loads the organization and the caller's membership in one scoped query.
3. Non-members receive **404** (no existence leak); members with insufficient roles receive **403**.
4. Service queries always include `organization_id`.

| Capability | OWNER | ADMIN | MARKETING_MANAGER | CONTENT_CREATOR | ANALYST |
| --- | --- | --- | --- | --- | --- |
| View organization, dashboard, profiles | ✓ | ✓ | ✓ | ✓ | ✓ |
| View ad campaigns, usage and assets | ✓ | ✓ | ✓ | ✓ | ✓ |
| Create/edit campaigns, generate, upload/delete assets | ✓ | ✓ | ✓ | ✓ | — |
| Approve/withdraw ad variants | ✓ | ✓ | ✓ | — | — |
| Delete ad campaigns | ✓ | ✓ | — | — | — |
| Update organization settings | ✓ | ✓ | — | — | — |
| Manage members / roles / invitations | ✓ | ✓ | — | — | — |
| View invitations & audit log | ✓ | ✓ | — | — | — |
| Create/edit/delete business profiles | ✓ | ✓ | ✓ | — | — |
| Set primary profile | ✓ | ✓ | ✓ | — | — |
| Platform admin console (separate SUPER_ADMIN) | — | — | — | — | — |

Additional invariants:

- Role rank prevents granting a role above your own; only owners may grant/alter `OWNER`.
- The last owner cannot be removed or demoted.
- Free plan: 1 business profile, 3 team members, 1 social account, 30 AI generations/month.
  Social-account quotas are enforced when connecting; accounts that are disconnected free a slot.
- Quota violations return **HTTP 402** with a stable `error_type` (`plan_limit_reached`).

Plan limits live in `backend/app/core/plans.py` and are mirrored for display in
`frontend/src/lib/utils.ts`.

## 6. Data model

```mermaid
erDiagram
    USERS ||--o{ REFRESH_TOKENS : owns
    USERS ||--o{ ONE_TIME_TOKENS : owns
    USERS ||--o{ ORGANIZATION_MEMBERS : "belongs via"
    ORGANIZATIONS ||--o{ ORGANIZATION_MEMBERS : has
    ORGANIZATIONS ||--o{ INVITATIONS : issues
    ORGANIZATIONS ||--o{ BUSINESS_PROFILES : owns
    ORGANIZATIONS ||--o{ AD_PROJECTS : owns
    AD_PROJECTS ||--o{ AD_VARIANTS : generates
    AD_PROJECTS ||--o{ AD_ASSETS : stores
    ORGANIZATIONS ||--o{ AI_USAGE_EVENTS : meters
    ORGANIZATIONS ||--o{ SOCIAL_ACCOUNTS : connects
    SOCIAL_ACCOUNTS ||--o| OAUTH_CREDENTIALS : "secured by"
    ORGANIZATIONS ||--o{ PUBLISHING_JOBS : schedules
    SOCIAL_ACCOUNTS ||--o{ PUBLISHING_JOBS : targets
    PUBLISHING_JOBS ||--o{ PUBLISHING_ATTEMPTS : records
    ORGANIZATIONS ||--o{ TREND_RECORDS : tracks
    TREND_RECORDS ||--o{ TREND_OBSERVATIONS : records
    ORGANIZATIONS ||--|| SUBSCRIPTIONS : "billed by"
    ORGANIZATIONS ||--o{ AUDIT_LOGS : records

    USERS {
      string id PK
      string email UK
      string full_name
      string password_hash
      string platform_role
      bool is_active
      bool email_verified
      string avatar_url
      datetime last_login_at
    }
    REFRESH_TOKENS {
      string id PK
      string user_id FK
      string token_hash UK
      datetime expires_at
      datetime revoked_at
      string user_agent
      string ip_address
    }
    ONE_TIME_TOKENS {
      string id PK
      string user_id FK
      string purpose
      string token_hash UK
      datetime expires_at
      datetime used_at
    }
    ORGANIZATIONS {
      string id PK
      string name
      string slug UK
      string country
      string timezone
      string plan
    }
    ORGANIZATION_MEMBERS {
      string id PK
      string organization_id FK
      string user_id FK
      string role
      string invited_by_id FK
      datetime joined_at
    }
    INVITATIONS {
      string id PK
      string organization_id FK
      string email
      string role
      string token_hash UK
      datetime expires_at
      datetime accepted_at
    }
    SUBSCRIPTIONS {
      string id PK
      string organization_id FK,UK
      string plan
      string status
      string provider
      string external_ref
      datetime current_period_end
    }
    BUSINESS_PROFILES {
      string id PK
      string organization_id FK
      string name
      string industry
      string country
      string city
      string website
      string brand_tone
      bool is_primary
    }
    AD_PROJECTS {
      string id PK
      string organization_id FK
      string created_by_id FK
      string product_name
      string product_description
      string price
      string promotion
      string target_audience
      string objective
      string tone
      string status
    }
    AD_VARIANTS {
      string id PK
      string project_id FK
      string platform
      string headline
      text caption
      json hashtags
      text script
      string provider
      int generation
      bool is_edited
      bool is_approved
      string approved_by_id FK
    }
    AD_ASSETS {
      string id PK
      string project_id FK
      string organization_id FK
      string filename
      string stored_path
      string content_type
      int size_bytes
      string kind
    }
    AI_USAGE_EVENTS {
      string id PK
      string organization_id FK
      string project_id FK
      string user_id FK
      string platform
      string provider
      datetime created_at
    }
    SOCIAL_ACCOUNTS {
      string id PK
      string organization_id FK
      string platform
      string account_name
      string external_account_id
      string status
      bool is_mock
      string connected_by_id FK
      text last_error
      datetime last_health_check_at
    }
    OAUTH_CREDENTIALS {
      string id PK
      string social_account_id FK,UK
      text encrypted_access_token
      text encrypted_refresh_token
      string token_type
      json scopes
      datetime expires_at
      datetime last_refreshed_at
    }
    PUBLISHING_JOBS {
      string id PK
      string organization_id FK
      string social_account_id FK
      string ad_project_id FK
      string ad_variant_id FK
      string created_by_id FK
      string platform
      string status
      text headline
      text caption
      json hashtags
      datetime scheduled_for
      string timezone
      int attempt_count
      int max_attempts
      string idempotency_key
      string external_post_id
      text last_error
      datetime published_at
    }
    PUBLISHING_ATTEMPTS {
      string id PK
      string job_id FK
      int attempt_number
      string status
      text error
      int http_status
      json response_payload
      datetime started_at
      datetime finished_at
    }
    TREND_RECORDS {
      string id PK
      string organization_id FK
      string platform
      string category
      string name
      string country
      string region
      string direction
      float score
      float growth_rate
      float engagement_signal
      float search_interest
      float consistency
      float relevance
      float confidence
      int data_points
      int age_days
      string source
      bool is_mock
      datetime first_seen_at
      datetime last_seen_at
    }
    TREND_OBSERVATIONS {
      string id PK
      string trend_id FK
      datetime observed_at
      float score
      float growth_rate
      float engagement_signal
      float search_interest
      int data_points
    }
    AUDIT_LOGS {
      string id PK
      string organization_id FK
      string actor_user_id FK
      string action
      string resource_type
      string resource_id
      json details
      datetime created_at
    }
```

All primary keys are UUID strings. Organization membership is unique per `(organization_id, user_id)`.
Foreign keys use `ON DELETE CASCADE` for tenant-owned data; audit actor/org links use `SET NULL` so
history survives deletions.

## 7. Frontend architecture

```
src/app/
  page.tsx                    Public landing page
  (auth)/                     Login, register, forgot/reset password, verify email
  invite/                     Public invitation preview + accept
  (app)/                      Protected workspace shell
    dashboard/                Setup checklist, live AI usage, module shortcuts
    onboarding/               3-step first-run flow
    studio/                   Campaign list + create
    studio/[id]/              Brief, generation, variants, approvals, assets
    content/                  Approved-content library and published history
    social/                   Connections, mocked OAuth callback outcome, health, refresh, quotas
    publishing/               Month/week/day calendar, bulk scheduling, job detail, retries
    campaigns/                Campaign CRUD, post attachment, results and comparison
    analytics/                Overview, post performance, best times, audience heatmap, CSV
    assistant/                Grounded chat with evidence, gaps and suggestions
    notifications/            In-app notification inbox
    billing/                  Plan catalog, usage, invoices and mock checkout
    trends/                   Trend signals, filters, recommendations, momentum history
    team/                     Members, invitations, roles
    settings/{business,organization,account}/
    admin/                    SUPER_ADMIN console
src/components/ui/            Design-system primitives
src/components/layout/        App shell, sidebar, org switcher, notification bell
src/lib/api.ts                Typed fetch wrapper, refresh single-flight, ApiError, blob downloads
src/lib/auth.tsx              Session bootstrap, login/register/logout, org selection
src/lib/ads.ts                Platform labels, ad permissions, formatters
src/lib/publishing.ts         Social/publishing status labels, roles, timezone + date helpers
src/lib/trends.ts             Trend category/direction labels, plan + role gates, formatters
src/lib/analytics.ts          Metric labels, number/percent formatting, best-time labels
src/lib/plans.ts              Plan ranking and feature/role gates
src/lib/campaigns.ts          Campaign objectives, statuses, tones, money formatting
src/lib/notifications.ts      Notification type labels and tones
src/lib/useResource.ts        Minimal async resource hook (loading/error/refresh)
src/types/index.ts            API contract types
```

Key behaviors:

- `AuthProvider` bootstraps `GET /auth/me` from stored tokens, retries one refresh on 401, and
  clears the session on failure.
- Selected organization ID is persisted (`vp_selected_org`) and validated against the user's
  memberships after every refresh.
- Route guard in `(app)/layout.tsx` redirects unauthenticated users to `/login?next=...`.
- The UI never fabricates metrics. Provider simulations are labeled, unavailable metrics are rendered
  as unavailable, and plan-gated modules show an upgrade state instead of placeholder charts.
- All mutations surface real API error messages via toasts or inline alerts.

## 8. Security boundaries (summary)

- Secrets only in environment variables; `.env` ignored by git; production startup refuses weak JWT
  secrets or debug mode.
- Password strength validation, uniform login errors, rate limiting, account disablement.
- Refresh-token hashes and one-time-token hashes stored, never the raw values.
- Security headers on every response; HSTS in production.
- CORS limited to configured origins.
- Tenant-scoped authorization for every organization route.
- Ad assets are private: filenames are generated, paths are tenant/project scoped, and files are
  streamed only through an authenticated route with a resolved-path safety check.
- Uploads enforce an image/video MIME allowlist and a size limit; names are sanitized and never used
  as storage paths.
- AI provider credentials stay in backend environment variables. When an external provider is enabled,
  campaign brief text is sent to that operator-configured endpoint; it is never sent anywhere in
  template mode.
- OAuth access/refresh tokens are Fernet-encrypted at rest and excluded from every API schema. The
  public OAuth callback trusts only a signed, expiring state JWT bound to organization, user and
  platform; failures redirect with stable codes and do not echo provider details.
- Audit trail for logins, invitations, member/role changes, organization updates, profile changes,
  ad campaign creation/generation/edits/approvals/uploads/deletions, social connections/
  disconnections/health checks, publishing schedules/cancellations/retries and admin status changes.
- Dev-only `debug_invite_url` is returned only when `DEBUG=true` and the console email backend is in
  use.

Full details and limitations: [SECURITY.md](SECURITY.md).

## 9. AI Ad Studio implementation

```mermaid
sequenceDiagram
    participant B as Browser
    participant F as FastAPI ads router
    participant S as ad_service
    participant Q as Quota check
    participant P as AIProvider
    participant DB as Database
    B->>F: POST /ad-projects/{id}/generate {platforms}
    F->>S: role-checked request (OrgContext)
    S->>Q: count current-month AIUsageEvent rows
    Q-->>S: used / limit / remaining
    alt requested platforms exceed remaining
      S-->>B: 402 plan_limit_reached
    else quota available
      loop each selected platform
        S->>P: generate(AdBrief, PlatformFormat)
        P-->>S: GeneratedContent
        S->>S: normalize + clip to platform limits
      end
      S->>DB: upsert AdVariant rows, insert AIUsageEvent per platform, write audit
      S-->>B: AdProjectDetail with variants + usage
    end
```

Design decisions:

- **Usage metering** is event-based: one `AIUsageEvent` per generated platform. The monthly counter is
  a `COUNT` over the current UTC month; no mutable aggregate can drift. Deleting a campaign leaves
  usage events intact.
- **Generation is all-or-nothing per request for quota purposes**: quota is checked for the entire
  selection before any provider call. Provider failures return 502 and no usage rows are written.
- **Platform formats** live in `app/services/ai/formats.py` and are the source of truth for character
  limits, hashtag caps, script support and style guidance. The same values are returned with each
  variant for client-side counters.
- **Two providers** implement one interface: the deterministic `MockTemplateProvider` (default,
  offline) and `OpenAICompatibleProvider` (optional, JSON-mode prompt, response validation and
  normalization). `build_provider()` selects the effective provider from configuration; when the
  external provider is requested without a key, the template engine is used and reported honestly.
- **Approval** is separate from generation: `AdVariant.is_approved` with manager-only endpoints, and
  campaign status derived as `DRAFT` → `GENERATED` → `APPROVED`. Edits and regenerations clear
  approvals. Nothing is auto-published.
- **Assets** are stored under `UPLOAD_DIR/<organization_id>/<project_id>/<uuid>.<ext>`; database rows
  keep original filename, content type, size and kind. Download resolution checks that the resolved
  path remains inside `UPLOAD_DIR`.

## 10. Social accounts and publishing (Phase 3)

```mermaid
sequenceDiagram
    participant B as Browser
    participant S as social_service
    participant O as OAuthProvider
    participant DB as Database
    participant W as PublisherWorker
    B->>S: POST /social-accounts/connect/{platform}
    S->>S: plan quota + JWT state (org, user, platform)
    S-->>B: authorize_url
    B->>O: authorization redirect
    O-->>S: GET /social-oauth/callback?code&state
    S->>O: exchange_code
    O-->>S: account identity + tokens
    S->>DB: SocialAccount + encrypted OAuthCredential
    S-->>B: 303 /social?connected=PLATFORM

    B->>S: POST /publishing-jobs (approved variant, accounts, time)
    S->>DB: PublishingJob rows (snapshot, UTC time, idempotency digest)
    loop every PUBLISHER_POLL_SECONDS
      W->>DB: claim due SCHEDULED jobs (conditional update)
      W->>O: publish(content, decrypted access token)
      alt success
        W->>DB: PUBLISHED + external post id + attempt
      else failure
        W->>DB: FAILED/backoff + attempt + last_error
      end
    end
```

Design decisions:

- **Provider isolation:** `SocialProvider` encapsulates authorize, code exchange, publish and health
  checks. `MockSocialProvider` implements the full contract locally; `LiveSocialProvider` raises
  `ProviderNotConfiguredError` (HTTP 503) for every operation. Business services never check a
  "configured" boolean and pretend to publish.
- **Credentials:** access/refresh tokens are serialized and encrypted with Fernet. Production
  requires `TOKEN_ENCRYPTION_KEY`; development derives a key from `JWT_SECRET` and reports the
  tradeoff. Decryption happens only inside the service/worker path; API schemas expose no secrets.
- **OAuth state:** a short-lived JWT signed with the application secret binds organization, user and
  platform. The callback is public by necessity but only accepts a valid state; failures redirect to
  the frontend with a stable error code instead of leaking details.
- **Quotas and tenancy:** connection attempts check the plan limit before creation
  (`social_accounts`, FREE = 1). Every lookup is organization-scoped; cross-tenant ids return 404.
- **Scheduling:** only approved variants can be scheduled, for connected accounts on the same
  platform. Jobs store a copy snapshot (headline/caption/description/CTA/hashtags/script) so later
  edits to the variation do not mutate queued content. `idempotency_key` is hashed with organization
  and account, returning the existing job instead of duplicating it.
- **Time handling:** the API requires timezone-aware `scheduled_for`, converts to UTC and stores the
  originating IANA timezone for display/audit. The web client converts `datetime-local` input using
  the device timezone.
- **Worker semantics:** the in-process thread claims jobs with a conditional `UPDATE ... WHERE
  status = SCHEDULED`, records one attempt per try, applies exponential backoff, and recovers jobs
  left in `PUBLISHING` after a crash. Final failures stay `FAILED` for explicit manual retry. This is
  a single-process design; the interface is ready to move behind a durable queue.
- **Honest status model:** `SCHEDULED → PUBLISHING → PUBLISHED | FAILED`, plus `CANCELLED` before
  claim. Mock results carry `is_mock`; published external IDs in mock mode are simulated and labeled
  in the UI.

## 11. Trend intelligence (Phase 4)

```mermaid
sequenceDiagram
    participant B as Browser
    participant F as Trends router
    participant S as trend_service
    participant P as TrendProvider
    participant DB as Database
    B->>F: POST /trends/refresh (manager, plan-gated)
    F->>S: refresh_trends(context)
    S->>P: fetch(context)
    alt live provider not configured
      P-->>S: TrendProviderNotConfiguredError
      S-->>B: 503 trend_provider_not_configured
    else provider returns signals
      P-->>S: normalized TrendSignal list
      S->>S: relevance + momentum score + confidence
      S->>DB: upsert TrendRecord, append TrendObservation, write audit
      S-->>B: TrendOverview
    end
```

Design decisions:

- **Provider isolation and honesty:** providers return normalized signals only; scoring, relevance
  and persistence live in `trend_service`, so an adapter cannot inject unsupported claims. The mock
  provider is deterministic per organization and platform, labeled `is_mock=true`, and contacts
  nothing. The live stub raises instead of returning invented values (HTTP 503).
- **Momentum methodology:** the score blends growth (30–32%), engagement (20–22%), search interest
  when available (14%), consistency (14–18%), freshness (12–16%) and business relevance (10–12%),
  normalized to 0–100. Confidence scales with data points and is reduced for mock signals. Search
  interest is nullable and never coerced to zero.
- **Business context:** relevance derives from the primary profile industry/city and the three most
  recent campaign product names. Recommendations rank stored signals by relevance and score, explain
  each reason, and report whether the matching platform is connected.
- **History:** every refresh appends an observation snapshot, giving the detail view real momentum
  history instead of a single current value.
- **Plan and roles:** `trend_intelligence` gates all endpoints from Professional upward (HTTP 402);
  refresh is manager-only, analysts are read-only, and every query is organization-scoped.
- **Request-driven scope:** refresh runs inside the API request today; scheduled ingestion and
  provider rate-limit handling belong to the durable-queue work.

## 12. Planned extension architecture (not implemented)

- **Live social adapters:** per-network OAuth applications, approved scopes/redirects, token refresh,
  capability matrices, rate-limit handling and media upload rules, behind the existing
  `SocialProvider` contract.
- **Durable queue:** shared queue/worker deployment (Celery/RQ/arq + Redis) replacing the in-process
  thread, with cross-replica claiming and dead-letter handling.
- **Trends/analytics:** authorized trend APIs or licensed feeds, scheduled ingestion on the shared
  queue, normalized metrics tables, source timestamps and coverage labels. Missing metrics are
  labeled, never coerced to zero.
- **Billing:** subscription state machine, webhook/reconciliation handler, local payment provider
  support for Rwanda/East Africa.

These modules will reuse the existing organization, role, plan and audit foundations rather than
introduce parallel permission systems.

## 13. Tradeoffs and current constraints

| Area | Current choice | Constraint / next step |
| --- | --- | --- |
| Token storage | localStorage + Authorization header | XSS-exposed; migrate to httpOnly, SameSite cookies + CSRF protection for hardened production |
| Database | SQLite default | Single-writer; switch `DATABASE_URL` to PostgreSQL before scale |
| Rate limiting | In-process slowapi storage | Per-instance only; use Redis storage with multiple API replicas |
| Email | Console backend by default | Links are printed locally; configure SMTP for real users |
| AI provider | Local deterministic template engine by default | Not an LLM; configure an OpenAI-compatible provider for model output. External provider calls were not exercised live in this environment |
| Asset storage | Local filesystem, authenticated streaming | No malware scan/re-encode; single-host only. Add object storage + scanning for production |
| OAuth credentials | Fernet-encrypted, single key | No key versioning/rotation or automatic token refresh yet |
| Social provider | Mock provider works end to end; live adapters absent | `live` mode returns 503 instead of simulating success; real platform apps and review still required |
| Trend source | Deterministic mock provider; live source absent | Synthetic signals are labeled; refresh is request-driven. Connect an authorized API/licensed feed and scheduled ingestion |
| Background jobs | In-process publisher thread | No cross-replica coordination; move to a durable shared queue |
| Tests | 58 backend tests, 31 frontend unit/component tests, 5 Playwright E2E specs, HTTP smoke; CI runs all gates | Expand browser coverage to every module and add provider contract tests |
| Docker | Provided, untested in this environment | Build/verify on Docker-capable host |
| Analytics | Provider abstraction with a deterministic mock by default | Mock snapshots are labeled and unavailable metrics stay `null`; connect authorized platform APIs for live data |
