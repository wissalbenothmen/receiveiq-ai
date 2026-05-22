# Deployment Guide — ReceiveIQ AI

## Current State

ReceiveIQ AI is dev-ready (SQLite + Vite dev server). Production deployment artifacts are **partial** as of 2026-05-20:

| Artifact | Status |
|----------|--------|
| `backend/Dockerfile` | NOT YET PRESENT — add in next sprint |
| `frontend/Dockerfile` | NOT YET PRESENT |
| `docker-compose.yml` | NOT YET PRESENT |
| `.github/workflows/ci.yml` | NOT YET PRESENT |
| PostgreSQL migration | Legacy SQL only (`backend/migrations/V001__init_schema.sql`) — Alembic adoption planned |
| Production secrets management | Manual — `.env` file only |

The instructions below describe both **manual deployment (works today)** and the planned **Docker Compose path**.

## Option 1 — Manual deployment (works today)

### Backend

```bash
cd backend
python -m venv .venv
.venv/bin/activate
pip install -r requirements.txt

# Required env vars
export SECRET_KEY="$(python -c 'import secrets; print(secrets.token_hex(32))')"
export DATABASE_URL="postgresql+asyncpg://user:pwd@host:5432/receiveiq"
export ALLOWED_ORIGINS='["https://app.yourdomain.com"]'
export RATE_LIMIT_PER_MINUTE=60
export ACCESS_TOKEN_EXPIRE_MINUTES=30
export OPENAI_API_KEY="sk-..."
export AZURE_DI_ENDPOINT="https://..."
export AZURE_DI_KEY="..."

# Initialize the schema once (creates tables from ORM models)
python init_db.py

# Optional — seed demo data (NOT for prod tenants)
# python ../seed_all.py

# Production server
gunicorn app.main:app \
    --workers 4 \
    --worker-class uvicorn.workers.UvicornWorker \
    --bind 0.0.0.0:8008 \
    --access-logfile - \
    --error-logfile -
```

Run behind Nginx/Caddy as a TLS terminator. Sample Nginx upstream:

```nginx
location /api/ {
    proxy_pass http://127.0.0.1:8008;
    proxy_set_header X-Real-IP $remote_addr;
    proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    proxy_set_header X-Forwarded-Proto $scheme;
    proxy_set_header X-Request-ID $request_id;
}
```

### Frontend

```bash
cd frontend
npm install
echo "VITE_API_URL=https://api.yourdomain.com" > .env.production.local
npm run build       # outputs to ./dist
# Serve dist/ with nginx or any static host (Cloudflare Pages, S3+CloudFront, Caddy)
```

## Option 2 — Docker Compose (PLANNED — not yet shipped)

When the next sprint lands the Docker artifacts, you'll be able to:

```bash
cp backend/.env.example backend/.env
# edit backend/.env

docker compose up --build -d
docker compose exec backend python init_db.py
docker compose exec backend python /app/seed_all.py    # optional demo data
```

Expected services:

| Service | Image | Port |
|---------|-------|------|
| `backend` | `python:3.11-slim` + `requirements.txt` | 8008 |
| `frontend` | `node:20-alpine` build → `nginx:alpine` | 80 |
| `postgres` | `postgres:16-alpine` | 5432 (internal) |
| `redis` | `redis:7-alpine` (for Celery workers when wired) | 6379 (internal) |

## Environment Variables

| Variable | Required | Default | Description |
|----------|----------|---------|-------------|
| `SECRET_KEY` | Yes | — | JWT signing secret, ≥ 32 chars |
| `DATABASE_URL` | Yes | sqlite local | SQLAlchemy async URL (`postgresql+asyncpg://...` in prod) |
| `ALLOWED_ORIGINS` | Yes | localhost dev | JSON array of CORS origins |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | No | 30 | JWT expiry in minutes |
| `RATE_LIMIT_PER_MINUTE` | No | 60 | slowapi global limit |
| `OPENAI_API_KEY` | No | empty | Required for live damage vision; empty falls back to mock |
| `OPENAI_MODEL` | No | gpt-4.1-mini-2025-04-14 | Vision model id |
| `DEEPINFRA_API_KEY` | No | empty | Required for live Whisper transcription |
| `WHISPER_MODEL` | No | openai/whisper-large-v3 | DeepInfra model id |
| `MOCK_WHISPER` | No | false | Set `true` to return stub transcripts (dev) |
| `AZURE_DI_ENDPOINT` | No | empty | Document Intelligence resource endpoint |
| `AZURE_DI_KEY` | No | empty | Document Intelligence key |
| `AZURE_STORAGE_CONNECTION_STRING` | No | empty | For document blob storage |
| `AZURE_STORAGE_CONTAINER` | No | receiving-docs | Blob container name |
| `REDIS_URL` | No | redis://localhost:6379/0 | Celery broker (currently scaffolded, not wired) |

## Production Checklist

- [ ] Strong unique `SECRET_KEY` (rotated from any committed default)
- [ ] All three demo passwords (`Admin123!`, `Manager123!`, `SecurePass123!`) changed before any external user accesses the system
- [ ] `ALLOWED_ORIGINS` restricted to your production domain(s) — no wildcards
- [ ] HTTPS enforced via reverse proxy; `Strict-Transport-Security` already emitted by the FastAPI middleware
- [ ] `DATABASE_URL` points to a managed PostgreSQL (RDS / Cloud SQL / Supabase)
- [ ] Backups configured (daily snapshot + PITR for at least 7 days)
- [ ] `ACCESS_TOKEN_EXPIRE_MINUTES` tightened to 30 (or shorter)
- [ ] `RATE_LIMIT_PER_MINUTE` set to 60 (or tighter on auth/AI routes)
- [ ] Application logs shipped to a centralized sink (CloudWatch / Loki / Datadog)
- [ ] Sentry (or equivalent) wired for unhandled exceptions
- [ ] Per-tenant OpenAI usage budget enforced (the current code lacks a circuit breaker)

## Future Work

- Add the missing Dockerfiles, docker-compose.yml, and GitHub Actions CI
- Adopt Alembic and replace `init_db.py` + the legacy SQL migration
- Migrate the 11 string-typed booleans (`VARCHAR(5)` `"true"/"false"`) to native `BOOLEAN`
- Move JWT from localStorage to HttpOnly cookies (+ CSRF)
- Consolidate the 5 duplicate `*_service.py` / `*_engine.py` file pairs in `backend/app/services/`
