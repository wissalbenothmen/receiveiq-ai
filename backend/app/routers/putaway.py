from __future__ import annotations
import uuid
from datetime import datetime, timezone
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.auth import get_current_user
from app.database import get_db
from app.models.putaway_instruction import PutawayInstruction, PutawayStatus
from app.models.receiving_line import ReceivingLine
from app.models.purchase_order_line import PurchaseOrderLine
from app.models.user import User
from app.services.putaway_engine import generate_putaway_instructions
from app.services.audit_service import log_action
from app.config import get_settings

router = APIRouter(prefix="/putaway", tags=["putaway"])
settings = get_settings()


class PutawayOut(BaseModel):
    id: uuid.UUID
    shipment_id: uuid.UUID
    sku: str
    quantity: float
    location_code: str
    zone: Optional[str]
    storage_type: Optional[str]
    is_cross_dock: str
    estimated_cost_saving: Optional[float]
    status: PutawayStatus

    model_config = ConfigDict(from_attributes=True)
@router.post("/generate/{shipment_id}", response_model=list[PutawayOut])
async def generate_putaway(
    shipment_id: uuid.UUID,
    open_outbound_skus: list[str] | None = None,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    lines_result = await db.execute(
        select(ReceivingLine).where(ReceivingLine.shipment_id == shipment_id)
    )
    receiving_lines = lines_result.scalars().all()
    if not receiving_lines:
        raise HTTPException(status_code=404, detail="No receiving lines found for shipment")

    # Fetch cold-chain details from PO lines
    line_data = []
    for rl in receiving_lines:
        pol = None
        if rl.po_line_id:
            pol_result = await db.execute(select(PurchaseOrderLine).where(PurchaseOrderLine.id == rl.po_line_id))
            pol = pol_result.scalar_one_or_none()
        line_data.append({
            "sku": rl.sku,
            "description": str(rl.description),
            "received_qty": rl.received_qty,
            "uom": "EA",
            "is_cold_chain": pol.is_cold_chain if pol else "false",
            "temp_min_c": pol.temp_min_c if pol else None,
            "temp_max_c": pol.temp_max_c if pol else None,
            "expiry_date": str(pol.expiry_date) if pol and pol.expiry_date else None,
            "lot_number": rl.lot_number,
        })

    instructions = generate_putaway_instructions(
        line_data,
        open_outbound_skus=open_outbound_skus,
        cross_dock_window_hours=settings.CROSS_DOCK_WINDOW_HOURS,
    )

    created = []
    for inst in instructions:
        pi = PutawayInstruction(
            shipment_id=shipment_id,
            sku=inst["sku"],
            description=inst.get("description"),
            quantity=inst["quantity"],
            uom=inst.get("uom", "EA"),
            location_code=inst["location_code"],
            zone=inst.get("zone"),
            storage_type=inst.get("storage_type"),
            fifo_fefo_date=inst.get("fifo_fefo_date"),
            is_cross_dock=inst["is_cross_dock"],
            estimated_cost_saving=inst.get("estimated_cost_saving"),
        )
        db.add(pi)
        created.append(pi)

    await db.flush()
    await log_action(db, "putaway_generated", "putaway_instruction", str(shipment_id),
                     current_user.id, shipment_id, {"count": len(created)})
    return created


@router.patch("/{instruction_id}/complete", response_model=PutawayOut)
async def complete_putaway(
    instruction_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    result = await db.execute(select(PutawayInstruction).where(PutawayInstruction.id == instruction_id))
    pi = result.scalar_one_or_none()
    if not pi:
        raise HTTPException(status_code=404, detail="Instruction not found")
    pi.status = PutawayStatus.COMPLETED
    pi.completed_by = current_user.id
    pi.completed_at = datetime.now(timezone.utc)
    await db.flush()
    return pi


@router.get("/shipment/{shipment_id}", response_model=list[PutawayOut])
async def list_putaway(
    shipment_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    result = await db.execute(
        select(PutawayInstruction).where(PutawayInstruction.shipment_id == shipment_id)
        .order_by(PutawayInstruction.created_at)
    )
    return result.scalars().all()
