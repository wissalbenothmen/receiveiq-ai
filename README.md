# ReceiveIQ AI

> Reads warehouse damage from inbound-receipt photos with GPT-4.1 VISION and decides REJECT / ACCEPT_WITH_RESERVE / ACCEPT per Incoterms in seconds — saving the receiving lead from re-photographing the same crate for the third time.

<p align="center">
  <img src="docs/screenshots/01_HERO_gpt4_vision_damage.png" alt="ReceiveIQ Damage Assessment showing five AI-graded damage types (Crush 72/100 REJECT, Moisture 34/100 ACCEPT_WITH_RESERVE, None 5/100 ACCEPT, Temperature 88/100 REJECT for pharma cold-chain, Contamination 58/100 ACCEPT_WITH_RESERVE) each with photo-count and verbatim AI reasoning citing Incoterms FOB and temp logger excursion." width="720">
</p>

---

## The problem

Warehouse receiving leads at 3PL operators inspect inbound pallets for damage, missing units, and cold-chain integrity. The state of the art today is a clipboard, a phone camera, and a vendor-portal escalation by email. Photos pile up; insurance claims sit; vendor liability under Incoterms FOB / CIF / DAP is debated weeks later. A cold-chain pharma reject is decided by whoever happens to look at the temp logger.

## What this does

ReceiveIQ ingests inbound receipt photos and processes them through GPT-4.1 VISION (the **only multimodal product in this portfolio**) to grade damage across five categories (Crush / Moisture / Temperature / Contamination / None). For each assessment, the model produces a severity score 0–100, names the recommended action (REJECT / ACCEPT_WITH_RESERVE / ACCEPT), and writes the reasoning citing the actual damage observed and the applicable Incoterms liability rule. A cold-chain temp-logger excursion triggers automatic pharma reject + insurance-claim drafting.

## Real-world scenario

> A receiving lead photographs an inbound pallet of pharma reagents that arrived from a contracted reefer. He uploads 12 photos + the temp-logger CSV. ReceiveIQ assesses: **Temperature severity 88/100 — REJECT — visible thaw marks on 2 cartons + temp logger shows 32-min excursion. Action: REJECT — product unsalvageable for pharma cold-chain. Insurance claim filed.** A separate crush pallet returns: **Crush severity 72/100 — REJECT — severe crush damage observed on 3 of 5 photos. Inner cartons compromised; visible product leakage on photo 2. Insurance claim eligible: vendor liable per Incoterms FOB.** The receiving lead processes the next truck while the carrier claim is already underway.

## Why it saves time

| Metric | Manual approach | ReceiveIQ | Improvement |
|---|---|---|---|
| Per-pallet assessment | ~10 min by hand + escalation email | **~10 s of AI scoring** | qualitative |
| Incoterms liability call | weeks of email | inline in the AI reasoning | qualitative |
| Cold-chain reject decision | who-saw-the-logger | automatic on excursion | systematic |

## Key features

- **GPT-4.1 VISION damage assessment** — the only multimodal product surface in this portfolio.
- **Five damage categories** — Crush / Moisture / Temperature / Contamination / None.
- **Severity score 0–100** with named action (REJECT / ACCEPT_WITH_RESERVE / ACCEPT).
- **Incoterms-aware reasoning** (FOB / CIF / DAP) in the assessment text.
- **Cold-chain excursion auto-reject** with insurance claim drafting.
- **Receipts list + discrepancies table** for the receiving lead.
- **Damage assessment archive** with photo-by-photo evidence.
- **Cold-chain monitoring tab** for reefer-bound shipments.
- **Vendor compliance** view with 90-day rolling scores.

## How it works

The non-obvious decision was to **make the AI reasoning the audit artifact**, not just the score. Each assessment retains the verbatim AI explanation citing observed damage on specific photos and the Incoterms liability rule. When the carrier disputes the reject weeks later, the receiving lead pulls up the assessment and reads the model's explanation back. The model becomes the witness, not the receiving lead's memory.

## Architecture

```mermaid
flowchart LR
    Photos[Inbound Receipt Photos] --> Vision[GPT-4.1 Mini Vision]
    TempCSV[Temp Logger CSV] --> ColdChain[Cold-Chain Excursion Detector]
    Vision --> Score[Severity Score 0-100]
    Vision --> Reason[AI Reasoning + Incoterms Citation]
    ColdChain --> Auto[Auto-Reject Branch]
    Score --> Action[Named Action]
    Reason --> Action
    Auto --> Action
    Action --> Brief[Receiving Brief + Insurance Claim]
```

## Screenshots

### GPT-4.1 VISION damage assessment

<img src="docs/screenshots/01_HERO_gpt4_vision_damage.png" alt="Five damage assessments with severity, action, and AI reasoning." width="720">

### Cold-chain monitoring

<img src="docs/screenshots/03_cold_chain_monitoring.png" alt="Cold-chain monitoring view with temp-logger excursions." width="640">

### Analytics + reporting

<img src="docs/screenshots/04_analytics_reporting.png" alt="Analytics view with damage-mix and vendor-compliance trend." width="640">

### Vendor compliance

<img src="docs/screenshots/05_vendor_compliance.png" alt="Vendor-compliance scorecard." width="640">

### Receipts list

<img src="docs/screenshots/08_receipts_list.png" alt="Receipts list across the dock door." width="640">

### Documents queue

<img src="docs/screenshots/09_documents_queue.png" alt="Documents queue for BOL / packing-list OCR." width="640">

### Purchase orders

<img src="docs/screenshots/10_purchase_orders.png" alt="Purchase orders linked to inbound receipts." width="640">

### Discrepancies

<img src="docs/screenshots/02_discrepancies.png" alt="Discrepancies table comparing PO vs received quantity." width="640">

## Stack

- **Backend:** `fastapi`, `sqlalchemy` + PostgreSQL, `openai` SDK (GPT-4.1 mini Vision for damage assessment), `azure-ai-documentintelligence` (BOL / packing-list OCR), `reportlab` (receiving brief PDF).
- **Frontend:** `react` + `vite` + `react-router-dom`, `@tanstack/react-query`, drag-and-drop photo uploads.
- **Infra:** Docker Compose (api, worker, postgres, redis, frontend).

## Quick start

```bash
git clone https://github.com/wissalbenothmen/receiveiq-ai.git
cd receiveiq-ai
cp .env.example .env   # OPENAI_API_KEY, AZURE_DI_*, JWT_SECRET
docker compose up -d
# API: http://localhost:8008/docs — UI: http://localhost:5008
```

## Limitations

- **GPT-4.1 mini Vision quota required.** OpenAI vision calls cost per image; the cost is bounded by photo count per pallet but not free.
- **Incoterms 2020 only.** Older Incoterms revisions (2010) are not coded in the rule set.
- **English assessments only.** Multilingual carriers receive an English brief.
- **No WMS bidirectional integration yet.** Receipts post into ReceiveIQ directly; sync with major WMS systems (Manhattan, SAP EWM) is roadmap.

## Roadmap

- [ ] Bidirectional WMS integration (Manhattan, SAP EWM, Blue Yonder).
- [ ] Multilingual carrier briefs.
- [ ] Local on-device vision option for cost-sensitive deployments.
- [ ] Pallet-level photo timeline (before / during / after).
- [x] GPT-4.1 Vision damage assessment.
- [x] Incoterms-aware reasoning.
- [x] Cold-chain auto-reject.

## What I learned

- **Multimodal AI changes the audit story** — the model becomes the witness; the receiving lead becomes the operator.
- **Incoterms citation in the reasoning** is what gets the vendor to accept the liability quickly.

## License

Released under the [MIT License](LICENSE).

## Acknowledgements

Built with [FastAPI](https://fastapi.tiangolo.com/), [SQLAlchemy](https://www.sqlalchemy.org/), [React](https://react.dev/), [OpenAI Vision](https://platform.openai.com/docs/guides/vision), [Azure Document Intelligence](https://learn.microsoft.com/en-us/azure/ai-services/document-intelligence/), and [ReportLab](https://www.reportlab.com/).
