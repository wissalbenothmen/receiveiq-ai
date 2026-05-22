from __future__ import annotations
import uuid
from datetime import date
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.auth import get_current_user
from app.database import get_db
from app.models.purchase_order import PurchaseOrder, POStatus
from app.models.purchase_order_line import PurchaseOrderLine
from app.models.user import User
from app.services.audit_log_service import log_action

router = APIRouter(prefix="/purchase-orders", tags=["purchase-orders"])


class POLineCreate(BaseModel):
    line_number: int
    sku: str
    gtin: Optional[str] = None
    description: str
    ordered_quantity: float
    unit_of_measure: str = "EA"
    unit_price_usd: Optional[float] = None
    lot_number: Optional[str] = None
    expiry_date: Optional[date] = None
    requires_cold_chain: bool = False
    min_temp_celsius: Optional[float] = None
    max_temp_celsius: Optional[float] = None


class POCreate(BaseModel):
    vendor_id: uuid.UUID
    po_number: str
    expected_delivery_date: Optional[date] = None
    ship_to_dock: Optional[str] = None
    total_value_usd: Optional[float] = None
    notes: Optional[str] = None
    lines: list[POLineCreate] = []


class POOut(BaseModel):
    id: uuid.UUID
    po_number: str
    vendor_id: uuid.UUID
    status: POStatus
    expected_delivery_date: Optional[date]
    ship_to_dock: Optional[str]
    total_value_usd: Optional[float]
    notes: Optional[str]

    model_config = ConfigDict(from_attributes=True)
@router.post("", response_model=POOut, status_code=201)
async def create_po(
    body: POCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    existing = await db.execute(
        select(PurchaseOrder).where(
            PurchaseOrder.po_number == body.po_number,
            PurchaseOrder.company_id == current_user.company_id,
        )
    )
    if existing.scalar_one_or_none():
        raise HTTPException(status_code=409, detail="PO number already exists")

    po_data = body.model_dump(exclude={"lines"})
    po = PurchaseOrder(
        company_id=current_user.company_id,
        created_by=current_user.id,
        **po_data,
    )
    db.add(po)
    await db.flush()

    for line_data in body.lines:
        line = PurchaseOrderLine(
            po_id=po.id,
            line_number=line_data.line_number,
            sku=line_data.sku,
            gtin=line_data.gtin,
            description=line_data.description,
            ordered_qty=line_data.ordered_quantity,
            uom=line_data.unit_of_measure,
            unit_cost=line_data.unit_price_usd,
            lot_number=line_data.lot_number,
            expiry_date=line_data.expiry_date,
            is_cold_chain="true" if line_data.requires_cold_chain else "false",
            temp_min_c=line_data.min_temp_celsius,
            temp_max_c=line_data.max_temp_celsius,
        )
        db.add(line)

    await db.flush()
    await log_action(db, "po_created", "purchase_order", str(po.id), current_user.id, current_user.company_id)
    return po


@router.get("", response_model=list[POOut])
async def list_pos(
    status: Optional[POStatus] = None,
    vendor_id: Optional[uuid.UUID] = None,
    limit: int = 50,
    offset: int = 0,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    q = select(PurchaseOrder).where(PurchaseOrder.company_id == current_user.company_id)
    if status:
        q = q.where(PurchaseOrder.status == status)
    if vendor_id:
        q = q.where(PurchaseOrder.vendor_id == vendor_id)
    q = q.order_by(PurchaseOrder.created_at.desc()).offset(offset).limit(limit)
    result = await db.execute(q)
    return result.scalars().all()


@router.get("/{po_id}", response_model=POOut)
async def get_po(
    po_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    result = await db.execute(
        select(PurchaseOrder).where(
            PurchaseOrder.id == po_id,
            PurchaseOrder.company_id == current_user.company_id,
        )
    )
    po = result.scalar_one_or_none()
    if not po:
        raise HTTPException(status_code=404, detail="Purchase order not found")
    return po


@router.get("/{po_id}/lines")
async def get_po_lines(
    po_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    result = await db.execute(
        select(PurchaseOrderLine).where(PurchaseOrderLine.po_id == po_id).order_by(PurchaseOrderLine.line_number)
    )
    return result.scalars().all()
