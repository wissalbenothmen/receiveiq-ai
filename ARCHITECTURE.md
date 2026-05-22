# Architecture — ReceiveIQ AI

## System Overview

ReceiveIQ AI is a multi-modal AI receiving platform: React SPA front-end → FastAPI REST back-end → async SQLAlchemy → SQLite (dev) / PostgreSQL (prod). AI capabilities are layered as services that call OpenAI GPT-4.1-mini (damage vision + discrepancy reasoning), DeepInfra Whisper Large v3 (voice receiving inspection), and Azure Document Intelligence (BOL / packing-list / SSCC OCR). Celery + Redis are scaffolded but not wired into the current release.

## Component Diagram

```
┌───────────────────────────────────────────┐
│   React SPA (Vite, port 5008)             │
│   • PrivateRoute → localStorage JWT       │
│   • React Query 60s refetch               │
│   • Vite dev proxy → /api → :8008         │
└──────────────────┬────────────────────────┘
                   │ REST (JSON, Bearer JWT)
                   ▼
┌───────────────────────────────────────────┐
│   FastAPI (Uvicorn, port 8008)            │
│   • CORS allow-list                       │
│   • 7 security headers via middleware     │
│   • slowapi rate limit (default 120/min)  │
│   • Request-ID + structured logging       │
│   • Global exception handler              │
└──────────────────┬────────────────────────┘
        ┌──────────┴────────────┬───────────────────┐
        ▼                       ▼                   ▼
┌──────────────────┐  ┌────────────────────┐  ┌────────────────┐
│  Routers (13)    │  │ Services           │  │  Auth          │
│  /auth /receipts │  │ damage_analyzer    │  │  JWT HS256     │
│  /shipments      │  │ discrepancy_engine │  │  bcrypt 4.2.1  │
│  /vendors        │  │ vendor_scorer      │  │  passlib       │
│  /purchase-orders│  │ putaway_service    │  └────────────────┘
│  /discrepancies  │  │ cold_chain_service │
│  /damage         │  │ ocr_service        │
│  /cold-chain     │  │ whisper_service    │
│  /documents      │  │ receiving_voice_   │
│  /analytics      │  │   analyzer         │
│  /putaway        │  │ receiving_brief_   │
│  /receiving      │  │   pdf_service      │
│  /_phase_bc      │  │ audit_log_service  │
│  (voice + PDF)   │  └────────────────────┘
└──────────────────┘
        │
        ▼
┌───────────────────────────────────────────┐
│ SQLAlchemy 2 async ORM                    │
│ Base.metadata.create_all → SQLite or PG   │
└──────────────────┬────────────────────────┘
                   │
        ┌──────────┴────────────┐
        ▼                       ▼
┌──────────────────┐  ┌────────────────────────┐
│ SQLite (dev)     │  │ External AI services   │
│ PostgreSQL (prod)│  │ • OpenAI GPT-4.1-mini  │
│                  │  │ • DeepInfra Whisper-v3 │
│                  │  │ • Azure DI OCR         │
└──────────────────┘  └────────────────────────┘
```

## Backend Modules

| Path | Purpose |
|------|---------|
| `app/main.py` | FastAPI app init, CORS, middleware, router registration |
| `app/config.py` | Pydantic Settings — validates `SECRET_KEY` strength at boot |
| `app/database.py` | Async engine + session + `Base` declarative |
| `app/auth.py` | JWT encode/decode + bcrypt + `get_current_user` dep |
| `app/models/` | SQLAlchemy ORM (one file per aggregate; 16 files) |
| `app/routers/auth.py` | `/auth/{register,login,me}` |
| `app/routers/shipments.py` | Inbound shipment tracking |
| `app/routers/receiving.py` | Receiving workflow lines & per-shipment summary |
| `app/routers/receipts.py` | Receipt CRUD + status + line items + PDF brief + voice audit |
| `app/routers/_phase_bc_endpoints.py` | Voice-inspection upload + Whisper transcribe + PDF brief (side-loaded onto receipts router) |
| `app/routers/damage.py` | GPT-4.1-mini damage photo classification (incl. `GET /damage` list for history grid + dashboard AI feed) |
| `app/routers/vendors.py` | Vendor list + scorecard + refresh-score |
| `app/routers/putaway.py` | Zone-aware putaway instructions |
| `app/routers/cold_chain.py` | Temperature logger ingest + MKT + excursion (incl. `GET /cold-chain` list of `ColdChainRecord` for history grid + dashboard AI feed) |
| `app/routers/documents.py` | Azure DI OCR pipeline + voice-transcribe |
| `app/routers/analytics.py` | Dashboard KPIs + throughput + legacy summary |
| `app/routers/discrepancies.py` | Detect + list + override + resolve |
| `app/routers/purchase_orders.py` | PO list + lines + creation |
| `app/services/*` | Domain logic (see component diagram) |

> Implementation note: 5 service files have legacy/duplicate variants (e.g. `damage_service.py` vs `damage_analyzer.py`). Consolidation tracked in the 2026-05-20 audit roadmap.

## Frontend Modules

| Path | Purpose |
|------|---------|
| `src/main.tsx` | React 18 entry, React Query client provider |
| `src/App.tsx` | `BrowserRouter` + `PrivateRoute` + 10 routes |
| `src/api.ts` | Axios instance, JWT injection, 401 auto-logout |
| `src/components/Layout.tsx` | Sidebar nav (Lucide icons) + Outlet |
| `src/components/Badge.tsx` | Status pill component |
| `src/pages/LoginPage.tsx` | Sign-in form + branded hero |
| `src/pages/DashboardPage.tsx` | 6 severity-coloured KPI cards + receipts-by-status chart + **AI Activity Feed** right-rail (live stream of damage classifications, discrepancy flags, cold-chain excursions) |
| `src/pages/ReceiptsPage.tsx` | Receipt table, expand row, Voice Audit, PDF Inspection Brief |
| `src/pages/PurchaseOrdersPage.tsx` | PO list with dock, value, status badges |
| `src/pages/DocumentsPage.tsx` | OCR upload + processing queue |
| `src/pages/DiscrepanciesPage.tsx` | Discrepancy table with AI-confidence **progress bars** + resolve/escalate + expanded row with AI analysis + Verbal Exception Transcript (diarized turns, entity badges, action items, auto-drafted vendor email) |
| `src/pages/DamagePage.tsx` | Drag-and-drop damage form + AI result panel + Scoring Guide + **history grid** (recent GPT-4.1-mini assessments with severity bars, action pills, reasoning text, claim-eligible badge) |
| `src/pages/ColdChainPage.tsx` | Temperature reading form + **logger history grid** (Min/Max/MKT/Required, color-coded by status, inline excursion details, dwell minutes) + 4 feature cards |
| `src/pages/VendorsPage.tsx` | Vendor table with 90-day rolling sub-scores + Refresh Score |
| `src/pages/AnalyticsPage.tsx` | Throughput chart with 7/30/90-day toggle + 6 SLA cards |

## Security

- JWT signed with `SECRET_KEY` (HS256); default expiry 120 minutes (dev) — production should use 30 min
- Bcrypt password hashing via passlib (bcrypt pinned at 4.2.1 to match passlib 1.7.4)
- CORS allow-list explicit (no `*`)
- slowapi rate limit applied app-wide (default 120/min in dev, 60/min recommended for prod)
- 7 security response headers: `X-Content-Type-Options`, `X-Frame-Options`, `X-XSS-Protection`, `Strict-Transport-Security`, `Referrer-Policy`, `Cache-Control`, `Permissions-Policy`
- `SECRET_KEY` validator rejects known weak defaults at app boot
- 401 → frontend axios interceptor clears token and redirects to `/login`

## Data Model (key aggregates)

```
Vendor ─┬──< PurchaseOrder ──< PurchaseOrderLine
        │
        └──< Shipment ──< ShipmentReceipt ──< ReceiptLineItem
                              │
                              ├──< Discrepancy
                              ├──< ColdChainRecord
                              ├──< ReceiptDocument (OCR)
                              └──< VoiceReceivingInspection
                              
Shipment ──< DamageAssessment

Vendor ──< VendorCompliance (rolling 90-day windows)
```

All IDs are UUIDs. Multi-tenancy is enforced at the application layer via a `company_id` column on user-facing aggregates; PostgreSQL Row-Level Security is recommended for v1.1.

## Known Architecture Debt (tracked for next sprint)

1. **Schema sources of truth diverge** — `migrations/V001__init_schema.sql` is PG-only; `init_db.py` runs `Base.metadata.create_all` on SQLite. Alembic is listed as a dependency but not yet configured. Single Alembic baseline planned.
2. **Booleans stored as `VARCHAR(5)`** (`"true"` / `"false"` strings) on ~11 columns. Migrate to native `BOOLEAN`.
3. **Duplicate service files** (`*_service.py` vs `*_engine.py`) — pick canonical, delete the other.
4. **`_phase_bc_endpoints.py` side-loaded** via import side-effects — refactor into a proper `voice_router`.
5. **JWT in localStorage** — move to HttpOnly cookies + CSRF for production.
6. **No foreign keys** in the legacy SQL migration — Alembic baseline should declare all referential integrity.
