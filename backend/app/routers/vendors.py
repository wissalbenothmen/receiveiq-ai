from __future__ import annotations
import uuid
from collections import defaultdict
from datetime import date, timedelta
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.auth import get_current_user
from app.database import get_db
from app.models.vendor import Vendor
from app.models.vendor_compliance import VendorCompliance
from app.models.user import User
from app.services.vendor_scorer import calculate_composite_score, calculate_rolling_vendor_score, score_to_tier

router = APIRouter(prefix="/vendors", tags=["vendors"])


class VendorCreate(BaseModel):
    vendor_code: str
    name: str
    contact_email: Optional[str] = None
    alert_threshold: float = 70.0


class VendorOut(BaseModel):
    id: uuid.UUID
    vendor_code: str
    name: str
    compliance_score: float
    compliance_tier: str
    alert_threshold: float

    model_config = ConfigDict(from_attributes=True)


class VendorListOut(BaseModel):
    id: uuid.UUID
    vendor_code: str
    name: str
    contact_email: Optional[str]
    compliance_score: float
    compliance_tier: str
    alert_threshold: float
    on_time_delivery_score: Optional[float]
    quantity_accuracy_score: Optional[float]
    label_compliance_score: Optional[float]
    damage_rate_score: Optional[float]
    total_shipments: int
    is_active: bool


class ComplianceRecord(BaseModel):
    shipment_id: uuid.UUID
    on_time_delivery: bool
    qty_accuracy_score: float
    label_compliance_score: float
    damage_rate: float


@router.post("", response_model=VendorOut, status_code=201)
async def create_vendor(
    body: VendorCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    existing = await db.execute(select(Vendor).where(Vendor.vendor_code == body.vendor_code))
    if existing.scalar_one_or_none():
        raise HTTPException(status_code=409, detail="Vendor code already exists")
    vendor = Vendor(**body.model_dump())
    db.add(vendor)
    await db.flush()
    return vendor


@router.get("", response_model=list[VendorListOut])
async def list_vendors(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    vendors_result = await db.execute(
        select(Vendor).where(Vendor.is_active == "true").order_by(Vendor.name)
    )
    vendors = vendors_result.scalars().all()

    if not vendors:
        return []

    vendor_ids = [v.id for v in vendors]
    comp_result = await db.execute(
        select(VendorCompliance)
        .where(VendorCompliance.vendor_id.in_(vendor_ids))
        .order_by(VendorCompliance.calculated_at.desc())
    )
    all_compliance = comp_result.scalars().all()

    by_vendor: dict[uuid.UUID, list[dict]] = defaultdict(list)
    for c in all_compliance:
        by_vendor[c.vendor_id].append({
            "on_time_delivery": c.on_time_delivery,
            "qty_accuracy_score": c.qty_accuracy_score,
            "label_compliance_score": c.label_compliance_score,
            "damage_rate": c.damage_rate,
        })

    out = []
    for v in vendors:
        records = by_vendor[v.id][:90]
        rolling = calculate_rolling_vendor_score(records) if records else {}
        out.append(VendorListOut(
            id=v.id,
            vendor_code=v.vendor_code,
            name=v.name,
            contact_email=v.contact_email,
            compliance_score=v.compliance_score,
            compliance_tier=v.compliance_tier,
            alert_threshold=v.alert_threshold,
            on_time_delivery_score=rolling.get("on_time_pct"),
            quantity_accuracy_score=rolling.get("avg_qty_accuracy"),
            label_compliance_score=rolling.get("avg_label_compliance"),
            damage_rate_score=rolling.get("avg_damage_rate"),
            total_shipments=rolling.get("record_count", 0),
            is_active=v.is_active == "true",
        ))
    return out


@router.post("/{vendor_id}/compliance", status_code=201)
async def record_compliance(
    vendor_id: uuid.UUID,
    body: ComplianceRecord,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    vendor = await db.get(Vendor, vendor_id)
    if not vendor:
        raise HTTPException(status_code=404, detail="Vendor not found")

    today = date.today()
    period_start = today - timedelta(days=90)

    score = calculate_composite_score(
        on_time=body.on_time_delivery,
        qty_accuracy=body.qty_accuracy_score,
        label_compliance=body.label_compliance_score,
        damage_rate=body.damage_rate,
    )
    compliance = VendorCompliance(
        vendor_id=vendor_id,
        shipment_id=body.shipment_id,
        period_start=period_start,
        period_end=today,
        on_time_delivery="true" if body.on_time_delivery else "false",
        qty_accuracy_score=body.qty_accuracy_score,
        label_compliance_score=body.label_compliance_score,
        damage_rate=body.damage_rate,
        composite_score=score,
        compliance_tier=score_to_tier(score),
    )
    db.add(compliance)

    rows = await db.execute(
        select(VendorCompliance).where(VendorCompliance.vendor_id == vendor_id)
        .order_by(VendorCompliance.calculated_at.desc()).limit(90)
    )
    all_records = [
        {"on_time_delivery": r.on_time_delivery, "qty_accuracy_score": r.qty_accuracy_score,
         "label_compliance_score": r.label_compliance_score, "damage_rate": r.damage_rate}
        for r in rows.scalars().all()
    ]
    rolling = calculate_rolling_vendor_score(all_records)
    vendor.compliance_score = rolling["composite_score"]
    vendor.compliance_tier = rolling["tier"]
    await db.flush()
    return {"compliance_id": str(compliance.id), "composite_score": score, "rolling": rolling}


@router.post("/{vendor_id}/refresh-score")
async def refresh_vendor_score(
    vendor_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    vendor = await db.get(Vendor, vendor_id)
    if not vendor:
        raise HTTPException(status_code=404, detail="Vendor not found")

    rows = await db.execute(
        select(VendorCompliance).where(VendorCompliance.vendor_id == vendor_id)
        .order_by(VendorCompliance.calculated_at.desc()).limit(90)
    )
    records = [
        {"on_time_delivery": r.on_time_delivery, "qty_accuracy_score": r.qty_accuracy_score,
         "label_compliance_score": r.label_compliance_score, "damage_rate": r.damage_rate}
        for r in rows.scalars().all()
    ]
    rolling = calculate_rolling_vendor_score(records)
    vendor.compliance_score = rolling["composite_score"]
    vendor.compliance_tier = rolling["tier"]
    await db.flush()
    return {"vendor_id": str(vendor_id), "rolling": rolling}


@router.get("/{vendor_id}", response_model=VendorOut)
async def get_vendor(
    vendor_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    vendor = await db.get(Vendor, vendor_id)
    if not vendor:
        raise HTTPException(status_code=404, detail="Vendor not found")
    return vendor


@router.get("/{vendor_id}/scorecard")
async def vendor_scorecard(
    vendor_id: uuid.UUID,
    days: int = 90,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    vendor = await db.get(Vendor, vendor_id)
    if not vendor:
        raise HTTPException(status_code=404, detail="Vendor not found")
    rows = await db.execute(
        select(VendorCompliance).where(VendorCompliance.vendor_id == vendor_id)
        .order_by(VendorCompliance.calculated_at.desc()).limit(days)
    )
    records = [
        {"on_time_delivery": r.on_time_delivery, "qty_accuracy_score": r.qty_accuracy_score,
         "label_compliance_score": r.label_compliance_score, "damage_rate": r.damage_rate,
         "composite_score": r.composite_score, "compliance_tier": r.compliance_tier}
        for r in rows.scalars().all()
    ]
    rolling = calculate_rolling_vendor_score(records)
    return {
        "vendor_id": str(vendor.id),
        "vendor_name": vendor.name,
        "vendor_code": vendor.vendor_code,
        "total_shipments": rolling.get("record_count", len(records)),
        "composite_score": rolling.get("composite_score", 100.0),
        "tier": rolling.get("tier", "A"),
        "on_time_pct": rolling.get("on_time_pct"),
        "avg_qty_accuracy": rolling.get("avg_qty_accuracy"),
        "avg_label_compliance": rolling.get("avg_label_compliance"),
        "avg_damage_rate": rolling.get("avg_damage_rate"),
        "history": records,
    }
