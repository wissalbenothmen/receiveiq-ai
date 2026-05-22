# Quick Start Guide — ReceiveIQ AI

Get from a fresh clone to a fully populated AI demo in under 10 minutes.

## Prerequisites

- Python 3.11+ (`python --version`)
- Node.js 18+ (`node --version`)
- Git

## Steps

### 1. Clone

```bash
git clone <repo-url>
cd project_08_receiveiq_ai
```

### 2. Backend virtualenv + dependencies

```bash
cd backend
python -m venv .venv
.venv\Scripts\activate         # Windows
# source .venv/bin/activate    # macOS/Linux
pip install -r requirements.txt
```

### 3. Configure environment

```bash
cp .env.example .env
```

Open `backend/.env` and set:
- `SECRET_KEY` — at least 32 chars (`python -c "import secrets; print(secrets.token_hex(32))"`)
- `DATABASE_URL` — leave as `sqlite+aiosqlite:///./receiveiq_audit.db` for dev
- Optional: `OPENAI_API_KEY` (for live damage vision), `AZURE_DI_ENDPOINT`/`KEY` (for live OCR), `DEEPINFRA_API_KEY` (for live Whisper). Set `MOCK_WHISPER=true` to use stub transcripts.

### 4. Seed the database

From the **project root** (one directory up from `backend/`):

```bash
cd ..
python seed_all.py
```

This idempotently creates:
- 3 users (admin, manager, inspector)
- 3 docks, 8 vendors, 9 purchase orders + 21 line items
- 12 shipments, 22 receipts with full BOL data
- 18 discrepancies (all severities and statuses with AI confidence scores)
- 5 damage assessments with rich GPT-4.1-mini reasoning text
- 7 cold-chain records (compliant + excursion + quarantined)
- 18 vendor compliance rolling scores

### 5. Copy DB to backend working directory

Uvicorn defaults to `backend/` as its working directory, so the DB must be reachable from there:

```bash
cp receiveiq_audit.db backend/receiveiq_audit.db   # Linux/macOS
copy receiveiq_audit.db backend\receiveiq_audit.db # Windows
```

(Alternative: set `DATABASE_URL` in `backend/.env` to an absolute path.)

### 6. Start the backend

```bash
cd backend
uvicorn app.main:app --reload --port 8008
```

- Swagger UI: http://localhost:8008/api/docs
- ReDoc: http://localhost:8008/api/redoc
- Health: http://localhost:8008/health

### 7. Frontend dependencies + start

In a new terminal:

```bash
cd frontend
npm install
cp .env.example .env.local
npm run dev
```

App: http://localhost:5008 (Vite proxies `/api/*` to port 8008).

### 8. Login

| Role | Email | Password |
|------|-------|----------|
| Admin | admin@receiveiq.test | Admin123! |
| Manager | manager@receiveiq.demo | Manager123! |
| Inspector | analyst@receiveiq.test | SecurePass123! |

### 9. Smoke-test every endpoint (optional but recommended)

```bash
python test_all_endpoints.py
```

Logs in as the manager, hits every route in `/openapi.json`, prints a pass/fail table.

## Common Issues

- **`SECRET_KEY` rejected** — must be ≥ 32 chars and not match known weak defaults (`change-me-in-production`, `secret`, etc).
- **`no such table: users`** — the backend was started before the DB was seeded, or the DB is in a different folder than the uvicorn working directory. Re-run `seed_all.py` and copy the DB into `backend/`.
- **bcrypt `__about__` error** — bcrypt 5.x is incompatible with passlib 1.7.4. The `requirements.txt` pins `bcrypt==4.2.1`. If you upgraded by accident, re-install with `pip install "bcrypt==4.2.1"`.
- **CORS errors** — verify `ALLOWED_ORIGINS` in `backend/.env` includes your frontend origin.
- **Port already in use** — change with `uvicorn ... --port 8009` (then update `frontend/vite.config.ts` proxy target).
