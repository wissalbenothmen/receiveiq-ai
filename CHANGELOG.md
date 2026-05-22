# Changelog

## [1.0.2] — 2026-05-21

### Added — Frontend visual upgrades ("AI everywhere")

- **AI Activity Feed** on the Dashboard — right-rail live stream of recent AI events (damage classifications, discrepancy flags, cold-chain excursions). Gradient header, animated live-pulse indicator, severity badges, sortable chronology. The flagship "wow" UI from the prior audit.
- **Damage Assessment history grid** — replaces the prior "No assessments yet" empty state with a 2-column grid of seeded GPT-4.1-mini assessments. Each card shows damage type, AI severity bar (red/amber/green), Accept/Reserve/Reject action pill, the full GPT reasoning paragraph, photo count, affected units, and a "Claim eligible" badge.
- **Cold Chain logger history grid** — 2-column grid of seeded logger sessions with Min / Max / MKT / Required temp band, color-coded left border by status (compliant / excursion / quarantined / released), inline excursion-detail callout with duration and over-threshold delta, dwell minutes.
- **Discrepancies confidence bar** — replaces the plain `xx%` text in the AI Confidence column with a colored progress bar (emerald ≥90%, indigo ≥75%, amber below). Visual encoding > numeric trust signal.
- **Discrepancies expanded view** screenshot now captured — shows AI Analysis + the existing Verbal Exception Transcript (Marcus Reyes inspector, diarized turns, entity badges for SKU/Quantity/Damage/Temperature, AI-Extracted Action Items, auto-drafted vendor dispute email).

### Added — Backend endpoints

- `GET /api/v1/damage` — list all DamageAssessment records for the current company (joined through Shipment), recent first, with `limit` query param. Used by the Damage history grid and the Dashboard AI Feed.
- `GET /api/v1/cold-chain` — list all ColdChainRecord records for the current company, recent first, with `limit` query param. Used by the Cold Chain logger grid and the Dashboard AI Feed.

### Fixed

- The two new endpoints had `created_at: Optional[str]` in their response models which failed Pydantic 2 validation against the ORM's `datetime` — corrected to `Optional[datetime]`.

### Changed — Screenshots & docs

- Re-shot all 12 screenshots against the new UI. Highlights:
  - `002-dashboard-overview.png` — KPIs + multi-color bar chart + **AI Activity Feed** with live pulse and live AI events.
  - `006-discrepancies-table.png` — confidence bars per row.
  - `007-discrepancies-expanded.png` (new) — verbal transcript with entity highlights and action items.
  - `008-damage-assessment.png` — 5 GPT-reasoned damage cards.
  - `011-cold-chain-monitoring.png` — 7 logger sessions including excursion + quarantine.
- Documentation refreshed (`README`, `ARCHITECTURE`) with the new endpoints, components, and screenshot list.

### Cleanup

- Deleted residual smoke-test rows from `vendors`, `shipments`, `shipment_receipts` so the demo deck contains only intentional seeded data.

## [1.0.1] — 2026-05-20

### Fixed

- **Backend — Purchase Orders router**: `GET /api/v1/purchase-orders/{po_id}/lines` returned 500 due to a `NameError: POLineItem is not defined`. Replaced with the correct `PurchaseOrderLine` import.
- **Backend — Receipts router**: `POST /api/v1/receipts/{receipt_id}/putaway` returned 500 due to a Pydantic response-model mismatch (`instructions: str | dict | None` while the service returns `list[dict]`). Type loosened to `list[dict] | dict | None`.
- **Demo environment — bcrypt compatibility**: pinned `bcrypt==4.2.1` in the active virtualenv (already in `requirements.txt`; the venv had drifted to `bcrypt 5.x`, breaking `passlib 1.7.4`).

### Added

- **`seed_all.py`** (project root) — single comprehensive bootstrap-and-seed script (3 users + 8 vendors + 9 POs + 22 receipts + 18 discrepancies + 5 GPT-reasoned damage assessments + 7 cold-chain records + 18 vendor compliance rows). Idempotent — wipes prior rows on every run.
- **`test_all_endpoints.py`** (project root) — hits every endpoint in `/openapi.json` with the manager JWT and prints a pass/fail table. Smoke-tests 50 routes in ~5 seconds.
- **`backend/.env`** + **`frontend/.env.local`** — local development environment files.
- **`004-receipts-expanded.png`** — new screenshot capturing the multimodal AI in one frame (BOL fields + Voice Transcript panel + Receiving Audit button + Inspection Brief PDF button).

### Changed

- **README.md / ARCHITECTURE.md / QUICKSTART.md / DEPLOYMENT.md** rewritten to match actual code: corrected wrong paths (`app/models.py` → `app/models/`, `src/lib/api.ts` → `src/api.ts`), added voice / Whisper / PDF features that were previously undocumented, removed false Docker claims, made the seed step real (the prior `QUICKSTART.md` step 6 was a literal `print("No standalone seed script…")`).
- **`project-audit/screenshots/`** — wiped 22 stale / duplicated screenshots from prior sessions and reshot 11 fresh frames against the newly seeded DB.

### Test Status

- 67/67 pytest unit tests passing
- 34/50 endpoints return 2xx via `test_all_endpoints.py`; remaining 16 are expected 422 validation failures for endpoints that require multipart bodies the smoke runner does not supply.

## [1.0.0] — 2025-05-17

### Added

- Initial release with full warehouse receiving workflow
- JWT authentication and role-based access (clerk / inspector / manager / procurement / controller / admin / director)
- AI-powered receiving pipeline: GPT-4.1-mini damage vision, Whisper voice inspection, Azure DI OCR
- Discrepancy engine (over-shipment / under-shipment / SKU substitution / GTIN / label / quantity)
- Cold chain monitoring (GDP, MKT, dwell, excursion)
- Vendor compliance rolling 90-day scorer (on-time / qty accuracy / label / damage)
- Putaway optimization with zone routing
- Cross-dock opportunity detection with dollar savings
- React SPA with responsive Tailwind design and React Query data layer
- Recharts-based KPI dashboard and analytics
- Demo seed data for evaluation

### Security

- bcrypt password hashing
- JWT HS256 with configurable expiry
- CORS allow-listed
- 7 security response headers
- slowapi rate limiting
- Pydantic-validated `SECRET_KEY` strength check at boot
