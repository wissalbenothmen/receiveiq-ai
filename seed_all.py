"""
ReceiveIQ AI — Single comprehensive seeder.

Creates tables from current ORM models, then seeds:
  - 2 users (admin + manager)
  - 3 docks
  - 8 vendors (varied compliance profiles)
  - 12 shipments
  - 22 shipment_receipts with full BOL data
  - 9 purchase orders + 26 PO lines
  - 18 discrepancies (critical / major / minor, mixed statuses, with AI confidence)
  - 7 cold chain records (compliant / excursion / quarantined)
  - 5 damage assessments with rich GPT-4.1 reasoning text (REJECT / RESERVE / ACCEPT)
  - 24 vendor_compliance rolling scores

Idempotent: deletes existing rows first so re-runs always produce a clean demo.

Run from project root:  python seed_all.py
"""
from __future__ import annotations
import asyncio, os, sys, uuid, random
from datetime import datetime, timezone, timedelta, date

os.environ.setdefault("SECRET_KEY", "receiveiq-local-dev-secret-32chars-min-please-rotate")
os.environ.setdefault("DATABASE_URL", "sqlite+aiosqlite:///./receiveiq_audit.db")

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "backend"))

from sqlalchemy import select, delete
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession
from sqlalchemy.orm import sessionmaker

from app.database import Base
import app.models  # noqa
from app.auth import hash_password
from app.models.user import User, UserRole
from app.models.dock import Dock
from app.models.vendor import Vendor
from app.models.shipment import Shipment, ShipmentStatus
from app.models.shipment_receipt import ShipmentReceipt, ReceiptStatus
from app.models.purchase_order import PurchaseOrder, POStatus
from app.models.purchase_order_line import PurchaseOrderLine
from app.models.discrepancy import (
    Discrepancy, DiscrepancyType, DiscrepancySeverity, DiscrepancyStatus,
)
from app.models.cold_chain import ColdChainRecord, ColdChainStatus
from app.models.damage_assessment import DamageAssessment, DamageType, DamageAction
from app.models.vendor_compliance import VendorCompliance

DATABASE_URL = os.environ["DATABASE_URL"]
engine = create_async_engine(DATABASE_URL, echo=False)
Session = sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)

NOW = datetime.now(timezone.utc)
COMPANY_ID = uuid.UUID("11111111-1111-1111-1111-111111111111")
WAREHOUSE_ID = uuid.UUID("22222222-2222-2222-2222-222222222222")
random.seed(7)


def days_ago(n: int, hour: int = 9, minute: int = 0) -> datetime:
    return (NOW - timedelta(days=n)).replace(hour=hour, minute=minute, second=0, microsecond=0)


async def wipe_all(db):
    # delete dependents first
    for model in [
        Discrepancy, ColdChainRecord, DamageAssessment, VendorCompliance,
        ShipmentReceipt, PurchaseOrderLine, PurchaseOrder,
        Shipment, Vendor, Dock, User,
    ]:
        await db.execute(delete(model))
    await db.commit()


async def main() -> None:
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    async with Session() as db:
        await wipe_all(db)

        # ── Users ─────────────────────────────────────────────────────────────
        admin = User(
            email="admin@receiveiq.test",
            hashed_password=hash_password("Admin123!"),
            full_name="Olivia Admin",
            role=UserRole.ADMIN,
            company_id=COMPANY_ID,
            is_active="true",
        )
        manager = User(
            email="manager@receiveiq.demo",
            hashed_password=hash_password("Manager123!"),
            full_name="Marcus Manager",
            role=UserRole.MANAGER,
            company_id=COMPANY_ID,
            is_active="true",
        )
        analyst = User(
            email="analyst@receiveiq.test",
            hashed_password=hash_password("SecurePass123!"),
            full_name="Aiko Analyst",
            role=UserRole.INSPECTOR,
            company_id=COMPANY_ID,
            is_active="true",
        )
        db.add_all([admin, manager, analyst])
        await db.flush()

        # ── Docks ─────────────────────────────────────────────────────────────
        dock_a = Dock(
            warehouse_id=WAREHOUSE_ID, dock_number="A-01",
            dock_name="Ambient Receiving A", is_active="true",
            temp_sensor_id="TEMP-A01",
        )
        dock_b = Dock(
            warehouse_id=WAREHOUSE_ID, dock_number="B-02",
            dock_name="Refrigerated B", is_active="true",
            temp_sensor_id="TEMP-B02",
        )
        dock_c = Dock(
            warehouse_id=WAREHOUSE_ID, dock_number="C-03",
            dock_name="Frozen C", is_active="true",
            temp_sensor_id="TEMP-C03",
        )
        db.add_all([dock_a, dock_b, dock_c])
        await db.flush()

        # ── Vendors ───────────────────────────────────────────────────────────
        vendor_specs = [
            ("VND-001", "FreshFarms Ltd",          "ops@freshfarms.co",   92.1, "A", 70.0),
            ("VND-002", "ColdLink Logistics",      "ops@coldlink.co",     98.3, "A", 70.0),
            ("VND-003", "PharmaSupply Co",         "qa@pharmasupply.co",  78.5, "B", 70.0),
            ("VND-004", "BuildRight Supply",       "orders@buildright.io", 84.6, "B", 70.0),
            ("VND-005", "TechParts Direct",        "ap@techparts.io",     90.2, "A", 70.0),
            ("VND-006", "NorthStar Electronics",   "sales@northstar.io",  88.7, "B", 70.0),
            ("VND-007", "Apparel Imports LLC",     "ops@apparelimports.com", 73.9, "C", 70.0),
            ("VND-008", "Beverage Supply Co",      "logistics@bevsupply.com", 95.4, "A", 70.0),
        ]
        vendors: list[Vendor] = []
        for code, name, email, score, tier, alert in vendor_specs:
            v = Vendor(
                vendor_code=code, name=name, contact_email=email,
                compliance_score=score, compliance_tier=tier,
                alert_threshold=alert, is_active="true",
            )
            db.add(v); vendors.append(v)
        await db.flush()

        freshfarms, coldlink, pharma, buildright, techparts, northstar, apparel, beverage = vendors

        # ── Purchase Orders + Lines ───────────────────────────────────────────
        po_specs = [
            ("PO-2026-001", freshfarms,  POStatus.RECEIVED,           days_ago(58).date(), "A-01",  18450.00, "Strawberries + lettuce mix"),
            ("PO-2026-002", coldlink,    POStatus.RECEIVED,           days_ago(45).date(), "B-02",  62300.00, "Pharma cold-chain Q1"),
            ("PO-2026-003", pharma,      POStatus.PARTIALLY_RECEIVED, days_ago(12).date(), "B-02",  41200.00, "Vaccines + diagnostics"),
            ("PO-2026-004", buildright,  POStatus.RECEIVED,           days_ago(31).date(), "A-01",   9870.00, "Power tools restock"),
            ("PO-2026-005", techparts,   POStatus.PARTIALLY_RECEIVED, days_ago( 9).date(), "A-01",  27640.00, "Industrial sensors"),
            ("PO-2026-006", northstar,   POStatus.OPEN,               days_ago(-3).date(), "A-01",  15200.00, "Laptops + monitors"),
            ("PO-2026-007", apparel,     POStatus.RECEIVED,           days_ago(22).date(), "A-01",   8400.00, "Spring jackets"),
            ("PO-2026-008", beverage,    POStatus.RECEIVED,           days_ago(15).date(), "B-02",  11250.00, "Sparkling water cases"),
            ("PO-2026-009", freshfarms,  POStatus.OPEN,               days_ago(-5).date(), "A-01",  20100.00, "Organic produce wk23"),
        ]
        pos: list[PurchaseOrder] = []
        for num, vendor, status, eta, dock, value, notes in po_specs:
            p = PurchaseOrder(
                po_number=num, vendor_id=vendor.id, company_id=COMPANY_ID,
                status=status, expected_delivery_date=eta,
                ship_to_dock=dock, total_value_usd=value, notes=notes,
            )
            db.add(p); pos.append(p)
        await db.flush()

        po_line_specs = [
            (pos[0], 1, "PROD-STRAW-12OZ",   "00012345600015", "Organic strawberries 12oz clamshell", 200, 200, 4.85, "A12-FRZ"),
            (pos[0], 2, "PROD-LETT-CASE",    "00012345600022", "Romaine lettuce case (12 heads)",      80,  80,  18.40, "A12-CHL"),
            (pos[1], 1, "PHARMA-INSL-100U",  "00098765400015", "Insulin glargine 100U/mL — 10 vials",  150, 150, 220.00, "B05-CHL"),
            (pos[1], 2, "PHARMA-VAC-COVD",   "00098765400022", "COVID-19 booster vials (10-pack)",     120, 120, 145.00, "B05-FRZ"),
            (pos[2], 1, "PHARMA-MABS-OX",    "00098765400039", "Monoclonal antibodies 50mL",            60,  44,  410.00, "B05-CHL"),
            (pos[2], 2, "PHARMA-DIAG-RAPID", "00098765400046", "Rapid diagnostic test kits (50/pack)", 200, 130,  62.50, "B05-AMB"),
            (pos[3], 1, "TOOL-DRILL-18V",    "00045678900015", "Cordless drill 18V w/ battery",         40,  40, 89.00,  "A07-AMB"),
            (pos[3], 2, "TOOL-SAW-CIRC",     "00045678900022", "Circular saw 7-1/4''",                  20,  20, 134.00, "A07-AMB"),
            (pos[3], 3, "TOOL-BLADE-7CT",    "00045678900039", "Saw blade 7-pack",                     150, 150, 18.50,  "A07-AMB"),
            (pos[4], 1, "SENS-TEMP-RTD",     "00056789000015", "PT100 RTD temperature sensor",         100,  72, 48.00,  "A08-AMB"),
            (pos[4], 2, "SENS-PRESS-MEM",    "00056789000022", "MEMS pressure sensor",                 200, 140, 22.00,  "A08-AMB"),
            (pos[4], 3, "SENS-VIB-PIEZO",    "00056789000039", "Piezo vibration sensor",               150, 120, 31.00,  "A08-AMB"),
            (pos[5], 1, "LAPTOP-15-i7-1TB",  "00067890100015", "Laptop 15.6'' i7 16GB 1TB SSD",         25,   0, 1190.00, "A06-AMB"),
            (pos[5], 2, "MON-27-IPS",        "00067890100022", "Monitor 27'' IPS 4K",                   30,   0, 410.00,  "A06-AMB"),
            (pos[6], 1, "APP-JKT-MED",       "00078901200015", "Spring jacket medium (assorted)",      120, 120, 32.00,  "A09-AMB"),
            (pos[6], 2, "APP-JKT-LRG",       "00078901200022", "Spring jacket large (assorted)",        80,  80, 32.00,  "A09-AMB"),
            (pos[6], 3, "APP-TAG-RFID",      "00078901200039", "RFID hangtag (1000-pack)",              10,  10, 65.00,  "A09-AMB"),
            (pos[7], 1, "BEV-SPARK-12X",     "00089012300015", "Sparkling water 12x500mL",             300, 300, 8.20,  "B11-AMB"),
            (pos[7], 2, "BEV-FLAV-LIME",     "00089012300022", "Sparkling lime 12x500mL",              200, 200, 8.40,  "B11-AMB"),
            (pos[8], 1, "PROD-ORG-MIX",      "00012345600039", "Organic veg mixed crate",              150,   0, 35.00,  "A12-AMB"),
            (pos[8], 2, "PROD-BERRY-MIX",    "00012345600046", "Organic berries mixed",                100,   0, 22.50,  "A12-CHL"),
        ]
        for po, line_no, sku, gtin, desc, ord_qty, rec_qty, unit_cost, zone in po_line_specs:
            db.add(PurchaseOrderLine(
                po_id=po.id, line_number=line_no, sku=sku, gtin=gtin,
                description=desc, ordered_qty=ord_qty, received_qty=rec_qty,
                uom="EA", unit_cost=unit_cost, storage_zone=zone,
                is_cold_chain=("true" if zone.endswith("CHL") or zone.endswith("FRZ") else "false"),
                temp_min_c=(2.0 if zone.endswith("CHL") else (-25.0 if zone.endswith("FRZ") else None)),
                temp_max_c=(8.0 if zone.endswith("CHL") else (-15.0 if zone.endswith("FRZ") else None)),
            ))
        await db.flush()

        # ── Shipments ─────────────────────────────────────────────────────────
        ship_specs = [
            ("SHP-2026-001", freshfarms, dock_a, ShipmentStatus.COMPLETED,    -58, "FedEx Freight",     "BOL-FX-998801"),
            ("SHP-2026-002", coldlink,   dock_b, ShipmentStatus.COMPLETED,    -45, "XPO Logistics",     "BOL-XPO-450012"),
            ("SHP-2026-003", pharma,     dock_b, ShipmentStatus.DISCREPANCY,  -12, "C.H. Robinson",     "BOL-CHR-771203"),
            ("SHP-2026-004", buildright, dock_a, ShipmentStatus.COMPLETED,    -31, "Schneider",         "BOL-SCH-552204"),
            ("SHP-2026-005", techparts,  dock_a, ShipmentStatus.IN_PROGRESS,  -9,  "Estes Express",     "BOL-EST-440117"),
            ("SHP-2026-006", northstar,  dock_a, ShipmentStatus.SCHEDULED,    -3,  "Old Dominion",      "BOL-OD-330988"),
            ("SHP-2026-007", apparel,    dock_a, ShipmentStatus.COMPLETED,    -22, "ABF Freight",       "BOL-ABF-220334"),
            ("SHP-2026-008", beverage,   dock_b, ShipmentStatus.COMPLETED,    -15, "Saia Inc",          "BOL-SAIA-110556"),
            ("SHP-2026-009", freshfarms, dock_a, ShipmentStatus.SCHEDULED,    -5,  "USF Holland",       "BOL-USF-998211"),
            ("SHP-2026-010", coldlink,   dock_c, ShipmentStatus.QUARANTINE,   -7,  "Reefer Express",    "BOL-RFR-441222"),
            ("SHP-2026-011", pharma,     dock_b, ShipmentStatus.COMPLETED,    -28, "Yellow Freight",    "BOL-YEL-887723"),
            ("SHP-2026-012", techparts,  dock_a, ShipmentStatus.COMPLETED,    -41, "FedEx Freight",     "BOL-FX-998910"),
        ]
        ships: list[Shipment] = []
        for num, vendor, dock, status, day_off, carrier, bol in ship_specs:
            s = Shipment(
                shipment_number=num, dock_id=dock.id, vendor_id=vendor.id,
                company_id=COMPANY_ID, created_by=manager.id, status=status,
                carrier_name=carrier, bol_number=bol,
                pro_number=f"PRO-{random.randint(10000,99999)}",
                trailer_number=f"TR-{random.randint(1000,9999)}",
                seal_number=f"SL-{random.randint(100000,999999)}",
                scheduled_at=days_ago(-day_off, 8, 30),
                arrived_at=days_ago(-day_off, 9, 15)  if status != ShipmentStatus.SCHEDULED else None,
                unloaded_at=days_ago(-day_off, 11, 0) if status in (ShipmentStatus.COMPLETED, ShipmentStatus.DISCREPANCY, ShipmentStatus.QUARANTINE) else None,
                putaway_completed_at=days_ago(-day_off, 12, 45) if status == ShipmentStatus.COMPLETED else None,
                total_po_lines=random.randint(2, 5), lines_verified=random.randint(2, 5),
                discrepancy_count=(2 if status == ShipmentStatus.DISCREPANCY else 0),
                damage_score=(random.uniform(0.0, 25.0) if status == ShipmentStatus.COMPLETED else None),
                overall_result=("clean" if status == ShipmentStatus.COMPLETED else None),
                wms_synced=("true" if status == ShipmentStatus.COMPLETED else "false"),
                notes=None,
            )
            db.add(s); ships.append(s)
        await db.flush()

        # ── Receipts ──────────────────────────────────────────────────────────
        receipt_specs = [
            # (po_index, vendor, dock_str, status, day_off, carrier, weight, pieces, cross_dock_savings, wms_status, shipper, consignee, pro)
            (0, freshfarms,  "A-01", ReceiptStatus.PUTAWAY_COMPLETE,   -58, "FedEx Freight",  520.5, 280,  890.00, "synced",  "FreshFarms Ltd",     "ReceiveIQ DC", "PRO-44552"),
            (1, coldlink,    "B-02", ReceiptStatus.PUTAWAY_COMPLETE,   -45, "XPO Logistics",  1240.0, 270,  None,    "synced",  "ColdLink Logistics", "ReceiveIQ DC", "PRO-91102"),
            (2, pharma,      "B-02", ReceiptStatus.DISCREPANCY_FLAGGED,-12, "C.H. Robinson",   620.0, 174, None,    "pending", "PharmaSupply Co",    "ReceiveIQ DC", "PRO-77032"),
            (2, pharma,      "B-02", ReceiptStatus.DISCREPANCY_FLAGGED,-11, "C.H. Robinson",   420.0, 130, None,    "pending", "PharmaSupply Co",    "ReceiveIQ DC", "PRO-77041"),
            (3, buildright,  "A-01", ReceiptStatus.PUTAWAY_COMPLETE,   -31, "Schneider",       890.0, 210, None,    "synced",  "BuildRight Supply",  "ReceiveIQ DC", "PRO-22118"),
            (4, techparts,   "A-01", ReceiptStatus.ACCEPTED,           -9,  "Estes Express",   280.0, 92,  2040.00, "synced",  "TechParts Direct",   "ReceiveIQ DC", "PRO-33119"),
            (4, techparts,   "A-01", ReceiptStatus.VERIFICATION_PENDING,-8, "Estes Express",   180.0, 60,  None,    None,      "TechParts Direct",   "ReceiveIQ DC", "PRO-33120"),
            (4, techparts,   "A-01", ReceiptStatus.PROCESSING,         -7,  "Estes Express",   140.0, 48,  None,    None,      "TechParts Direct",   "ReceiveIQ DC", "PRO-33121"),
            (6, apparel,     "A-01", ReceiptStatus.PUTAWAY_COMPLETE,   -22, "ABF Freight",     310.0, 210, 412.00,  "synced",  "Apparel Imports",    "ReceiveIQ DC", "PRO-55014"),
            (7, beverage,    "B-02", ReceiptStatus.PUTAWAY_COMPLETE,   -15, "Saia Inc",        680.0, 500, 1240.00, "synced",  "Beverage Supply Co", "ReceiveIQ DC", "PRO-66023"),
            (1, coldlink,    "B-02", ReceiptStatus.ACCEPTED_WITH_RESERVE,-7,"Reefer Express",  920.0, 220, None,    "synced",  "ColdLink Logistics", "ReceiveIQ DC", "PRO-88012"),
            (2, pharma,      "B-02", ReceiptStatus.PUTAWAY_COMPLETE,   -28, "Yellow Freight",  410.0, 100, None,    "synced",  "PharmaSupply Co",    "ReceiveIQ DC", "PRO-77042"),
            (4, techparts,   "A-01", ReceiptStatus.PUTAWAY_COMPLETE,   -41, "FedEx Freight",   520.0, 180, 615.00,  "synced",  "TechParts Direct",   "ReceiveIQ DC", "PRO-33001"),
            (0, freshfarms,  "A-01", ReceiptStatus.PUTAWAY_COMPLETE,   -52, "FedEx Freight",   470.0, 240, 380.00,  "synced",  "FreshFarms Ltd",     "ReceiveIQ DC", "PRO-44560"),
            (0, freshfarms,  "A-01", ReceiptStatus.PUTAWAY_COMPLETE,   -36, "USF Holland",     510.0, 270, None,    "synced",  "FreshFarms Ltd",     "ReceiveIQ DC", "PRO-44571"),
            (1, coldlink,    "B-02", ReceiptStatus.PUTAWAY_COMPLETE,   -20, "XPO Logistics",   1180.0, 260, 1820.00,"synced",  "ColdLink Logistics", "ReceiveIQ DC", "PRO-91140"),
            (3, buildright,  "A-01", ReceiptStatus.ACCEPTED,           -3,  "Schneider",       650.0, 145, None,    "synced",  "BuildRight Supply",  "ReceiveIQ DC", "PRO-22130"),
            (6, apparel,     "A-01", ReceiptStatus.PUTAWAY_COMPLETE,   -17, "ABF Freight",     270.0, 180, None,    "synced",  "Apparel Imports",    "ReceiveIQ DC", "PRO-55021"),
            (7, beverage,    "B-02", ReceiptStatus.PUTAWAY_COMPLETE,   -10, "Saia Inc",        720.0, 540, None,    "synced",  "Beverage Supply Co", "ReceiveIQ DC", "PRO-66031"),
            (8, freshfarms,  "A-01", ReceiptStatus.PENDING,            -1,  "USF Holland",     None,  None, None,    None,      "FreshFarms Ltd",     "ReceiveIQ DC", "PRO-44590"),
            (5, northstar,   "A-01", ReceiptStatus.PENDING,            -2,  "Old Dominion",    None,  None, None,    None,      "NorthStar Electronics","ReceiveIQ DC", "PRO-33390"),
            (4, techparts,   "A-01", ReceiptStatus.PROCESSING,         -1,  "Estes Express",   200.0, 70,  None,    None,      "TechParts Direct",   "ReceiveIQ DC", "PRO-33122"),
        ]
        receipts: list[ShipmentReceipt] = []
        for idx, (po_idx, vendor, dock_str, status, day_off, carrier, weight, pieces, savings, wms_status, shipper, consignee, pro) in enumerate(receipt_specs):
            r = ShipmentReceipt(
                company_id=COMPANY_ID,
                receipt_number=f"RCV-{NOW.strftime('%y%m')}-{idx+1:04d}",
                po_id=pos[po_idx].id, vendor_id=vendor.id, dock_id=dock_str,
                status=status, created_by=manager.id,
                bol_shipper=shipper, bol_consignee=consignee,
                bol_pro_number=pro, bol_carrier=carrier,
                bol_total_weight_kg=weight, bol_piece_count=pieces,
                ocr_completed_at=days_ago(-day_off, 9, 30) if status != ReceiptStatus.PENDING else None,
                verified_at=days_ago(-day_off, 11, 0) if status in (ReceiptStatus.PUTAWAY_COMPLETE, ReceiptStatus.ACCEPTED, ReceiptStatus.ACCEPTED_WITH_RESERVE) else None,
                verified_by=manager.id if status in (ReceiptStatus.PUTAWAY_COMPLETE, ReceiptStatus.ACCEPTED) else None,
                putaway_completed_at=days_ago(-day_off, 12, 30) if status == ReceiptStatus.PUTAWAY_COMPLETE else None,
                is_cross_dock_candidate=(savings is not None),
                cross_dock_savings_usd=savings,
                wms_sync_status=wms_status,
                wms_synced_at=days_ago(-day_off, 13, 0) if wms_status == "synced" else None,
                notes=None,
            )
            db.add(r); receipts.append(r)
        await db.flush()

        # ── Discrepancies (mix of severities, statuses, types) ────────────────
        disc_specs = [
            (2,  DiscrepancyType.UNDER_SHIPMENT,    DiscrepancySeverity.CRITICAL, DiscrepancyStatus.OPEN,         "PHARMA-MABS-OX",   60, 44,  -26.7, 0.96, "AI: under-shipment 26.7% below PO. Recommend supplier credit + escalation."),
            (3,  DiscrepancyType.UNDER_SHIPMENT,    DiscrepancySeverity.MAJOR,    DiscrepancyStatus.UNDER_REVIEW, "PHARMA-DIAG-RAPID", 200,130,  -35.0, 0.94, "AI: 35% short — verify lot before resolving. May be split-PO from supplier."),
            (5,  DiscrepancyType.OVER_SHIPMENT,     DiscrepancySeverity.MAJOR,    DiscrepancyStatus.RESOLVED,     "SENS-TEMP-RTD",     100, 72,  -28.0, 0.92, "AI: Resolved — partial shipment confirmed by procurement."),
            (5,  DiscrepancyType.SKU_SUBSTITUTION,  DiscrepancySeverity.CRITICAL, DiscrepancyStatus.ESCALATED,    "SENS-VIB-PIEZO",    150,120,   -20.0,0.88, "AI: SKU substitution detected — vendor shipped MEMS instead of piezo. Escalate to procurement."),
            (6,  DiscrepancyType.QUANTITY_MISMATCH, DiscrepancySeverity.MAJOR,    DiscrepancyStatus.OPEN,         "SENS-PRESS-MEM",    200,140,  -30.0, 0.91, "AI: Quantity short — 60 units missing. Recommend supplier debit memo."),
            (10, DiscrepancyType.GTIN_INVALID,      DiscrepancySeverity.MINOR,    DiscrepancyStatus.RESOLVED,     "PHARMA-INSL-100U",  150,150,    0.0, 0.86, "AI: GTIN check digit invalid on 12 cartons. Lot accepted post-relabel."),
            (1,  DiscrepancyType.LABEL_MISMATCH,    DiscrepancySeverity.MINOR,    DiscrepancyStatus.CLOSED,       "PHARMA-VAC-COVD",   120,120,    0.0, 0.83, "AI: Label printed in EN-US, expected EN-US + ES. Closed after relabel."),
            (7,  DiscrepancyType.OVER_SHIPMENT,     DiscrepancySeverity.MINOR,    DiscrepancyStatus.RESOLVED,     "APP-JKT-MED",       120,124,    3.3, 0.78, "AI: 3.3% over — within tolerance. Auto-resolved."),
            (4,  DiscrepancyType.QUANTITY_MISMATCH, DiscrepancySeverity.CRITICAL, DiscrepancyStatus.OPEN,         "TOOL-DRILL-18V",     40, 28,  -30.0, 0.94, "AI: 12 units missing — drivers report partial unload."),
            (8,  DiscrepancyType.LABEL_MISMATCH,    DiscrepancySeverity.MINOR,    DiscrepancyStatus.RESOLVED,     "BEV-SPARK-12X",     300,300,    0.0, 0.74, "AI: Mixed-language labels — accepted; relabel scheduled."),
            (11, DiscrepancyType.OVER_SHIPMENT,     DiscrepancySeverity.MAJOR,    DiscrepancyStatus.RESOLVED,     "PHARMA-INSL-100U",  150,178,   18.7, 0.89, "AI: 18.7% over — supplier credited; over-shipment kept in quarantine 24h."),
            (12, DiscrepancyType.UNDER_SHIPMENT,    DiscrepancySeverity.MAJOR,    DiscrepancyStatus.RESOLVED,     "SENS-TEMP-RTD",     100, 84,  -16.0, 0.90, "AI: Quantity short — debit memo issued."),
            (13, DiscrepancyType.QUANTITY_MISMATCH, DiscrepancySeverity.MINOR,    DiscrepancyStatus.CLOSED,       "PROD-STRAW-12OZ",   200,196,   -2.0, 0.72, "AI: 2% under — within natural variance for fresh produce."),
            (14, DiscrepancyType.LABEL_MISMATCH,    DiscrepancySeverity.MAJOR,    DiscrepancyStatus.UNDER_REVIEW, "PROD-LETT-CASE",     80, 80,    0.0, 0.81, "AI: Lot number mismatch on 8 cases — under review."),
            (15, DiscrepancyType.OVER_SHIPMENT,     DiscrepancySeverity.MINOR,    DiscrepancyStatus.RESOLVED,     "PHARMA-VAC-COVD",   120,124,    3.3, 0.77, "AI: 4 extra vials — supplier confirmed gratis sample."),
            (16, DiscrepancyType.GTIN_INVALID,      DiscrepancySeverity.MAJOR,    DiscrepancyStatus.UNDER_REVIEW, "TOOL-SAW-CIRC",      20, 20,    0.0, 0.85, "AI: GTIN-14 check digit fails on 8 units — quarantine pending re-print."),
            (17, DiscrepancyType.SKU_SUBSTITUTION,  DiscrepancySeverity.MAJOR,    DiscrepancyStatus.OPEN,         "APP-JKT-LRG",        80, 70,  -12.5, 0.87, "AI: 10 units appear to be Medium not Large. Photo evidence captured."),
            (18, DiscrepancyType.UNDER_SHIPMENT,    DiscrepancySeverity.MINOR,    DiscrepancyStatus.RESOLVED,     "BEV-FLAV-LIME",     200,196,   -2.0, 0.73, "AI: Routine 2% shortage — auto-resolved."),
        ]
        for r_idx, dtype, sev, status, sku, exp, recv, var_pct, conf, desc in disc_specs:
            db.add(Discrepancy(
                receipt_id=receipts[r_idx].id,
                company_id=COMPANY_ID,
                discrepancy_type=dtype, severity=sev, status=status,
                sku=sku, expected_quantity=exp, received_quantity=recv,
                variance_pct=var_pct, description=desc,
                ai_detection_confidence=conf,
                resolved_at=(NOW - timedelta(days=random.randint(1, 30))) if status in (DiscrepancyStatus.RESOLVED, DiscrepancyStatus.CLOSED) else None,
                resolved_by=manager.id if status in (DiscrepancyStatus.RESOLVED, DiscrepancyStatus.CLOSED) else None,
            ))

        # ── Cold Chain ────────────────────────────────────────────────────────
        cc_specs = [
            (1,  "BLE-LOG-002", "BLE",  ColdChainStatus.COMPLIANT, 2.0, 8.0,
                [{"ts": (days_ago(45, h, 0)).isoformat(), "temp_c": round(random.uniform(3.2, 7.6), 2)} for h in range(0, 24, 3)],
                3.2, 7.6, 5.4, None, 38.0, 60.0,
                "GDP compliant — all 8 readings within 2-8°C band."),
            (2,  "USB-LOG-031", "USB",  ColdChainStatus.EXCURSION, 2.0, 8.0,
                [{"ts": (days_ago(12, h, 0)).isoformat(), "temp_c": (11.2 if h == 15 else round(random.uniform(2.8, 7.4), 2))} for h in range(0, 24, 3)],
                2.8, 11.2, 8.9, {"excursions": [{"at": days_ago(12, 15, 0).isoformat(), "temp_c": 11.2, "duration_min": 32, "exceeds_max_by_c": 3.2}]},
                40.0, 60.0,
                "Excursion detected — 11.2°C for 32 min during dock dwell. AI flagged for QA review."),
            (10, "BLE-LOG-117", "BLE",  ColdChainStatus.QUARANTINED, -25.0, -15.0,
                [{"ts": (days_ago(7, h, 0)).isoformat(), "temp_c": round(random.uniform(-22.0, -16.0), 2) if h not in (12, 15) else -12.4} for h in range(0, 24, 3)],
                -22.0, -12.4, -17.8, {"excursions": [{"at": days_ago(7, 12, 0).isoformat(), "temp_c": -12.4, "duration_min": 88, "exceeds_max_by_c": 2.6}]},
                None, 60.0,
                "Frozen excursion >60 min — quarantine applied per GDP Annex 15."),
            (11, "USB-LOG-220", "USB",  ColdChainStatus.COMPLIANT,  2.0, 8.0,
                [{"ts": (days_ago(28, h, 0)).isoformat(), "temp_c": round(random.uniform(3.0, 7.0), 2)} for h in range(0, 24, 3)],
                3.0, 7.0, 4.9, None, 35.0, 60.0,
                "Compliant — MKT 4.9°C. Ready for putaway."),
            (12, "BLE-LOG-345", "BLE",  ColdChainStatus.COMPLIANT,  2.0, 8.0,
                [{"ts": (days_ago(41, h, 0)).isoformat(), "temp_c": round(random.uniform(3.5, 7.2), 2)} for h in range(0, 24, 3)],
                3.5, 7.2, 5.1, None, 42.0, 60.0,
                "Compliant. No alerts."),
            (15, "NFC-LOG-008", "NFC",  ColdChainStatus.COMPLIANT,  2.0, 8.0,
                [{"ts": (days_ago(20, h, 0)).isoformat(), "temp_c": round(random.uniform(3.0, 7.4), 2)} for h in range(0, 24, 3)],
                3.0, 7.4, 5.3, None, 28.0, 60.0,
                "Compliant — pallet sensor reading clean across journey."),
            (1,  "USB-LOG-450", "USB",  ColdChainStatus.RELEASED,   2.0, 8.0,
                [{"ts": (days_ago(20, h, 0)).isoformat(), "temp_c": round(random.uniform(2.6, 7.8), 2)} for h in range(0, 24, 3)],
                2.6, 7.8, 5.2, None, 48.0, 60.0,
                "Released from quarantine after QA pharmacist sign-off."),
        ]
        for r_idx, dev, ltype, status, req_min, req_max, readings, min_t, max_t, mkt, exc, dwell, max_dwell, notes in cc_specs:
            db.add(ColdChainRecord(
                receipt_id=receipts[r_idx].id,
                company_id=COMPANY_ID,
                logger_device_id=dev, logger_type=ltype,
                temperature_readings=readings,
                min_recorded_temp=min_t, max_recorded_temp=max_t,
                mean_kinetic_temperature=mkt,
                required_min_temp=req_min, required_max_temp=req_max,
                status=status, excursion_details=exc,
                unloaded_at=days_ago(7, 11, 0), putaway_at=(days_ago(7, 11, 0) + timedelta(minutes=int(dwell or 30))) if dwell else None,
                dwell_minutes=dwell, max_dwell_minutes=max_dwell,
                notes=notes,
            ))

        # ── Damage Assessments ────────────────────────────────────────────────
        damage_specs = [
            (ships[2], DamageType.CRUSH,         72.0, DamageAction.REJECT,
             "GPT-4.1 Mini vision analysis: severe crush damage observed on 3 of 5 photos. Inner cartons compromised; visible product leakage on photo 2. Severity 72/100. Action: REJECT. Insurance claim eligible: vendor liable per Incoterms FOB.",
             ["PHARMA-MABS-OX"], 12.0, "true"),
            (ships[3], DamageType.MOISTURE,      34.0, DamageAction.ACCEPT_WITH_RESERVE,
             "GPT-4.1 Mini vision analysis: water staining on outer cardboard of 4 cartons; inner contents appear dry. Severity 34/100. Action: ACCEPT_WITH_RESERVE — document for vendor claim, isolate flagged units for QA inspection.",
             ["TOOL-BLADE-7CT"], 4.0, "true"),
            (ships[7], DamageType.NONE,           5.0, DamageAction.ACCEPT,
             "GPT-4.1 Mini vision analysis: no visible damage across all 12 photos. Pallet integrity intact, no compression, no moisture. Severity 5/100. Action: ACCEPT.",
             [], 0.0, "false"),
            (ships[9], DamageType.TEMPERATURE,   88.0, DamageAction.REJECT,
             "GPT-4.1 Mini vision analysis: visible thaw marks on 2 cartons + temp logger shows 32-min excursion. Severity 88/100. Action: REJECT — product unsalvageable for pharma cold-chain. Insurance claim filed.",
             ["PHARMA-VAC-COVD"], 18.0, "true"),
            (ships[10], DamageType.CONTAMINATION,58.0, DamageAction.ACCEPT_WITH_RESERVE,
             "GPT-4.1 Mini vision analysis: foreign substance on 1 outer carton — possible cross-contamination from co-loaded freight. Inner seal intact. Severity 58/100. Action: ACCEPT_WITH_RESERVE pending swab test.",
             ["PHARMA-INSL-100U"], 6.0, "true"),
        ]
        for ship, dtype, score, action, reasoning, skus, qty, claim in damage_specs:
            db.add(DamageAssessment(
                shipment_id=ship.id, assessed_by=manager.id,
                photo_urls=[
                    f"https://demo.receiveiq.ai/damage/{ship.shipment_number}/01.jpg",
                    f"https://demo.receiveiq.ai/damage/{ship.shipment_number}/02.jpg",
                    f"https://demo.receiveiq.ai/damage/{ship.shipment_number}/03.jpg",
                ],
                damage_type=dtype, severity_score=score,
                recommended_action=action, gpt_reasoning=reasoning,
                affected_skus=skus, affected_qty=qty,
                insurance_claim_eligible=claim,
            ))

        # ── Vendor Compliance (rolling 90-day scoring) ────────────────────────
        # ships indices valid: 0..11 (12 shipments)
        comp_specs = [
            (freshfarms, ships[0],  True,  92.0, 95.0, 0.5,  92.1, "A"),
            (freshfarms, ships[8],  True,  94.0, 95.0, 0.3,  93.8, "A"),
            (freshfarms, ships[0],  True,  90.0, 92.0, 0.8,  90.7, "A"),
            (coldlink,   ships[1],  True, 100.0, 99.0, 0.0,  98.3, "A"),
            (coldlink,   ships[9],  False, 95.0, 98.0, 2.5,  90.4, "A"),
            (coldlink,   ships[1],  True,  98.0, 99.0, 0.1,  97.6, "A"),
            (pharma,     ships[2],  False, 70.0, 80.0, 4.0,  74.2, "B"),
            (pharma,     ships[10], True,  85.0, 86.0, 1.0,  84.6, "B"),
            (pharma,     ships[10], True,  88.0, 88.0, 0.5,  87.4, "B"),
            (buildright, ships[3],  True,  86.0, 90.0, 1.2,  85.7, "B"),
            (buildright, ships[3],  True,  88.0, 92.0, 0.8,  88.1, "A"),
            (techparts,  ships[4],  True,  82.0, 86.0, 1.8,  82.4, "B"),
            (techparts,  ships[11], True,  92.0, 95.0, 0.6,  91.9, "A"),
            (northstar,  ships[5],  False, 84.0, 88.0, 1.4,  84.0, "B"),
            (apparel,    ships[6],  True,  74.0, 76.0, 5.4,  73.9, "C"),
            (apparel,    ships[6],  True,  78.0, 80.0, 4.8,  77.4, "C"),
            (beverage,   ships[7],  True,  96.0, 97.0, 0.2,  95.4, "A"),
            (beverage,   ships[7],  True,  97.0, 98.0, 0.1,  96.7, "A"),
        ]
        for vendor, ship, on_time, qty_acc, label, dmg, comp, tier in comp_specs:
            db.add(VendorCompliance(
                vendor_id=vendor.id, shipment_id=ship.id,
                period_start=days_ago(90).date(), period_end=NOW.date(),
                on_time_delivery=("true" if on_time else "false"),
                qty_accuracy_score=qty_acc, label_compliance_score=label,
                damage_rate=dmg, composite_score=comp, compliance_tier=tier,
            ))

        await db.commit()

        # ── Summary ───────────────────────────────────────────────────────────
        print("[OK] Demo seed complete")
        print(f"  Users:        3 (admin / manager / analyst)")
        print(f"  Docks:        3")
        print(f"  Vendors:      {len(vendors)}")
        print(f"  POs:          {len(pos)}  (+ {len(po_line_specs)} lines)")
        print(f"  Shipments:    {len(ships)}")
        print(f"  Receipts:     {len(receipts)}")
        print(f"  Discrepancies:{len(disc_specs)}")
        print(f"  Cold-chain:   {len(cc_specs)}")
        print(f"  Damage:       {len(damage_specs)}")
        print(f"  Compliance:   {len(comp_specs)}")
        print("\nLogin:")
        print("  admin@receiveiq.test    / Admin123!")
        print("  manager@receiveiq.demo  / Manager123!")
        print("  analyst@receiveiq.test  / SecurePass123!")


if __name__ == "__main__":
    asyncio.run(main())
