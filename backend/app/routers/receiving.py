from __future__ import annotations
import uuid
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.auth import get_current_user
from app.database import get_db
from app.models.receiving_line import ReceivingLine, DiscrepancyType, DiscrepancySeverity
from app.models.shipment import Shipment
from app.models.user import User
from app.services.discrepancy_engine import classify_discrepancy, summarize_shipment_discrepancies
from app.services.gtin_validator import validate_gtin
from app.services.audit_service import log_action

router = APIRouter(prefix="/receiving", tags=["receiving"])


class ReceivingLineCreate(BaseModel):
    shipment_id: uuid.UUID
    po_line_id: Optional[uuid.UUID] = None
    sku: str
    received_sku: Optional[str] = None
    gtin: Optional[str] = None
    description: str
    ordered_qty: float
    received_qty: float
    uom: str = "EA"
    lot_number: Optional[str] = None
    voice_confirmed: bool = False


class ReceivingLineOut(BaseModel):
    id: uuid.UUID
    shipment_id: uuid.UUID
    sku: str
    gtin: Optional[str]
    description: str
    ordered_qty: float
    received_qty: float
    variance_qty: float
    variance_pct: float
    discrepancy_type: DiscrepancyType
    discrepancy_severity: DiscrepancySeverity
    gtin_validated: str
    voice_confirmed: str

    model_config = ConfigDict(from_attributes=True)
@router.post("", response_model=ReceivingLineOut, status_code=201)
async def add_receiving_line(
    body: ReceivingLineCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    ship_result = await db.execute(
        select(Shipment).where(Shipment.id == body.shipment_id, Shipment.company_id == current_user.company_id)
    )
    if not ship_result.scalar_one_or_none():
        raise HTTPException(status_code=404, detail="Shipment not found")

    # Validate GTIN if provided
    gtin_valid = "false"
    if body.gtin:
        gtin_result = validate_gtin(body.gtin)
        gtin_valid = "true" if gtin_result["valid"] else "false"

    received_sku = body.received_sku or body.sku
    disc = classify_discrepancy(body.ordered_qty, body.received_qty, body.sku, received_sku)

    line = ReceivingLine(
        shipment_id=body.shipment_id,
        po_line_id=body.po_line_id,
        sku=body.sku,
        gtin=body.gtin,
        description=body.description,
        ordered_qty=body.ordered_qty,
        received_qty=body.received_qty,
        variance_qty=disc["variance_qty"],
        variance_pct=disc["variance_pct"],
        discrepancy_type=DiscrepancyType(disc["discrepancy_type"]),
        discrepancy_severity=DiscrepancySeverity(disc["discrepancy_severity"]),
        gtin_validated=gtin_valid,
        voice_confirmed="true" if body.voice_confirmed else "false",
    )
    db.add(line)
    await db.flush()

    # Update shipment counters
    ship = ship_result.scalar_one_or_none()
    if ship:
        ship.lines_verified = (ship.lines_verified or 0) + 1
        if disc["discrepancy_type"] != "none":
            ship.discrepancy_count = (ship.discrepancy_count or 0) + 1

    await log_action(db, "line_received", "receiving_line", str(line.id),
                     current_user.id, body.shipment_id,
                     {"sku": body.sku, "variance_pct": disc["variance_pct"],
                      "severity": disc["discrepancy_severity"]})
    return line


@router.get("/shipment/{shipment_id}", response_model=list[ReceivingLineOut])
async def list_receiving_lines(
    shipment_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    result = await db.execute(
        select(ReceivingLine).where(ReceivingLine.shipment_id == shipment_id)
        .order_by(ReceivingLine.created_at)
    )
    return result.scalars().all()


@router.get("/shipment/{shipment_id}/summary")
async def discrepancy_summary(
    shipment_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    result = await db.execute(
        select(ReceivingLine).where(ReceivingLine.shipment_id == shipment_id)
    )
    lines = result.scalars().all()
    data = [
        {"discrepancy_type": l.discrepancy_type.value, "discrepancy_severity": l.discrepancy_severity.value}
        for l in lines
    ]
    return summarize_shipment_discrepancies(data)
