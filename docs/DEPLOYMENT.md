# ViralPilot AI — Deployment Guide

Phases 1–4 deploy as two services plus persistent storage:

1. **API** — FastAPI/uvicorn (`backend/`)
2. **Web** — Next.js (`frontend/`)
3. **Database** — PostgreSQL recommended; SQLite acceptable only for single-instance evaluation
4. **Media storage** — local directory (`UPLOAD_DIR`) or any S3-compatible bucket (`STORAGE_BACKEND=s3`,
   e.g. Cloudflare R2) for ad assets; local mode needs a persistent volume in Docker

The Next.js server proxies `/api/v1/*` to the API, so browsers only need the web origin in the common
case. Direct API origins must be added to `BACKEND_CORS_ORIGINS` if used.

> **Honesty note:** the Docker images and compose file are provided but were not built in the
> development environment (Docker was unavailable). Validate them on staging before relying on them.

> **No servers?** Section 10 walks through a free-tier deployment (Vercel + Render + Neon + optional
> Cloudflare R2) for demos and early testing.

---

## 1. Environment variables

### Backend (required in production)

| Variable | Production guidance |
| --- | --- |
| `ENVIRONMENT` | `production` |
| `DEBUG` | `false` (startup fails otherwise) |
| `JWT_SECRET` | 48+ random bytes from a secret manager; startup rejects weak/default values |
| `DATABASE_URL` | `postgresql+psycopg://user:pass@host:5432/viralpilot` |
| `BACKEND_CORS_ORIGINS` | Exact HTTPS web origin(s), comma-separated |
| `FRONTEND_BASE_URL` | `https://app.your-domain.com` (used in email links) |
| `EMAIL_BACKEND` | `smtp` (console prints links and is not acceptable for real users) |
| `SMTP_HOST/PORT/USERNAME/PASSWORD/USE_TLS`, `EMAIL_FROM` | Transactional email provider |
| `BCRYPT_ROUNDS` | `12` (raise after benchmarking) |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | `30` (lower if policy requires) |
| `REFRESH_TOKEN_EXPIRE_DAYS` | `14` |
| `RATE_LIMIT_AUTH`, `RATE_LIMIT_DEFAULT` | Keep or tighten at the edge |
| `STORAGE_BACKEND` | `local` (default) writes to `UPLOAD_DIR`; `s3` stores assets in any S3-compatible bucket (AWS S3, Cloudflare R2, Backblaze B2, MinIO) so uploads survive redeploys on stateless hosts |
| `UPLOAD_DIR` | Used when `STORAGE_BACKEND=local`. Persistent writable directory for ad assets, e.g. `/data/uploads` in Docker. Defaults to `backend/uploads` locally |
| `S3_BUCKET`, `S3_ENDPOINT_URL`, `S3_REGION` | Required when `STORAGE_BACKEND=s3`. R2 example: endpoint `https://<account>.r2.cloudflarestorage.com`, region `auto` |
| `S3_ACCESS_KEY_ID`, `S3_SECRET_ACCESS_KEY` | Bucket credentials scoped to the media bucket (object read/write only) |
| `MAX_UPLOAD_SIZE_MB` | `20` by default; lower if memory/disk policy requires (streamed to disk, not buffered) |
| `AI_PROVIDER` | `mock` (default, offline template engine) or `openai_compatible` |
| `AI_API_BASE` | OpenAI-compatible base URL including `/v1`, e.g. `https://provider.example.com/v1` |
| `AI_API_KEY` | Provider key; **empty means the template engine is used even if `AI_PROVIDER=openai_compatible`** |
| `AI_MODEL` | Provider model identifier |
| `AI_TIMEOUT_SECONDS` | Request timeout, default `30` |
| `TOKEN_ENCRYPTION_KEY` | **Required in production.** Fernet key used to encrypt OAuth credentials. Startup refuses to run without it |
| `SOCIAL_PROVIDER_MODE` | `mock` for simulation only, or `live` (currently every live call returns 503 until adapters are implemented) |
| `SOCIAL_STATE_EXPIRE_MINUTES` | OAuth state lifetime, default `15` |
| `TREND_PROVIDER_MODE` | `mock` produces deterministic synthetic trend signals for workflow testing (labeled as simulation); `live` returns 503 until an authorized data source is implemented |
| `BACKEND_BASE_URL` | Public API base, e.g. `https://api.your-domain.com`, used to build the OAuth callback URL |
| `PUBLISHER_WORKER_ENABLED` | Keep `true` on exactly one API instance until a shared queue exists |
| `PUBLISHER_POLL_SECONDS`, `PUBLISHER_BATCH_SIZE` | Worker polling cadence/batch |
| `PUBLISHING_MAX_ATTEMPTS`, `PUBLISHING_RETRY_BASE_SECONDS`, `PUBLISHING_RETRY_MAX_SECONDS` | Retry policy |
| `SUPERADMIN_*` | Only for initial seeding; remove after bootstrap |

Generate secrets:

```bash
python -c "import secrets; print(secrets.token_urlsafe(48))"   # JWT_SECRET
# TOKEN_ENCRYPTION_KEY (Fernet, 32 url-safe base64 bytes)
python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
```

### Frontend

| Variable | Purpose |
| --- | --- |
| `BACKEND_ORIGIN` | Server-side proxy target, e.g. `http://backend:8000` in compose or `http://127.0.0.1:8000` manually |
| `NEXT_PUBLIC_API_URL` | Browser API base; keep `/api/v1` to use the proxy |

`BACKEND_ORIGIN` is read when `next.config.ts` is evaluated. For immutable images, build with the
correct `BACKEND_ORIGIN` build arg (compose does this); otherwise rebuild on change.

---

## 2. Docker Compose (single host)

Files: `docker-compose.yml`, `backend/Dockerfile`, `frontend/Dockerfile`, `.env.example`.

```bash
cp .env.example .env
# edit .env: set JWT_SECRET (32+ chars; 48+ preferred) and TOKEN_ENCRYPTION_KEY
python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
docker compose up --build -d
docker compose logs -f backend
```

URLs:

- Web: <http://localhost:3000>
- API docs: disabled because the compose stack runs with `ENVIRONMENT=production`; use
  `http://localhost:8000/api/v1/health` to verify. Temporarily set `ENVIRONMENT=development` to expose
  `/docs` on a trusted staging host.
- Health: `GET http://localhost:8000/api/v1/health`

The backend container runs `alembic upgrade head` before starting uvicorn. SQLite data is stored in
the `backend_data` volume at `/data/viralpilot.db`; uploaded ad assets are stored in the same volume
under `/data/uploads` (`UPLOAD_DIR`). Both must persist across container replacement. If media is
expected to grow, mount a dedicated volume for `/data/uploads` (or switch to object storage) and
include it in backups. Keep the publisher worker enabled on exactly one API instance; it is an
in-process thread and does not coordinate across replicas. `TOKEN_ENCRYPTION_KEY` must be backed up
with the database — losing it makes stored OAuth credentials unreadable.

Seed once (demo is **not** for production):

```bash
docker compose exec backend python seed.py --demo
```

Production seeding should only create the super admin via `SUPERADMIN_EMAIL/PASSWORD`; omit `--demo`.

### Switching compose to PostgreSQL

1. Uncomment the `db` service in `docker-compose.yml` (or use a managed database).
2. Set for the backend: `DATABASE_URL=postgresql+psycopg://viralpilot:${POSTGRES_PASSWORD}@db:5432/viralpilot`.
3. Start the stack; migrations run automatically.
4. Back up the volume before major upgrades.

---

## 3. Manual deployment (no Docker)

### Build

```bash
# Backend
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

# Frontend
cd ../frontend
npm ci
BACKEND_ORIGIN=http://127.0.0.1:8000 npm run build
```

### Run

```bash
# API (from backend/, with production env exported)
mkdir -p /var/lib/viralpilot/uploads   # or your chosen UPLOAD_DIR
alembic upgrade head
uvicorn app.main:app --host 127.0.0.1 --port 8000 --workers 2

# Web (from frontend/)
npm start -- -p 3000
```

`uvicorn --workers` is safe only with a shared database and Redis-backed rate limiting; with the
in-memory limiter, each worker has its own counters.

### Process supervision

Use systemd, supervisord or a container orchestrator. Restart on failure, run as a non-root user, set
`WorkingDirectory`, load env from a protected file, and enable stdout/stderr logging.

Example systemd unit for the API (adjust paths/user):

```ini
[Unit]
Description=ViralPilot AI API
After=network.target postgresql.service

[Service]
User=viralpilot
WorkingDirectory=/srv/viralpilot/backend
EnvironmentFile=/etc/viralpilot/backend.env
ExecStart=/srv/viralpilot/backend/.venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 8000
Restart=always
RestartSec=3

[Install]
WantedBy=multi-user.target
```

Run the frontend similarly with `npm start` (or deploy the Next.js build to a Node-capable host).

---

## 4. Reverse proxy and TLS

Terminate TLS at nginx/Caddy/ALB and forward both services. Web can live at `app.example.com`; the
Next.js proxy forwards API calls server-to-server, so the API can remain private. If exposing the API
directly at `api.example.com`, update CORS and the frontend `NEXT_PUBLIC_API_URL`.

Caddy example:

```caddyfile
app.example.com {
    reverse_proxy 127.0.0.1:3000
}
```

nginx example (web):

```nginx
server {
    listen 443 ssl http2;
    server_name app.example.com;

    ssl_certificate     /etc/letsencrypt/live/app.example.com/fullchain.pem;
    ssl_certificate_key /etc/letsencrypt/live/app.example.com/privkey.pem;

    location / {
        proxy_pass http://127.0.0.1:3000;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    }
}

server {
    listen 80;
    server_name app.example.com;
    return 301 https://$host$request_uri;
}
```

Add a Content-Security-Policy at the edge (planned in the app). Ensure `X-Forwarded-For` is trusted
only from the proxy so rate limiting cannot be spoofed.

---

## 5. Database operations

- **Migrations:** `alembic upgrade head` on every release, before starting new API code. Use a
  migration job/step, not concurrent app startup on multi-replica deployments (the compose single
  instance runs it in CMD; production should run it once).
- **Backups:** automated daily backups + WAL archiving for PostgreSQL; test restores. For SQLite,
  stop the process or use the SQLite backup API before copying the file. Back up `UPLOAD_DIR`
  separately; database rows reference media by relative path.
- **Asset storage:** local disk is single-host. Before horizontal scaling, move uploads to shared
  object storage (S3-compatible) behind the same authenticated download route, or pin projects to a
  host. Do not expose `UPLOAD_DIR` as a public static directory.
- **Connection pool:** SQLAlchemy defaults are fine to start; tune `pool_size`/`max_overflow` for
  production load.
- **Least privilege:** the app role needs schema DDL rights for migrations but not superuser.
- **Time:** store UTC; the UI localizes with each organization's timezone where applicable.

## 6. Health checks and observability

- Liveness/readiness: `GET /api/v1/health` (no database dependency yet; add a DB ping before using it
  for readiness in orchestration).
- Compose includes an HTTP healthcheck for the backend and `depends_on` for the web service.
- Logs: structured log lines on stdout; add aggregation (Loki/CloudWatch/Datadog).
- Audit logs: per-organization in the database; define retention and export.
- Alerts to add: 5xx rate, auth failure spikes, 429 spikes, migration failures, backup failures,
  certificate expiry, disk usage.

## 7. Scaling and hardening roadmap

1. PostgreSQL + connection pooling.
2. Redis for rate limiting and future job queues.
3. Shared object storage for uploaded media (`STORAGE_BACKEND=s3` already supports S3-compatible
   buckets) before multiple API replicas.
4. AI provider: decide template vs external; if external, verify egress/timeout/rate-limit behavior
   and record the provider's data-processing terms.
5. Centralized secrets and automatic rotation.
6. Multiple API replicas behind a load balancer; shared session store remains DB-backed.
7. Durable shared job queue/worker for publishing and scheduled trend ingestion; until then run the
   in-process publisher on a single API instance and trigger trend refresh from the UI.
8. CDN/cache for static assets; WAF/bot protection.
9. Staged rollout: staging → smoke tests → production; zero-downtime deploys.

## 8. Release checklist

- [ ] Tests pass (`pytest`), frontend `npm run lint && npm run build`.
- [ ] Migrations reviewed and applied once (Phase 2 adds ad tables; Phase 3 adds social accounts,
      OAuth credentials, publishing jobs and attempts; Phase 4 adds trend records and observations).
- [ ] Environment variables set; no default JWT secret; `DEBUG=false`; `TOKEN_ENCRYPTION_KEY` backed
      up and stable.
- [ ] Storage configured: either `UPLOAD_DIR` is writable and persistent, or `STORAGE_BACKEND=s3`
      with a verified bucket upload/download/delete; `MAX_UPLOAD_SIZE_MB` matches policy.
- [ ] AI provider choice recorded; if `openai_compatible`, key/base/model set and a generation tested
      with the intended data-processing terms.
- [ ] Trend provider choice recorded. `mock` is simulation only; connect an authorized source before
      presenting trend values as real market data.
- [ ] Social provider choice recorded. `mock` is simulation only; `live` is not available until real
      adapters are implemented. Exactly one API instance runs the publisher worker.
- [ ] SMTP configured and a real verification/reset email tested.
- [ ] CORS and `FRONTEND_BASE_URL` match the deployed HTTPS origin; `BACKEND_BASE_URL` matches the
      public API origin used for OAuth callbacks.
- [ ] Health endpoints reachable through the proxy; login, one tenant-scoped flow, one ad
      generation/upload/download flow and one mock connect → schedule → simulated publish flow
      smoke-tested.
- [ ] Backups taken/verified before destructive migrations, including upload media.
- [ ] Logs and alerts receiving events; admin seed limited or removed.
- [ ] Documented rollback: redeploy previous image and reverse only with a tested downgrade plan.

## 9. Rollback notes

- Keep the previous release artifact/image available.
- Alembic downgrades exist for the initial, AI studio and social/publishing migrations. For future
  data migrations, prefer forward-fix scripts or additive migrations. Test `alembic downgrade -1` on
  staging first.
- Restoring a database backup is the safest rollback for destructive schema changes.
- Uploaded media is not reverted by database rollback; back up and restore `UPLOAD_DIR` consistently
  with the database snapshot.

## 10. Free-tier demo deployment (Vercel + Render + Neon + R2)

A zero-cost stack for demos and early users. Trade-offs: Render free services sleep after ~15 minutes
idle (slow first request), and free tiers have no SLA.

| Piece | Free service | Notes |
| --- | --- | --- |
| Web (Next.js) | Vercel | Import the repo, root directory `frontend`, framework Next.js |
| API (FastAPI) | Render Web Service (free) | Root `backend`, sleep after idle |
| Database | Neon Postgres (free) | Replace SQLite before real users |
| Media | Cloudflare R2 (10 GB free) | Set `STORAGE_BACKEND=s3`; local disk is ephemeral on Render |
| Email | Brevo (300/day) or Resend (100/day) | `EMAIL_BACKEND=smtp` |
| AI | Groq / Gemini / OpenRouter free tiers | `AI_PROVIDER=openai_compatible` |

### API on Render

1. New Web Service → repo → root directory `backend`.
2. Build command: `pip install -r requirements.txt`; start command:
   `uvicorn app.main:app --host 0.0.0.0 --port $PORT`.
3. Environment variables (minimum):
   `ENVIRONMENT=production`, `DEBUG=false`, `DATABASE_URL` (Neon URL with `postgresql+psycopg://`),
   `JWT_SECRET`, `TOKEN_ENCRYPTION_KEY`, `BACKEND_CORS_ORIGINS=https://<app>.vercel.app`,
   `FRONTEND_BASE_URL=https://<app>.vercel.app`, `BACKEND_BASE_URL=https://<api>.onrender.com`,
   `EMAIL_BACKEND=smtp` + `SMTP_*` + `EMAIL_FROM`, `AI_PROVIDER=openai_compatible` + `AI_*`,
   `STORAGE_BACKEND=s3` + `S3_*`.
4. Run migrations once (Render Shell): `alembic upgrade head`.
5. Create the super admin (Render Shell): set `SUPERADMIN_EMAIL/PASSWORD` env vars, run `python seed.py`,
   then remove them. Never run `python seed.py --demo` in production.

### Web on Vercel

1. Import the repo; root directory `frontend`; framework preset Next.js.
2. Environment variable: `BACKEND_ORIGIN=https://<api>.onrender.com` (server-side proxy target).
   `NEXT_PUBLIC_API_URL` can stay at `/api/v1`.
3. Deploy, then confirm `https://<app>.vercel.app` appears in the API `BACKEND_CORS_ORIGINS`.

### Verify

- `GET https://<api>.onrender.com/api/v1/health` returns OK.
- Register a user, verify email, create an ad project, upload and download an asset (exercises S3).
- Generate copy (exercises the AI provider) and check `/ai/provider` reflects the real provider.

Free-tier limitations to revisit before charging users: Render sleep/no SLA, R2 10 GB, email daily caps,
AI free-tier rate limits, and the need for a custom domain + paid plan for dependable uptime.
