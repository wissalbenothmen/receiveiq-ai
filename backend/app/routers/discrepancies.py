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
from app.models.discrepancy import Discrepancy, DiscrepancySeverity, DiscrepancyStatus, DiscrepancyType
from app.models.purchase_order import PurchaseOrder
from app.models.purchase_order_line import PurchaseOrderLine
from app.models.shipment_receipt import ReceiptLineItem, ShipmentReceipt
from app.models.user import User, UserRole
from app.services.discrepancy_service import ai_analyze_discrepancies, detect_quantity_discrepancies
from app.services.audit_log_service import log_action

router = APIRouter(prefix="/discrepancies", tags=["discrepancies"])


class DiscrepancyOut(BaseModel):
    id: uuid.UUID
    receipt_id: uuid.UUID
    discrepancy_type: DiscrepancyType
    severity: DiscrepancySeverity
    status: DiscrepancyStatus
    sku: Optional[str]
    expected_quantity: Optional[float]
    received_quantity: Optional[float]
    variance_pct: Optional[float]
    description: str
    ai_detection_confidence: Optional[float]
    is_overridden: bool
    override_reason: Optional[str]

    model_config = ConfigDict(from_attributes=True)
class OverrideRequest(BaseModel):
    reason: str
    approver_id: Optional[uuid.UUID] = None


@router.get("/receipts/all", response_model=list[DiscrepancyOut])
async def list_all_discrepancies(
    severity: Optional[DiscrepancySeverity] = None,
    status_filter: Optional[DiscrepancyStatus] = None,
    limit: int = 200,
    offset: int = 0,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    q = select(Discrepancy).where(Discrepancy.company_id == current_user.company_id)
    if severity:
        q = q.where(Discrepancy.severity == severity)
    if status_filter:
        q = q.where(Discrepancy.status == status_filter)
    q = q.order_by(Discrepancy.created_at.desc()).offset(offset).limit(limit)
    result = await db.execute(q)
    return result.scalars().all()


@router.post("/receipts/{receipt_id}/detect", response_model=list[DiscrepancyOut])
async def detect_discrepancies(
    receipt_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """FR-14 to FR-19: Auto-detect discrepancies for a receipt vs its PO."""
    receipt_result = await db.execute(
        select(ShipmentReceipt).where(
            ShipmentReceipt.id == receipt_id,
            ShipmentReceipt.company_id == current_user.company_id,
        )
    )
    receipt = receipt_result.scalar_one_or_none()
    if not receipt:
        raise HTTPException(status_code=404, detail="Receipt not found")
    if not receipt.po_id:
        raise HTTPException(status_code=400, detail="Receipt has no linked purchase order")

    # Get PO lines
    po_lines_result = await db.execute(
        select(PurchaseOrderLine).where(PurchaseOrderLine.po_id == receipt.po_id)
    )
    po_lines = [
        {"sku": ln.sku, "ordered_quantity": ln.ordered_qty}
        for ln in po_lines_result.scalars().all()
    ]

    # Get receipt lines
    recv_lines_result = await db.execute(
        select(ReceiptLineItem).where(ReceiptLineItem.receipt_id == receipt_id)
    )
    recv_lines = [
        {"sku": ln.sku, "received_quantity": ln.received_quantity}
        for ln in recv_lines_result.scalars().all()
    ]

    raw_discrepancies = detect_quantity_discrepancies(po_lines, recv_lines)
    enriched = await ai_analyze_discrepancies(
        raw_discrepancies, {"po_id": str(receipt.po_id), "vendor_id": str(receipt.vendor_id)}
    )

    saved = []
    for d in enriched:
        disc = Discrepancy(
            receipt_id=receipt_id,
            company_id=current_user.company_id,
            discrepancy_type=d["discrepancy_type"],
            severity=d["severity"],
            sku=d.get("sku"),
            expected_quantity=d.get("expected_quantity"),
            received_quantity=d.get("received_quantity"),
            variance_pct=d.get("variance_pct"),
            description=d["description"],
            ai_detection_confidence=d.get("ai_detection_confidence"),
        )
        db.add(disc)
        saved.append(disc)

    await db.flush()
    await log_action(
        db, "discrepancies_detected", "receipt", str(receipt_id),
        current_user.id, current_user.company_id, {"count": len(saved)}
    )
    return saved


@router.get("/receipts/{receipt_id}", response_model=list[DiscrepancyOut])
async def list_receipt_discrepancies(
    receipt_id: uuid.UUID,
    severity: Optional[DiscrepancySeverity] = None,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    q = select(Discrepancy).where(
        Discrepancy.receipt_id == receipt_id,
        Discrepancy.company_id == current_user.company_id,
    )
    if severity:
        q = q.where(Discrepancy.severity == severity)
    q = q.order_by(Discrepancy.created_at.desc())
    result = await db.execute(q)
    return result.scalars().all()


class StatusUpdateRequest(BaseModel):
    status: DiscrepancyStatus


@router.patch("/{discrepancy_id}", response_model=DiscrepancyOut)
async def update_discrepancy_status(
    discrepancy_id: uuid.UUID,
    body: StatusUpdateRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Update discrepancy status (resolve, escalate, etc.)."""
    result = await db.execute(
        select(Discrepancy).where(
            Discrepancy.id == discrepancy_id,
            Discrepancy.company_id == current_user.company_id,
        )
    )
    disc = result.scalar_one_or_none()
    if not disc:
        raise HTTPException(status_code=404, detail="Discrepancy not found")

    disc.status = body.status
    if body.status == DiscrepancyStatus.RESOLVED:
        disc.resolved_by = current_user.id
        disc.resolved_at = datetime.now(timezone.utc)
    await db.flush()
    await log_action(
        db, "discrepancy_status_updated", "discrepancy", str(discrepancy_id),
        current_user.id, current_user.company_id, {"new_status": body.status.value}
    )
    return disc


@router.patch("/{discrepancy_id}/override", response_model=DiscrepancyOut)
async def override_discrepancy(
    discrepancy_id: uuid.UUID,
    body: OverrideRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """FR-48: Manual override with mandatory reason code and supervisor approval."""
    result = await db.execute(
        select(Discrepancy).where(
            Discrepancy.id == discrepancy_id,
            Discrepancy.company_id == current_user.company_id,
        )
    )
    disc = result.scalar_one_or_none()
    if not disc:
        raise HTTPException(status_code=404, detail="Discrepancy not found")

    disc.is_overridden = True
    disc.override_reason = body.reason
    disc.override_by = current_user.id
    disc.override_approved_by = body.approver_id
    disc.override_at = datetime.now(timezone.utc)
    disc.status = DiscrepancyStatus.RESOLVED
    await db.flush()
    await log_action(
        db, "discrepancy_overridden", "discrepancy", str(discrepancy_id),
        current_user.id, current_user.company_id,
        {"reason": body.reason, "approved_by": str(body.approver_id) if body.approver_id else None}
    )
    return disc


@router.patch("/{discrepancy_id}/resolve", response_model=DiscrepancyOut)
async def resolve_discrepancy(
    discrepancy_id: uuid.UUID,
    notes: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    result = await db.execute(
        select(Discrepancy).where(
            Discrepancy.id == discrepancy_id,
            Discrepancy.company_id == current_user.company_id,
        )
    )
    disc = result.scalar_one_or_none()
    if not disc:
        raise HTTPException(status_code=404, detail="Discrepancy not found")

    disc.status = DiscrepancyStatus.RESOLVED
    disc.resolved_by = current_user.id
    disc.resolved_at = datetime.now(timezone.utc)
    disc.resolution_notes = notes
    await db.flush()
    await log_action(
        db, "discrepancy_resolved", "discrepancy", str(discrepancy_id),
        current_user.id, current_user.company_id
    )
    return disc
