from __future__ import annotations
import random
import string
import uuid
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.auth import get_current_user
from app.database import get_db
from app.models.shipment_receipt import (
    ShipmentReceipt, ReceiptStatus, ReceiptLineItem
)
from app.models.user import User
from app.services.audit_log_service import log_action
from app.services.putaway_service import generate_putaway_instructions, detect_cross_dock_opportunities

router = APIRouter(prefix="/receipts", tags=["receipts"])


def _generate_receipt_number(company_id: uuid.UUID) -> str:
    short = str(company_id).replace("-", "")[:6].upper()
    suffix = "".join(random.choices(string.ascii_uppercase + string.digits, k=6))
    return f"RCV-{short}-{suffix}"


class ReceiptCreate(BaseModel):
    po_id: Optional[uuid.UUID] = None
    vendor_id: Optional[uuid.UUID] = None
    dock_id: Optional[str] = None
    notes: Optional[str] = None


class ReceiptLineCreate(BaseModel):
    sku: str
    gtin: Optional[str] = None
    sscc: Optional[str] = None
    description: Optional[str] = None
    received_quantity: float
    unit_of_measure: str = "EA"
    lot_number: Optional[str] = None
    expiry_date: Optional[str] = None


class ReceiptOut(BaseModel):
    id: uuid.UUID
    receipt_number: str
    status: ReceiptStatus
    po_id: Optional[uuid.UUID]
    vendor_id: Optional[uuid.UUID]
    dock_id: Optional[str]
    bol_shipper: Optional[str]
    bol_consignee: Optional[str]
    bol_pro_number: Optional[str]
    bol_carrier: Optional[str]
    bol_total_weight_kg: Optional[float]
    bol_piece_count: Optional[int]
    is_cross_dock_candidate: bool
    cross_dock_savings_usd: Optional[float]
    wms_sync_status: Optional[str]
    notes: Optional[str]

    model_config = ConfigDict(from_attributes=True)


class PutawayResponse(BaseModel):
    receipt_id: str
    instructions: list[dict] | dict | None = None


@router.post("", response_model=ReceiptOut, status_code=201)
async def create_receipt(
    body: ReceiptCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    receipt = ShipmentReceipt(
        company_id=current_user.company_id,
        receipt_number=_generate_receipt_number(current_user.company_id),
        created_by=current_user.id,
        **body.model_dump(exclude_none=True),
    )
    db.add(receipt)
    await db.flush()
    await log_action(db, "receipt_created", "receipt", str(receipt.id), current_user.id, current_user.company_id)
    return receipt


@router.get("", response_model=list[ReceiptOut])
async def list_receipts(
    status: Optional[ReceiptStatus] = None,
    dock_id: Optional[str] = None,
    vendor_id: Optional[uuid.UUID] = None,
    limit: int = 50,
    offset: int = 0,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    q = select(ShipmentReceipt).where(ShipmentReceipt.company_id == current_user.company_id)
    if status:
        q = q.where(ShipmentReceipt.status == status)
    if dock_id:
        q = q.where(ShipmentReceipt.dock_id == dock_id)
    if vendor_id:
        q = q.where(ShipmentReceipt.vendor_id == vendor_id)
    q = q.order_by(ShipmentReceipt.created_at.desc()).offset(offset).limit(limit)
    result = await db.execute(q)
    return result.scalars().all()


@router.get("/{receipt_id}", response_model=ReceiptOut)
async def get_receipt(
    receipt_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    result = await db.execute(
        select(ShipmentReceipt).where(
            ShipmentReceipt.id == receipt_id,
            ShipmentReceipt.company_id == current_user.company_id,
        )
    )
    receipt = result.scalar_one_or_none()
    if not receipt:
        raise HTTPException(status_code=404, detail="Receipt not found")
    return receipt


@router.patch("/{receipt_id}/status", response_model=ReceiptOut)
async def update_receipt_status(
    receipt_id: uuid.UUID,
    new_status: ReceiptStatus,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    result = await db.execute(
        select(ShipmentReceipt).where(
            ShipmentReceipt.id == receipt_id,
            ShipmentReceipt.company_id == current_user.company_id,
        )
    )
    receipt = result.scalar_one_or_none()
    if not receipt:
        raise HTTPException(status_code=404, detail="Receipt not found")
    receipt.status = new_status
    await db.flush()
    await log_action(
        db, "receipt_status_updated", "receipt", str(receipt_id),
        current_user.id, current_user.company_id, {"new_status": new_status}
    )
    return receipt


@router.post("/{receipt_id}/lines", status_code=201)
async def add_receipt_lines(
    receipt_id: uuid.UUID,
    lines: list[ReceiptLineCreate],
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    result = await db.execute(
        select(ShipmentReceipt).where(
            ShipmentReceipt.id == receipt_id,
            ShipmentReceipt.company_id == current_user.company_id,
        )
    )
    receipt = result.scalar_one_or_none()
    if not receipt:
        raise HTTPException(status_code=404, detail="Receipt not found")

    created = []
    for line_data in lines:
        line = ReceiptLineItem(
            receipt_id=receipt_id,
            **line_data.model_dump(exclude_none=True),
        )
        db.add(line)
        created.append(line)
    await db.flush()
    return {"created": len(created), "receipt_id": str(receipt_id)}


@router.post("/{receipt_id}/putaway", response_model=PutawayResponse)
async def generate_putaway(
    receipt_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """FR-33, FR-34: Generate putaway instructions for the receipt."""
    result = await db.execute(
        select(ShipmentReceipt).where(
            ShipmentReceipt.id == receipt_id,
            ShipmentReceipt.company_id == current_user.company_id,
        )
    )
    receipt = result.scalar_one_or_none()
    if not receipt:
        raise HTTPException(status_code=404, detail="Receipt not found")

    lines_result = await db.execute(
        select(ReceiptLineItem).where(ReceiptLineItem.receipt_id == receipt_id)
    )
    lines = [
        {
            "sku": ln.sku,
            "received_quantity": ln.received_quantity,
            "receipt_id": str(receipt_id),
        }
        for ln in lines_result.scalars().all()
    ]

    instructions = await generate_putaway_instructions(lines, {})
    receipt.putaway_instructions = instructions
    await db.flush()
    await log_action(
        db, "putaway_generated", "receipt", str(receipt_id),
        current_user.id, current_user.company_id
    )
    return {"receipt_id": str(receipt_id), "instructions": instructions}
