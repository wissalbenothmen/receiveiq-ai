from __future__ import annotations
import random, string, uuid
from datetime import datetime, timezone
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.auth import get_current_user
from app.database import get_db
from app.models.shipment import Shipment, ShipmentStatus
from app.models.user import User
from app.services.audit_service import log_action

router = APIRouter(prefix="/shipments", tags=["shipments"])


class ShipmentCreate(BaseModel):
    dock_id: uuid.UUID
    vendor_id: uuid.UUID
    carrier_name: Optional[str] = None
    bol_number: Optional[str] = None
    pro_number: Optional[str] = None
    trailer_number: Optional[str] = None
    seal_number: Optional[str] = None
    scheduled_at: Optional[datetime] = None
    notes: Optional[str] = None


class ShipmentOut(BaseModel):
    id: uuid.UUID
    shipment_number: str
    dock_id: uuid.UUID
    vendor_id: uuid.UUID
    status: ShipmentStatus
    carrier_name: Optional[str]
    bol_number: Optional[str]
    pro_number: Optional[str]
    lines_verified: int
    discrepancy_count: int
    damage_score: Optional[float]
    overall_result: Optional[str]
    wms_synced: str

    model_config = ConfigDict(from_attributes=True)
def _gen_shipment_number() -> str:
    return "RCV-" + "".join(random.choices(string.ascii_uppercase + string.digits, k=8))


@router.post("", response_model=ShipmentOut, status_code=201)
async def create_shipment(
    body: ShipmentCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    shipment = Shipment(
        shipment_number=_gen_shipment_number(),
        dock_id=body.dock_id,
        vendor_id=body.vendor_id,
        company_id=current_user.company_id,
        created_by=current_user.id,
        **body.model_dump(exclude={"dock_id", "vendor_id"}),
    )
    db.add(shipment)
    await db.flush()
    await log_action(db, "shipment_created", "shipment", str(shipment.id), current_user.id, shipment.id)
    return shipment


@router.get("", response_model=list[ShipmentOut])
async def list_shipments(
    status: Optional[ShipmentStatus] = None,
    limit: int = 50,
    offset: int = 0,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    q = select(Shipment).where(Shipment.company_id == current_user.company_id)
    if status:
        q = q.where(Shipment.status == status)
    q = q.order_by(Shipment.created_at.desc()).offset(offset).limit(limit)
    result = await db.execute(q)
    return result.scalars().all()


@router.get("/{shipment_id}", response_model=ShipmentOut)
async def get_shipment(
    shipment_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    result = await db.execute(
        select(Shipment).where(Shipment.id == shipment_id, Shipment.company_id == current_user.company_id)
    )
    s = result.scalar_one_or_none()
    if not s:
        raise HTTPException(status_code=404, detail="Shipment not found")
    return s


@router.patch("/{shipment_id}/arrive")
async def mark_arrived(
    shipment_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    result = await db.execute(
        select(Shipment).where(Shipment.id == shipment_id, Shipment.company_id == current_user.company_id)
    )
    s = result.scalar_one_or_none()
    if not s:
        raise HTTPException(status_code=404, detail="Shipment not found")
    s.arrived_at = datetime.now(timezone.utc)
    s.status = ShipmentStatus.IN_PROGRESS
    await db.flush()
    await log_action(db, "shipment_arrived", "shipment", str(shipment_id), current_user.id, shipment_id)
    return {"status": "arrived", "arrived_at": s.arrived_at}
