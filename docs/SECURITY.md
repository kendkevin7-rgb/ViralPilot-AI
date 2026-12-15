# ViralPilot AI — Security Documentation

Phase 1–4 security posture and known limitations. This is an engineering document, not a compliance
certification.

## 1. Assets to protect

- User credentials and password hashes.
- Access and refresh tokens (session takeover risk).
- One-time verification/reset/invitation tokens.
- Tenant data: organizations, memberships, business profiles, ad campaign briefs/variants, uploaded
  creative assets, AI usage events, social accounts, publishing jobs/attempts, trend records/
  observations and audit logs.
- Social OAuth access/refresh tokens (account takeover risk if decrypted).
- Platform administration capability (`SUPER_ADMIN`).
- Secrets: `JWT_SECRET`, `TOKEN_ENCRYPTION_KEY`, SMTP credentials, database credentials, optional AI
  provider API key and future social-provider app secrets.

## 2. Threat model (prioritized)

| Threat | Mitigation | Residual risk / next step |
| --- | --- | --- |
| Credential stuffing / brute force | bcrypt cost 12, auth rate limit 20/min/IP, uniform "Email or password is incorrect", failed-login audit | In-memory limiter resets per instance; add Redis + account lockout/backoff, MFA |
| Token theft via XSS | Short access-token lifetime, rotating refresh tokens, server-side revocation | Tokens live in `localStorage`, readable by injected JS. Harden CSP/input escaping and migrate to httpOnly SameSite cookies + CSRF tokens |
| Refresh-token replay | High-entropy tokens (48 random bytes) stored as SHA-256 hashes, rotation on use, reuse detection revokes all active tokens | Token theft before rotation is indistinguishable from legitimate use; add device/session management UI |
| Social credential theft at rest | OAuth access/refresh tokens Fernet-encrypted; ciphertext excluded from all API schemas; disconnect deletes the credential; production requires `TOKEN_ENCRYPTION_KEY` | No key rotation/versioning and no automatic token refresh yet. Compromised key decrypts all stored credentials until re-encrypted |
| OAuth callback abuse / cross-tenant connection | Signed, expiring state JWT binds organization, user and platform; callback rejects missing/bad state; account creation is organization-scoped | Live adapters must additionally validate provider `code`, redirect URI and app secrets; mock mode is not a security boundary |
| Publishing to the wrong account / duplicate posts | Platform match enforced, connected-status required, per-account idempotency digest, conditional job claiming | Duplicate prevention depends on the client-supplied key; live provider APIs must provide their own idempotency/fingerprint where available |
| Cross-tenant access (IDOR) | Membership lookup for every organization route, tenant filters in services, 404 for non-members | Add automated authorization fuzzing as more routes are added |
| Privilege escalation | Role allowlists per route, role-rank rules, only owners assign `OWNER`, last-owner protection | Add tests for every future role capability |
| Account enumeration | Generic forgot-password and login responses | Registration/invite conflicts still reveal account existence to admins; acceptable for team invites, revisit for public signup |
| Invitation abuse | Single-use hashed tokens, email binding on accept, 7-day expiry, pending-invite limits | Rate-limit invite creation per org; add email-domain allowlists for agencies |
| Mass assignment | Pydantic schemas expose only allowed fields; `exclude_unset` updates | Review every new schema. Ad variant updates accept only copy fields |
| Malicious file upload | Image/video MIME allowlist, 20 MB streaming limit, generated storage names, tenant/project path scoping, authenticated download route, resolved-path containment check | Content is not re-encoded or malware-scanned; add object storage + AV scanning before accepting untrusted media at scale |
| AI provider data egress | External provider is opt-in via operator env; default template engine is fully offline; only campaign brief text is sent | Once enabled, brief data leaves the deployment. Review the provider's retention/training terms and add a DPA |
| Prompt injection / unsafe model output | System prompt forbids invented facts and guaranteed virality; output is parsed into fixed fields and clipped to platform limits; all generated copy is labeled and remains a draft until a manager approves | LLM output is untrusted text; no automated factuality/safety classifier. Never auto-publish. Add moderation if outputs are surfaced publicly |
| AI provider key leakage | Key read only from backend env, never serialized into API responses or logs; provider status exposes name/model only | Protect env files and secret manager; rotate on exposure. Provider HTTP errors are logged without key material |
| Path/URL injection | Website/avatar/logo URLs must start with `http://`/`https://`; asset paths are server-generated and resolved under `UPLOAD_DIR` | `AI_API_BASE` is operator-set, not user input; if user-configurable provider URLs are added, block SSRF (private IPs, metadata endpoints) |
| Brute force on reset/verification tokens | 48-byte random tokens, hashed at rest, single-use, short expiry, rate-limited requests | Add per-account throttling and alerting |
| Rate-limit bypass / DoS | Global 240/min, auth 20/min, proxy-aware client IP | Single-process store; put a WAF/edge limiter in front in production |
| Secret leakage | Env vars only, `.env` git-ignored, production startup guard, templates contain no real secrets | Add secret scanning in CI; use a managed secret store |
| Debug data exposure | `/docs`, `/redoc`, `/openapi.json` disabled when `ENVIRONMENT=production`; tracebacks only when `DEBUG=true` | Ensure production environment variables are correct; fail-closed config exists for JWT/debug but not for docs |
| Admin abuse | Platform-only guard, self-disable blocked, status changes audited | Add immutable admin audit export and least-privilege admin roles |
| Session fixation after password change | Password reset/change revokes active refresh tokens | Existing access JWTs remain valid until expiry (≤30 min); shorten if needed |

## 3. Authentication details

- Passwords: bcrypt, per-password salt, configurable cost (`BCRYPT_ROUNDS`, default 12). Password policy:
  10–128 characters with at least one letter and one number.
- Access tokens: JWT HS256 with `sub`, `iss`, `aud`, `exp`, `iat`, `typ=access`. Lifetime 30 minutes.
  Validation checks signature, issuer, audience, expiry and token type. Users are reloaded from the
  database on every request, so disabling an account takes effect immediately for authenticated routes.
- Refresh tokens: 48 random bytes (384 bits); only SHA-256 hashes are stored. Rotated on every refresh.
  Reuse of a rotated token revokes **all** active refresh tokens for that user. Lifetime 14 days.
- One-time tokens (email verification, password reset, invitations): random values, SHA-256 hashed at
  rest, purpose-bound, single-use, expiring.
- Cookies are not used, so CSRF does not apply to the API's bearer-token flow. If you move tokens to
  cookies, you must add CSRF protection and `SameSite`/`Secure` settings.
- Disabled accounts cannot authenticate and are rejected by `get_current_user`.
- Logout revokes the presented refresh token; it does not invalidate already-issued access JWTs
  (they expire within 30 minutes).

## 4. Authorization details

- Platform role `SUPER_ADMIN` gates `/api/v1/admin/*`; all other users are `USER`.
- Organization roles: `OWNER` > `ADMIN` > `MARKETING_MANAGER` > `CONTENT_CREATOR` > `ANALYST`.
- Membership is resolved from the URL organization ID and the authenticated user; non-members receive
  404 to avoid confirming tenant existence.
- Role changes follow rank rules; only owners may grant `OWNER`; the last owner cannot be demoted or
  removed. Ownership transfer is a deliberate service operation.
- All profile, member, invitation, ad campaign, variant, asset and usage queries are scoped by
  organization ID.
- Ad campaign creation/editing/generation/asset management is limited to `OWNER`, `ADMIN`,
  `MARKETING_MANAGER` and `CONTENT_CREATOR`; approval is limited to the first three; campaign deletion
  is limited to `OWNER`/`ADMIN`.
- Frontend route guards and the admin UI are UX controls only; the API is the enforcement point.

## 5. Input validation and output safety

- Pydantic v2 validates every request body, query parameter and path variable.
- Field lengths, email format, country code shape, brand-tone allowlist and URL prefixes are enforced.
- Ad platform, objective and tone values are enum-checked. Selected platforms are deduplicated, and
  variant copy is normalized and clipped to per-platform limits both at generation and edit time.
- Uploads are checked against a MIME allowlist and a byte limit while streaming; empty files are
  rejected. Original filenames are stored for display only and sanitized.
- SQL access uses SQLAlchemy parameter binding; no raw SQL with user input.
- React escapes rendered content by default. Generated copy is rendered as plain text. Do not
  introduce `dangerouslySetInnerHTML` with user or provider content. Add a sanitizer if rich content
  rendering becomes necessary.
- The API returns uniform error bodies without stack traces in production; validation errors name the
  field and reason without echoing secrets or provider prompts.
- CORS is restricted to configured origins; credentials are allowed only for those origins.

## 6. Rate limiting and anti-abuse

- `slowapi` with in-memory storage.
- Auth endpoints: 20 requests/minute/IP. Global default: 240 requests/minute/IP.
- Rate-limit headers are returned (`Response` parameters are present on decorated endpoints).
- Production recommendation: Redis-backed storage, edge/WAF rate limiting, per-account login backoff,
  alerting on repeated 401/429 spikes.

## 7. Security headers

Set by middleware on API responses:

- `X-Content-Type-Options: nosniff`
- `X-Frame-Options: DENY`
- `Referrer-Policy: strict-origin-when-cross-origin`
- `Permissions-Policy: camera=(), microphone=(), geolocation=()`
- `Strict-Transport-Security` (production only)

Next.js/edge TLS termination should add a Content-Security-Policy and HTTPS redirect at the proxy.
A strict CSP is planned alongside the cookie migration.

## 8. Secrets and configuration

- `backend/.env` is git-ignored; `.env.example` contains placeholders only.
- `JWT_SECRET` must be 16+ characters; production requires 32+ and rejects the default value.
- Production startup fails if `DEBUG=true`.
- Never log tokens, passwords, SMTP credentials or full request bodies containing them. Audit details
  intentionally exclude raw tokens and password hashes.
- Rotate any secret that is pasted into a chat, ticket or log. Rotating `JWT_SECRET` invalidates all
  access tokens (users sign in again); refresh tokens remain valid until expiry unless revoked.
- `AI_API_KEY` is optional. Leave it empty for the offline template engine. Do not reuse a provider key
  across deployments; scope it to the minimum spend/usage allowed by the provider.
- Email links use `FRONTEND_BASE_URL`; set it to the real HTTPS origin in production.

## 9. Logging and auditing

- Structured application logs to stdout and `backend/logs/`.
- Audit events include auth success/failure, organization updates, member/role changes, invitations,
  profile changes, ad campaign creation/generation/brief and variant edits/approvals/withdrawals,
  asset upload/deletion, campaign deletion and admin status changes, with actor, organization, IP and
  timestamp.
- Audit logs are readable by organization owners/admins through the API.
- AI provider failures are logged with exception class/status only; prompts, generated copy and API
  keys are not logged. Uploaded file bytes are never logged.
- Avoid placing personal data beyond what is needed in `details`. Debug tracebacks are returned only
  in development.

## 10. Email security

- Console backend prints links to local logs for development only.
- SMTP configuration uses TLS by default (`SMTP_USE_TLS=true`).
- Verification, reset and invitation tokens are never stored in plaintext.
- Production should use a reputable transactional email provider with SPF/DKIM/DMARC configured.

## 11. Known limitations (must be addressed before public production)

1. **localStorage tokens** — vulnerable to XSS. Migrate to httpOnly, Secure, SameSite cookies and add
   CSRF protection; add a strict CSP.
2. **SQLite defaults** — enable PostgreSQL, enforce TLS, restrict network access, and manage backups.
3. **In-memory rate limiting** — use Redis before running multiple API replicas.
4. **No MFA** — add TOTP/WebAuthn for owners and super admins.
5. **No email deliverability hardening** — SMTP alone is not reputation management.
6. **No automated dependency scanning / SAST in CI** — add `pip-audit`, `npm audit`, secret scanning.
7. **No session/device management UI** — users cannot review or revoke individual sessions.
8. **No password breach check** — consider a k-anonymity check or deny common passwords.
9. **No CSRF middleware** — fine for bearer headers today; required if cookies are adopted.
10. **Docker/HTTPS deployment not yet exercised** — validate on staging before launch.
11. **Browser E2E coverage is a starting suite** — Playwright covers auth, navigation and core
    workspace pages; extend it to invites, admin, the ad studio, social/publishing, analytics,
    assistant and billing flows.
12. **Backups, retention and deletion policy** — define before storing real customer data; includes
    uploaded media, AI usage events and encrypted OAuth credentials.
13. **Uploaded media is not malware-scanned or re-encoded** — add scanning, image re-encoding and
    object storage before accepting untrusted files at scale.
14. **External AI provider is untested live** — validate contract, timeout, rate-limit and data
    processing terms on staging before enabling it for customers.
15. **No automated AI content moderation** — output remains a draft requiring human approval; do not
    auto-publish.
16. **No live social provider** — connections and publishing are mock-only. Real OAuth app review,
    scopes, token refresh, rate-limit handling and provider error mapping are still required. Live
    mode fails closed with 503 rather than faking success.
17. **OAuth credentials lack key rotation and refresh** — rotating `TOKEN_ENCRYPTION_KEY` breaks
    existing credentials; implement versioned keys and re-encryption before production rotation.
18. **In-process publisher** — a single thread, no cross-replica coordination. Replace with a shared
    queue before scaling horizontally; stale-job recovery runs on restart only.
19. **Mock publishing produces simulated post IDs** — these are not external evidence of
    publication; the UI labels them as mock.

## 12. Production security checklist

- [ ] `ENVIRONMENT=production`, `DEBUG=false`.
- [ ] Unique 48-byte `JWT_SECRET` from a secret manager.
- [ ] `TOKEN_ENCRYPTION_KEY` generated, stored in the secret manager and backed up with the database.
- [ ] PostgreSQL with TLS, least-privilege DB user, automated backups and tested restore.
- [ ] HTTPS only; HSTS; CSP; secure proxy headers; restrict `/docs` (already disabled in production).
- [ ] SMTP/provider credentials configured; SPF/DKIM/DMARC verified.
- [ ] Real `FRONTEND_BASE_URL` and CORS allowlist (exact origins, no wildcards).
- [ ] Upload storage mounted on persistent, access-controlled storage with backups and retention.
- [ ] AI provider decision recorded: keep the offline template engine, or set `AI_PROVIDER`,
      `AI_API_BASE`, `AI_API_KEY` and `AI_MODEL` with reviewed data-processing terms.
- [ ] Social provider decision recorded; `SOCIAL_PROVIDER_MODE=mock` is simulation only and must be
      labeled as such. `live` requires implemented, reviewed adapters.
- [ ] Publisher worker enabled on exactly one API instance until a shared queue is deployed.
- [ ] Redis-backed rate limiting and WAF/edge protection.
- [ ] Log aggregation, alerting on auth failures, 429s and 5xxs; audit-log retention.
- [ ] Dependency and container scanning in CI; least-privilege runtime containers.
- [ ] Backups encrypted; data retention/deletion policy documented.
- [ ] MFA for super admins and owners.
- [ ] Incident-response contacts and token-revocation runbook.
- [x] Browser E2E smoke suite passing in CI (extend to a full authorization regression suite).

## 13. Reporting a vulnerability

Do not open a public issue for security problems. Contact the maintainers privately with reproduction
steps and impacted versions. There is no formal bug-bounty program.
