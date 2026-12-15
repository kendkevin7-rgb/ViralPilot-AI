# ViralPilot AI — API Reference (Phases 1–7)

Base URL (development): `http://127.0.0.1:8000/api/v1`
Interactive OpenAPI (development only): `http://127.0.0.1:8000/docs`
Via the web app proxy: `http://localhost:3000/api/v1`

All request and response bodies are JSON unless noted. Asset uploads use `multipart/form-data`; asset
file downloads return the raw binary with its stored content type. Unless noted, endpoints require a
bearer access token:

```
Authorization: Bearer <access_token>
```

## Conventions

### Error shape

```json
{
  "detail": "Your role does not permit this action in this organization.",
  "error_type": "forbidden"
}
```

Validation failures add `errors`:

```json
{
  "detail": "The submitted data is invalid.",
  "error_type": "validation_error",
  "errors": [{ "field": "email", "message": "value is not a valid email address" }]
}
```

| Status | Meaning |
| --- | --- |
| 400 | Invalid state transition (e.g. disabling your own admin account) |
| 401 | Missing/expired/invalid token |
| 402 | Plan limit reached (`plan_limit_reached`); upgrade required |
| 403 | Authenticated but not permitted, or disabled account |
| 404 | Resource not found or not visible to the caller |
| 409 | Conflict (duplicate email, already a member, last owner, pending invite) |
| 422 | Request validation error |
| 429 | Rate limit exceeded |

Rate limits: auth endpoints **20/minute per IP**; global default **240/minute per IP**. Limit headers
are included. In-memory storage — use one API instance until Redis is configured.

### Pagination

Admin and audit-log list endpoints accept `limit` (1–100, default 20) and `offset` (≥0) and return:

```json
{ "items": [], "total": 0, "limit": 20, "offset": 0 }
```

### Roles

Organization roles: `OWNER`, `ADMIN`, `MARKETING_MANAGER`, `CONTENT_CREATOR`, `ANALYST`.
Platform roles: `SUPER_ADMIN`, `USER`. See the [RBAC matrix](ARCHITECTURE.md#5-multi-tenancy-and-rbac).

---

## Health

### `GET /health`

No auth. Returns service metadata.

```json
{ "status": "ok", "service": "ViralPilot AI API", "version": "0.1.0", "environment": "development" }
```

### `GET /health/ready`

No auth. Executes a database probe and returns `{ "status": "ready", "database": "ok" }` on success,
or HTTP 503 with `error_type=not_ready` when the database is unreachable. It does not currently
probe the publisher worker or provider configuration.

---

## Authentication

### `POST /auth/register` → 201

Creates a user, organization, OWNER membership and FREE subscription in one transaction.

```json
{
  "full_name": "Aline Uwase",
  "email": "aline@example.com",
  "password": "StrongPass123!",
  "organization_name": "Kigali Coffee Collective",
  "accept_terms": true
}
```

Response (`AuthResponse`):

```json
{
  "access_token": "<jwt>",
  "refresh_token": "<opaque>",
  "token_type": "bearer",
  "expires_in": 1800,
  "user": {
    "id": "<uuid>",
    "email": "aline@example.com",
    "full_name": "Aline Uwase",
    "platform_role": "USER",
    "is_active": true,
    "email_verified": false,
    "avatar_url": null,
    "created_at": "2026-12-11T09:00:00Z"
  },
  "organizations": [
    { "id": "<uuid>", "name": "Kigali Coffee Collective", "slug": "kigali-coffee-collective", "role": "OWNER", "plan": "FREE" }
  ]
}
```

Passwords must satisfy the server-side strength policy: at least 10 characters, including a letter
and a number.

### `POST /auth/login` → 200

```json
{ "email": "aline@example.com", "password": "StrongPass123!" }
```

Returns `AuthResponse`. Failed attempts are audited. Disabled accounts are rejected.

### `POST /auth/refresh` → 200

```json
{ "refresh_token": "<current refresh token>" }
```

Returns a `TokenPair` (`access_token`, `refresh_token`, `expires_in`). Refresh tokens rotate on every
use; presenting a rotated/revoked token revokes all active refresh tokens for that user and requires
a new login.

### `POST /auth/logout` → 200

Auth required. Body: `{ "refresh_token": "..." }`. Revokes that refresh token.

### `GET /auth/me` → 200

Auth required. Returns `{ "user": UserPublic, "organizations": [...] }`.

### `POST /auth/verify-email` → 200

Body: `{ "token": "<from verification link>" }`.

### `POST /auth/forgot-password` → 200

Body: `{ "email": "aline@example.com" }`. Always returns a generic message (no account enumeration).
With `EMAIL_BACKEND=console`, the reset link is printed to the backend log.

### `POST /auth/reset-password` → 200

Body: `{ "token": "<from reset link>", "new_password": "NewStrongPass123!" }`.
Revokes existing refresh tokens.

### `POST /auth/change-password` → 200

Auth required. Body: `{ "current_password": "...", "new_password": "..." }`.
Revokes existing refresh tokens; the client should sign in again.

---

## Current user

### `PATCH /users/me` → 200

Auth required. Editable fields: `full_name`, `avatar_url` (must start with `http://` or `https://`).

### `POST /users/me/resend-verification` → 200

Auth required. Sends a fresh verification token; rate-limited.

---

## Organizations

All routes below require membership; the role requirements are listed per route. Non-members get 404.

| Method | Path | Min role | Purpose |
| --- | --- | --- | --- |
| GET | `/organizations` | member (any org) | List organizations the caller belongs to |
| GET | `/organizations/{organization_id}` | member | Organization details |
| PATCH | `/organizations/{organization_id}` | OWNER/ADMIN | Update name, description, website, country, timezone |
| GET | `/organizations/{organization_id}/members` | member | List members |
| GET | `/organizations/{organization_id}/team` | member | Members + invitations (owners/admins only) + member limit |
| PATCH | `/organizations/{organization_id}/members/{member_id}` | OWNER/ADMIN | Change member role |
| DELETE | `/organizations/{organization_id}/members/{member_id}` | OWNER/ADMIN | Remove member |
| GET | `/organizations/{organization_id}/invitations` | OWNER/ADMIN | Active invitations |
| POST | `/organizations/{organization_id}/invitations` | OWNER/ADMIN | Invite a teammate |
| DELETE | `/organizations/{organization_id}/invitations/{invitation_id}` | OWNER/ADMIN | Cancel invitation |
| GET | `/organizations/{organization_id}/audit-logs` | OWNER/ADMIN | Paginated audit trail |
| GET | `/organizations/{organization_id}/dashboard` | member | Workspace summary |

### Organization update body

```json
{
  "name": "Kigali Coffee Collective",
  "description": "Specialty coffee roastery",
  "website": "https://example.rw",
  "country": "RW",
  "timezone": "Africa/Kigali"
}
```

All fields optional; only provided fields change.

### Invite member

```json
{ "email": "teammate@example.com", "role": "CONTENT_CREATOR" }
```

→ 201 `InvitationCreated`. In development with the console email backend, the response also contains
`debug_invite_url` so you can open the invite immediately. In production this field is `null` and the
link is emailed.

Role escalation rules: only owners may assign `OWNER`; nobody can assign a rank above their own.
Inviting an existing member or creating a duplicate pending invitation returns 409. Plan member
limits (FREE = 3) return 402 when reached.

### Update member role

`PATCH .../members/{member_id}` with `{ "role": "ADMIN" }`. The last owner cannot be demoted.

### Dashboard response

```json
{
  "organization_id": "<uuid>",
  "organization_name": "Kigali Coffee Collective",
  "organization_slug": "kigali-coffee-collective",
  "plan": "FREE",
  "role": "OWNER",
  "member_count": 1,
  "business_profile_count": 1,
  "active_invitation_count": 0,
  "limits": { "business_profiles": 1, "team_members": 3, "social_accounts": 1, "ai_generations_per_month": 30 },
  "setup": {
    "email_verified": true,
    "business_profile_created": true,
    "primary_profile_set": true,
    "team_invited": false
  },
  "ai_usage": {
    "used": 3,
    "limit": 30,
    "remaining": 27,
    "period_start": "2026-12-01T00:00:00Z",
    "resets_at": "2027-01-01T00:00:00Z",
    "provider": "mock-template",
    "provider_model": "viralpilot-template-v1",
    "provider_is_mock": true
  },
  "primary_profile": { "id": "<uuid>", "name": "Kigali Roasters", "is_primary": true, "...": "..." },
  "profiles": []
}
```

`ai_usage` is live and metered from AI generation events in the current UTC calendar month.
`social_accounts` remains a displayed quota for the planned Phase 3 publishing module.

---

## Invitations (public accept flow)

### `GET /invitations/preview?token=...` → 200

No auth. Body:

```json
{
  "organization_name": "Kigali Coffee Collective",
  "email": "teammate@example.com",
  "role": "CONTENT_CREATOR",
  "expires_at": "2026-12-18T09:00:00Z",
  "valid": true
}
```

Expired, accepted or unknown tokens return `valid: false` (or 404 for unknown). The UI tells the user
to request a new invitation.

### `POST /invitations/accept` → 200

Auth required; the authenticated email must match the invitation email.

```json
{ "token": "<invitation token>" }
```

Response:

```json
{
  "organization_id": "<uuid>",
  "organization_name": "Kigali Coffee Collective",
  "role": "CONTENT_CREATOR"
}
```

Single use: accepting marks the invitation accepted and cannot be repeated.

---

## Business profiles

Nested under the organization. Read: any member. Write: `OWNER`, `ADMIN` or `MARKETING_MANAGER`.

| Method | Path | Purpose |
| --- | --- | --- |
| GET | `/organizations/{organization_id}/business-profiles` | List profiles |
| POST | `/organizations/{organization_id}/business-profiles` | Create profile (201) |
| GET | `/organizations/{organization_id}/business-profiles/{profile_id}` | Get profile |
| PATCH | `/organizations/{organization_id}/business-profiles/{profile_id}` | Update profile |
| DELETE | `/organizations/{organization_id}/business-profiles/{profile_id}` | Delete profile |

### Create body

```json
{
  "name": "Kigali Roasters",
  "industry": "Food & beverage",
  "description": "Specialty coffee roasted in Kigali.",
  "country": "RW",
  "city": "Kigali",
  "website": "https://example.rw",
  "target_audience": "Coffee lovers and offices",
  "brand_tone": "professional",
  "logo_url": "https://example.rw/logo.png",
  "is_primary": true
}
```

- `brand_tone`: `professional`, `conversational`, `promotional`, `educational`, `entertaining`, `storytelling`.
- URLs must start with `http://` or `https://`.
- `is_primary: true` unsets other primary profiles.
- The first profile may become primary; primary rules are enforced server-side.
- Plan quota (FREE = 1) returns **402** with a clear message.

Delete body is empty; response is a `Message`.

---

## AI Ad Studio

Nested under the organization. Read: any member. Create/edit/generate/asset management:
`OWNER`, `ADMIN`, `MARKETING_MANAGER`, `CONTENT_CREATOR`. Approval: `OWNER`, `ADMIN`,
`MARKETING_MANAGER`. Delete campaign: `OWNER`, `ADMIN`. Non-members receive 404.

| Method | Path | Purpose |
| --- | --- | --- |
| GET | `/organizations/{organization_id}/ad-projects` | List campaign summaries |
| POST | `/organizations/{organization_id}/ad-projects` | Create a campaign brief (201) |
| GET | `/organizations/{organization_id}/ad-projects/{project_id}` | Campaign detail + variants + assets + usage |
| PATCH | `/organizations/{organization_id}/ad-projects/{project_id}` | Update the brief |
| DELETE | `/organizations/{organization_id}/ad-projects/{project_id}` | Delete campaign, variants and assets |
| POST | `/organizations/{organization_id}/ad-projects/{project_id}/generate` | Generate platform variants |
| PATCH | `/organizations/{organization_id}/ad-projects/{project_id}/variants/{variant_id}` | Edit a variant |
| POST | `/organizations/{organization_id}/ad-projects/{project_id}/variants/{variant_id}/approve` | Approve |
| POST | `/organizations/{organization_id}/ad-projects/{project_id}/variants/{variant_id}/unapprove` | Withdraw approval |
| POST | `/organizations/{organization_id}/ad-projects/{project_id}/assets` | Upload asset (multipart, 201) |
| GET | `/organizations/{organization_id}/ad-projects/{project_id}/assets/{asset_id}/file` | Stream asset (auth required) |
| DELETE | `/organizations/{organization_id}/ad-projects/{project_id}/assets/{asset_id}` | Delete asset |
| GET | `/organizations/{organization_id}/ai/usage` | Current-month AI usage |
| GET | `/organizations/{organization_id}/ai/provider` | Effective provider state |

### Create campaign brief

```json
{
  "product_name": "Kigali Gold Coffee",
  "product_description": "Single-origin Arabica roasted weekly in Kigali for offices and home brewers.",
  "price": "RWF 12,000 / 500g",
  "promotion": "Free delivery in Kigali this week",
  "target_audience": "Coffee lovers and office managers in Kigali",
  "objective": "SALES",
  "tone": "promotional"
}
```

- `objective`: `AWARENESS`, `TRAFFIC`, `ENGAGEMENT`, `LEADS`, `SALES`, `APP_PROMOTION`.
- `tone`: `professional`, `conversational`, `promotional`, `educational`, `entertaining`, `storytelling`.
- `price` and `promotion` are optional; `product_name`, `product_description` and `target_audience` are required.

### Generate variants

```json
{ "platforms": ["INSTAGRAM", "TIKTOK", "X"] }
```

Platforms: `INSTAGRAM`, `FACEBOOK`, `TIKTOK`, `X`, `LINKEDIN`, `WHATSAPP`. Duplicate platforms are
deduplicated. Existing variants for the selected platforms are replaced (generation counter
increments); other platforms are untouched.

Each generated platform consumes **one AI generation** from the organization's monthly plan quota.
When the requested platforms would exceed the limit, the API returns **402**:

```json
{
  "detail": "Your Free plan allows 30 AI generations per month; 1 remaining. Select fewer platforms or upgrade.",
  "error_type": "plan_limit_reached",
  "errors": { "used": 29, "limit": 30, "requested": 2 }
}
```

The response is the full `AdProjectDetail` with `usage`, `variants` and `assets`. Variants include
platform limits so clients can validate local edits:

```json
{
  "id": "<uuid>",
  "platform": "X",
  "headline": "Kigali Gold Coffee — Free delivery in Kigali this week",
  "caption": "…",
  "description": "…",
  "cta": "Shop now while the offer lasts.",
  "hashtags": ["#ViralPilot", "#Kigali", "#Sales"],
  "script": null,
  "provider": "mock-template",
  "model": "viralpilot-template-v1",
  "generation": 1,
  "is_edited": false,
  "is_approved": false,
  "approved_at": null,
  "created_at": "2026-12-11T10:00:00Z",
  "updated_at": "2026-12-11T10:00:00Z",
  "format": {
    "label": "X",
    "max_headline": 70,
    "max_caption": 280,
    "max_description": 280,
    "max_cta": 60,
    "max_hashtags": 3,
    "supports_script": false,
    "style": "Concise, direct post within 280 characters."
  }
}
```

`provider` is the actual provider that generated the copy. The default `mock-template` is a
deterministic template engine, **not an LLM**; the optional provider reports
`"provider": "openai-compatible"`.

### Edit a variant

```json
{
  "headline": "Optional edited headline",
  "caption": "Optional edited caption",
  "description": "Optional edited description",
  "cta": "Optional edited CTA",
  "hashtags": ["Coffee", "#Kigali"],
  "script": "Optional video script or null"
}
```

At least one field is required. Hashtags accept values with or without `#`; duplicates are removed and
the platform hashtag cap is applied. Values over the platform limit return **422**
`error_type=content_too_long` with `field`/`max_length` details. Editing sets `is_edited=true` and
clears approval.

### Approval workflow

- `POST .../approve` sets `is_approved=true`; `POST .../unapprove` clears it.
- Campaign status is recomputed: `DRAFT` (no variants), `GENERATED` (any unapproved variant) or
  `APPROVED` (all variants approved).
- Editing a variant, regenerating a platform or editing the campaign brief clears affected approvals
  (brief edits clear all approvals).
- Approval alone never publishes. Publishing additionally requires a connected account, an explicit
  schedule and the publisher worker; see [Social accounts](#social-accounts) and
  [Publishing jobs](#publishing-jobs).

### Assets

`POST .../assets` expects `multipart/form-data` with a `file` field:

- Images: `image/jpeg`, `image/png`, `image/webp`.
- Videos: `video/mp4`, `video/webm`, `video/quicktime`.
- Maximum size: `MAX_UPLOAD_SIZE_MB` (default 20 MB). Oversize → 413; unsupported type → 415.
- Files are stored with generated names and streamed only through the authenticated file route;
  there is no public static URL.
- `GET .../file` returns the binary with the stored content type and `Content-Disposition: inline`.
- `DELETE .../assets/{asset_id}` removes the database row and the stored file.

### AI usage and provider

`GET .../ai/usage`:

```json
{
  "used": 3,
  "limit": 30,
  "remaining": 27,
  "period_start": "2026-12-01T00:00:00Z",
  "resets_at": "2027-01-01T00:00:00Z",
  "provider": "mock-template",
  "provider_model": "viralpilot-template-v1",
  "provider_is_mock": true
}
```

`GET .../ai/provider`:

```json
{
  "name": "mock-template",
  "model": "viralpilot-template-v1",
  "is_mock": true,
  "configured": false
}
```

`configured` is `false` for the template engine. If `AI_PROVIDER=openai_compatible` is set without an
API key, the effective provider remains the template engine and both endpoints report it accurately.
Usage events are retained when a campaign is deleted, so deleting work does not refund quota.

---

## Social accounts

Provider behavior is controlled by `SOCIAL_PROVIDER_MODE`:

| Mode | Behavior |
| --- | --- |
| `mock` (default) | Local, deterministic OAuth simulation and simulated publishing. Accounts return `is_mock: true`; no real network is contacted. |
| `live` | Live adapters are not implemented in this build. Every provider call fails with **503** `provider_not_configured`; success is never simulated. |

OAuth credentials are encrypted at rest and are never included in API responses.

### `GET /organizations/{org_id}/social-accounts`

Any member. Returns all accounts plus plan usage:

```json
{
  "items": [
    {
      "id": "sa_...",
      "platform": "INSTAGRAM",
      "account_name": "Instagram demo account",
      "external_account_id": "mock-instagram-abc123",
      "status": "CONNECTED",
      "is_mock": true,
      "last_error": null,
      "last_health_check_at": "2026-12-12T09:15:00Z",
      "created_at": "2026-12-12T09:00:00Z",
      "updated_at": "2026-12-12T09:15:00Z"
    }
  ],
  "used": 1,
  "limit": 1,
  "remaining": 0,
  "provider_mode": "mock"
}
```

`used` counts accounts that are not `DISCONNECTED`; disconnecting frees a plan slot.
`status` is one of `CONNECTED`, `NEEDS_REAUTH`, `ERROR`, `DISCONNECTED`.

### `POST /organizations/{org_id}/social-accounts/connect/{platform}`

Owner, administrator or marketing manager only. `platform` is one of `INSTAGRAM`, `FACEBOOK`,
`TIKTOK`, `X`, `LINKEDIN`, `WHATSAPP`.

```json
{
  "authorize_url": "/api/v1/social-oauth/callback?code=...&state=...",
  "is_mock": true,
  "provider_mode": "mock",
  "platform": "INSTAGRAM"
}
```

Redirect the browser to `authorize_url`. In mock mode this is a local callback. When the active
account count already equals the plan limit → **402** `plan_limit_reached`. In `live` mode → **503**
`provider_not_configured`.

### `DELETE /organizations/{org_id}/social-accounts/{account_id}`

Owner/administrator/marketing manager. Deletes the stored credential and marks the account
`DISCONNECTED`. Returns `{ "message": "Social account disconnected." }`.

### `POST /organizations/{org_id}/social-accounts/{account_id}/check`

Owner/administrator/marketing manager. Runs a provider health check and returns the updated account.
A failed check sets `NEEDS_REAUTH` or `ERROR` with `last_error`; it never reports success on failure.
Mock mode always succeeds; live mode returns **503** `provider_not_configured`.

### `POST /organizations/{org_id}/social-accounts/{account_id}/refresh`

Owner/administrator/marketing manager. Refreshes a stored OAuth credential through the provider and
returns the updated account. The mock provider rotates tokens locally. Errors:

| Condition | Result |
| --- | --- |
| Account disconnected | **409** `account_disconnected` |
| No stored credential | **409** `missing_credential` |
| No refresh token | **409** `missing_refresh_token` |
| Credential cannot be decrypted | **409** `credential_unreadable` |
| Live provider lacks refresh support | **503** `provider_not_configured` |

The refresh token is only replaced when the provider returns a new one. Audit action:
`social.tokens_refreshed`.

### `GET /social-oauth/callback?code=...&state=...`

Public OAuth redirect target. The signed, expiring `state` binds the flow to organization, user and
platform. Responds with **303** to `{FRONTEND_BASE_URL}/social`:

- success: `?connected={PLATFORM}`
- denial: `?error=provider_denied`
- invalid/missing parameters: `?error=invalid_callback`
- expired/bad state: `?error=invalid_oauth_state`
- quota exceeded: `?error=plan_limit_reached`
- live mode without adapters: `?error=provider_not_configured`

---

## Publishing jobs

Scheduling creates one job per selected account from an approved ad variation. Supported statuses:
`SCHEDULED`, `PUBLISHING`, `PUBLISHED`, `FAILED`, `CANCELLED`.

### `GET /organizations/{org_id}/publishing-jobs`

Any member. Optional query parameters: `status` (repeatable), `start`, `end` (ISO datetimes, UTC
comparison), `limit` (1–500, default 200). Results are ordered by `scheduled_for`. Each item includes
a copy snapshot, account reference, attempt counters and retry/publish metadata.

```json
{
  "id": "pj_...",
  "platform": "INSTAGRAM",
  "status": "SCHEDULED",
  "scheduled_for": "2026-12-13T08:00:00Z",
  "timezone": "Africa/Kigali",
  "account": {
    "id": "sa_...",
    "account_name": "Instagram demo account",
    "platform": "INSTAGRAM",
    "is_mock": true
  },
  "headline": "Kigali Gold Coffee",
  "caption": "...",
  "description": "...",
  "cta": "Shop now",
  "hashtags": ["#Kigali", "#Coffee"],
  "script": null,
  "attempt_count": 0,
  "max_attempts": 5,
  "next_retry_at": null,
  "external_post_id": null,
  "last_error": null,
  "published_at": null,
  "ad_project_id": "adp_...",
  "ad_variant_id": "adv_...",
  "created_at": "2026-12-12T09:20:00Z",
  "updated_at": "2026-12-12T09:20:00Z"
}
```

### `GET /organizations/{org_id}/publishing-jobs/options`

Any member. Returns approved variations, connected accounts, the organization timezone and the active
provider mode. The UI uses this to constrain platform-matching selections.

### `POST /organizations/{org_id}/publishing-jobs` → 201

Owner, administrator, marketing manager or content creator.

```json
{
  "variant_id": "adv_...",
  "social_account_ids": ["sa_..."],
  "scheduled_for": "2026-12-13T08:00:00Z",
  "timezone": "Africa/Kigali",
  "idempotency_key": "client-generated-unique-key"
}
```

Rules and errors:

| Condition | Result |
| --- | --- |
| Variation not approved | **409** `variant_not_approved` |
| Account not found in this organization | **404** `social_account_not_available` |
| Account disconnected / needs re-auth / errored | **409** `social_account_unavailable` |
| Account platform differs from variation platform | **422** `platform_mismatch` |
| `scheduled_for` missing a timezone offset | **422** validation error |
| Unknown IANA timezone | **422** `invalid_timezone` |
| More than 10 accounts | **422** validation error |
| Same idempotency key for the same account | Existing job returned, no duplicate |

`timezone` defaults to the organization timezone. Timestamps are stored in UTC after conversion.
The response is the list of created or matched jobs.

### `POST /organizations/{org_id}/publishing-jobs/bulk` → 201

Owner, administrator, marketing manager or content creator. Creates one job per selected account for
each time slot.

```json
{
  "variant_id": "adv_...",
  "social_account_ids": ["sa_..."],
  "scheduled_times": [
    "2026-12-20T08:00:00Z",
    "2026-12-21T08:00:00Z",
    "2026-12-22T08:00:00Z"
  ],
  "timezone": "Africa/Kigali",
  "idempotency_key": "bulk-week-2026-12"
}
```

- 1–20 unique time slots; duplicate times are removed; every time must include a timezone offset.
- 1–10 accounts. All per-job validation and error codes match the single-job endpoint.
- Each time slot derives a stable idempotency key from the client key (`key-0`, `key-1`, …), so an
  identical retry returns the same jobs instead of duplicates.
- Response is the flat list of created or matched jobs.

### `GET /organizations/{org_id}/publishing-jobs/{job_id}`

Any member. Same shape as a list item plus `attempts`:

```json
{
  "attempts": [
    {
      "id": "pa_...",
      "attempt_number": 1,
      "status": "FAILED",
      "error": "Mock provider rejected the publish.",
      "http_status": 500,
      "started_at": "2026-12-13T08:00:00Z",
      "finished_at": "2026-12-13T08:00:01Z"
    }
  ]
}
```

### `POST /organizations/{org_id}/publishing-jobs/{job_id}/cancel`

Owner/administrator/marketing manager/content creator. Only `SCHEDULED` jobs can be cancelled;
otherwise **409** `job_not_cancellable`. Returns the updated job detail.

### `POST /organizations/{org_id}/publishing-jobs/{job_id}/retry`

Owner/administrator/marketing manager/content creator. Only `FAILED` jobs can be retried; otherwise
**409** `job_not_retryable`. Extends the remaining attempt budget and returns the job to `SCHEDULED`.

### Worker behavior

An in-process worker polls due jobs, claims them with a conditional status update, publishes through
the platform provider and records every attempt. Failures retry with exponential backoff up to
`PUBLISHING_MAX_ATTEMPTS`; terminal failures remain `FAILED` with `last_error` for manual retry.
Jobs stuck in `PUBLISHING` after a restart are recovered. In mock mode the external post ID is
simulated and marked accordingly. The worker does not coordinate across API replicas yet.

---

## Trend intelligence

Every endpoint requires the `trend_intelligence` plan feature (Professional, Business or Agency);
other plans receive **402** `plan_upgrade_required` with `errors.feature = "trend_intelligence"`.
Signals are always organization-scoped. Providers return normalized signals; scoring, relevance and
persistence happen in the backend. The `mock-trends` provider is synthetic, deterministic and
labeled (`is_mock = true`); `TREND_PROVIDER_MODE=live` currently returns **503**
`trend_provider_not_configured` until an authorized data source is implemented.

Score methodology (0–100): weighted growth component, engagement signal, search interest when
available, consistency, freshness (`age_days`) and business relevance from the primary profile and
recent ad campaigns. Confidence (0–1) reflects the number of data points and is reduced for mock
signals. Search interest is `null` when the provider does not supply it — never coerced to zero.

### `GET /organizations/{org_id}/trends`

Any organization member with the feature. Query parameters:

| Parameter | Values |
| --- | --- |
| `platform` | `INSTAGRAM`, `FACEBOOK`, `TIKTOK`, `X`, `LINKEDIN`, `WHATSAPP` |
| `category` | `HASHTAG`, `TOPIC`, `PRODUCT`, `FORMAT` |
| `direction` | `RISING`, `STEADY`, `COOLING` |
| `country` | Two-letter country code, e.g. `RW` |
| `q` | Case-insensitive name search |
| `start`, `end` | ISO datetimes filtering `last_seen_at` |
| `limit` | 1–200, default 100 |

```json
{
  "items": [
    {
      "id": "tr_...",
      "platform": "INSTAGRAM",
      "category": "HASHTAG",
      "name": "#KigaliCoffee",
      "country": "RW",
      "region": "Kigali",
      "direction": "RISING",
      "score": 74.2,
      "growth_rate": 31.4,
      "engagement_signal": 81.0,
      "search_interest": null,
      "consistency": 66.3,
      "relevance": 57.0,
      "confidence": 0.61,
      "data_points": 9,
      "age_days": 4,
      "source": "mock-trends",
      "is_mock": true,
      "first_seen_at": "2026-12-12T09:20:00Z",
      "last_seen_at": "2026-12-14T09:20:00Z"
    }
  ],
  "total": 1,
  "provider_mode": "mock",
  "last_refreshed_at": "2026-12-14T09:20:00Z",
  "data_note": "Synthetic mock trend signals for workflow testing only. …"
}
```

### `GET /organizations/{org_id}/trends/recommendations?limit=6`

Any member with the feature. Ranks stored signals by relevance and score, explains each pick
(industry/city match, rising direction, unavailable search interest, platform not connected) and
returns `platform_connected` for each item. `limit` is 1–20.

### `POST /organizations/{org_id}/trends/refresh`

Owner, administrator or marketing manager with the feature. Optional body:

```json
{ "platforms": ["INSTAGRAM", "X"] }
```

Without `platforms`, all six platforms are requested. Refresh fetches signals from the configured
provider, upserts `trend_records`, appends a `trend_observations` snapshot per signal, writes an
audit record and returns the refreshed overview. It is request-driven; no background ingestion
scheduler exists yet. Mock mode contacts no external service.

### `GET /organizations/{org_id}/trends/{trend_id}`

Any member with the feature. Returns the trend plus up to the 30 most recent observations
(`observed_at`, `score`, `growth_rate`, `engagement_signal`, `search_interest`, `data_points`).
Cross-tenant or unknown IDs return **404** `trend_not_found`.

---

## Analytics

Prefix: `/organizations/{org_id}/analytics`. All routes require `advanced_analytics` (Professional+);
CSV additionally requires `report_export` (Business+). Missing metrics are `null`, never zero.

| Method | Path | Access | Notes |
| --- | --- | --- | --- |
| GET | `/overview?days=30&platform=INSTAGRAM` | Any member | Totals, previous totals, deltas, daily series, platform breakdown, metric availability |
| GET | `/posts?days=30&limit=10&order=top` | Any member | Top/bottom post performance from stored metrics |
| GET | `/best-times?days=90&limit=8` | Any member | Slots include `basis`, `confidence`, `sample_size`, `disclaimer` |
| GET | `/audience?platform=...` | Any member | 7×24 activity slots, peak windows and data note |
| POST | `/ingest?days=30` | Owner/admin/marketing manager | Upserts snapshots, post metrics and audience slots through the provider |
| GET | `/report.csv?days=30` | Any member with `report_export` | CSV attachment; same data scope as overview |

Provider mode is controlled by `ANALYTICS_PROVIDER_MODE`. In `mock`, deterministic synthetic rows
are labeled `is_mock`; in `live`, the endpoint returns **503** `analytics_provider_not_configured`.
Best-time `basis` is one of `historical_performance`, `audience_activity`, `rule_of_thumb`.

## AI marketing assistant

Prefix: `/organizations/{org_id}/assistant`. Requires `ai_assistant` (Professional+).

| Method | Path | Access | Notes |
| --- | --- | --- | --- |
| GET | `` | Any member | History plus provider mode/name and mock note |
| POST | `/messages` | Any member | Body `{ "question": "..." }` (3–1000 chars); consumes AI quota |
| DELETE | `/messages` | Owner/admin/marketing manager | Clears organization conversation history |
| GET | `/suggestions` | Any member | Suggested starter questions |
| GET | `/context` | Any member | Profile completeness, platforms, trends, analytics/channel counts, data gaps |

Responses include `evidence[]` (`label`, `value`, `source`), `data_gaps[]`, `suggested_actions[]`,
`provider`, `is_mock` and `data_note`. The default provider is `mock-evidence`; missing data must be
reported as a gap, never filled with fabricated numbers. Assistant generations are metered as
`AIUsageEvent(platform="ASSISTANT")`.

## Campaigns

Prefix: `/organizations/{org_id}/campaigns`.

| Method | Path | Access | Notes |
| --- | --- | --- | --- |
| GET | `?status=ACTIVE&q=coffee&limit=100` | Any member | List campaigns |
| POST | `` | Owner/admin/marketing manager | Create campaign |
| GET | `/{campaign_id}` | Any member | Campaign, attached posts, aggregated results, paid disclaimer |
| PATCH | `/{campaign_id}` | Owner/admin/marketing manager | Partial update |
| DELETE | `/{campaign_id}` | Owner/admin/marketing manager | Deletes campaign and post links |
| POST | `/{campaign_id}/posts` | Owner/admin/marketing manager | Body `{ "publishing_job_id": "pj_..." }` |
| DELETE | `/{campaign_id}/posts/{publishing_job_id}` | Owner/admin/marketing manager | Detach a post |

Create body: `name`, `objective` (`AWARENESS`, `ENGAGEMENT`, `TRAFFIC`, `LEADS`, `SALES`,
`CONVERSIONS`), optional `status`, `start_date`, `end_date`, `target_audience`,
`product_summary`, `budget_cents`, `currency`, `notes`. `end_date` must be on/after `start_date`.
Results aggregate attached publishing jobs only; paid ad spend is excluded.

## Billing

Prefix: `/organizations/{org_id}/billing`.

| Method | Path | Access | Notes |
| --- | --- | --- | --- |
| GET | `` | Any member | Plan, subscription status, usage counters, plan catalog, invoices |
| POST | `/checkout` | Owner only | Body `{ "plan": "PROFESSIONAL" }`; mock activates immediately |
| POST | `/api/v1/billing/webhook` | Provider | Global endpoint outside the org prefix |

Billing provider mode is `BILLING_PROVIDER_MODE`: `mock` (default) records a labeled paid mock
invoice and activates the plan; `live` returns **503** `billing_provider_not_configured` until
configured. Mock webhook requires `X-Mock-Billing-Secret: {BILLING_WEBHOOK_SECRET}`; events are
idempotent by `(provider, event_id)` and replayed events return `handled: false`. Downgrades that
exceed lower-plan limits return **409** `plan_limit_exceeded` with usage details.

Checkout response: `plan`, `activated`, `amount_cents`, `currency`, `provider`, `is_mock`,
`checkout_url`, `invoice`, `message`. A non-null `checkout_url` means redirect the browser.

## Notifications

Prefix: `/organizations/{org_id}/notifications`. Any member; notifications are scoped to the user.

| Method | Path | Notes |
| --- | --- | --- |
| GET | `?limit=50&unread_only=true` | `items`, `total`, `unread_count` |
| POST | `/{notification_id}/read` | Marks one notification read |
| POST | `/read-all` | Marks all visible notifications read |

Types: `PUBLISH_SUCCESS`, `PUBLISH_FAILED`, `UPCOMING_POST`, `ACCOUNT_DISCONNECTED`,
`PERMISSION_EXPIRING`, `TREND_DISCOVERY`, `PERFORMANCE_MILESTONE`, `SUBSCRIPTION_EVENT`. Email
notifications go to managers for publish failures, account disconnects and subscription events.

## Administration (platform SUPER_ADMIN)

Every endpoint requires a bearer token whose user has `platform_role = SUPER_ADMIN`; otherwise 403.

| Method | Path | Query / body |
| --- | --- | --- |
| GET | `/admin/stats` | — |
| GET | `/admin/organizations` | `search`, `limit`, `offset` |
| GET | `/admin/users` | `search`, `limit`, `offset` |
| PATCH | `/admin/users/{user_id}/status` | `{ "is_active": false }` |

`GET /admin/stats`:

```json
{
  "total_users": 12,
  "active_users": 11,
  "total_organizations": 8,
  "total_business_profiles": 9,
  "total_members": 14
}
```

Search matches organization name/slug or user name/email (case-insensitive substring). Disabling
your own account returns 400. Status changes are audited.

---

## Quick curl tour

```bash
# login
curl -s -X POST http://localhost:3000/api/v1/auth/login \
  -H "Content-Type: application/json" \
  -d '{"email":"demo@viralpilot.ai","password":"ViralPilot2026!"}'

# authenticated request (replace TOKEN and ORG_ID)
curl -s http://localhost:3000/api/v1/organizations/ORG_ID/dashboard \
  -H "Authorization: Bearer TOKEN"

# refresh
curl -s -X POST http://localhost:3000/api/v1/auth/refresh \
  -H "Content-Type: application/json" \
  -d '{"refresh_token":"REFRESH_TOKEN"}'

# create an ad campaign, then generate two platform variants
curl -s -X POST http://localhost:3000/api/v1/organizations/ORG_ID/ad-projects \
  -H "Authorization: Bearer TOKEN" -H "Content-Type: application/json" \
  -d '{"product_name":"Kigali Gold Coffee","product_description":"Single-origin Arabica roasted weekly in Kigali.","target_audience":"Coffee lovers in Kigali","objective":"SALES","tone":"promotional"}'

curl -s -X POST http://localhost:3000/api/v1/organizations/ORG_ID/ad-projects/PROJECT_ID/generate \
  -H "Authorization: Bearer TOKEN" -H "Content-Type: application/json" \
  -d '{"platforms":["INSTAGRAM","X"]}'

# upload an asset
curl -s -X POST http://localhost:3000/api/v1/organizations/ORG_ID/ad-projects/PROJECT_ID/assets \
  -H "Authorization: Bearer TOKEN" -F "file=@creative.png"

# start a mock social connection (open authorize_url in a browser to finish)
curl -s -X POST http://localhost:3000/api/v1/organizations/ORG_ID/social-accounts/connect/INSTAGRAM \
  -H "Authorization: Bearer TOKEN"

# list connected accounts, then schedule an approved variation
curl -s http://localhost:3000/api/v1/organizations/ORG_ID/social-accounts \
  -H "Authorization: Bearer TOKEN"

curl -s -X POST http://localhost:3000/api/v1/organizations/ORG_ID/publishing-jobs \
  -H "Authorization: Bearer TOKEN" -H "Content-Type: application/json" \
  -d '{"variant_id":"VARIANT_ID","social_account_ids":["ACCOUNT_ID"],"scheduled_for":"2026-12-13T08:00:00Z","timezone":"Africa/Kigali","idempotency_key":"demo-schedule-001"}'
```

The backend test suite (`backend/tests/`) is the executable reference for edge cases, including role
hierarchy, last-owner protection, refresh reuse, plan limits, ad quota 402s, asset validation,
social-connection quotas, publishing idempotency, worker retries and
tenant isolation.
