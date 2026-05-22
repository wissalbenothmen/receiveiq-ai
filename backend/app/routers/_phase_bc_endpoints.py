"""Phase A + B + C endpoint module for project_08_receiveiq_ai.

Side-loaded module — attaches decorators to the existing receipts.router so
no central route table edit is needed. MUST be imported before
`app.include_router(receipts.router, ...)` in main.py so the routes are
present at include time.
"""
from __future__ import annotations

import os
import tempfile
import uuid
from typing import Any, Dict, List

from fastapi import Depends, File, HTTPException, UploadFile
from fastapi.responses import Response
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import get_current_user
from app.database import get_db
from app.models import (
    ShipmentReceipt, ReceiptLineItem, PurchaseOrder, PurchaseOrderLine,
    DamageAssessment, ColdChainRecord, Discrepancy, User, VoiceReceivingInspection,
)
from app.routers.receipts import router
from app.services.receiving_brief_pdf_service import (
    render_receiving_brief_pdf, safe_pdf_filename,
)
from app.services.receiving_voice_analyzer import ReceivingVoiceAnalyzer
from app.services.whisper_service import WhisperService


_ALLOWED_AUDIO_EXT = {".wav", ".mp3", ".m4a", ".mp4", ".webm", ".ogg", ".flac"}


def _validate_audio_filename(filename: str) -> str:
    if not filename:
        raise HTTPException(status_code=400, detail="Missing filename")
    ext = os.path.splitext(filename)[1].lower()
    if ext not in _ALLOWED_AUDIO_EXT:
        raise HTTPException(
            status_code=415,
            detail=f"Unsupported audio type {ext!r}. Allowed: {sorted(_ALLOWED_AUDIO_EXT)}",
        )
    return ext


@router.post("/{receipt_id}/voice-inspection", status_code=201)
async def upload_voice_receiving_inspection(
    receipt_id: uuid.UUID,
    file: UploadFile = File(...),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    rec_q = await db.execute(
        select(ShipmentReceipt).where(
            ShipmentReceipt.id == receipt_id,
            ShipmentReceipt.company_id == current_user.company_id,
        )
    )
    receipt = rec_q.scalar_one_or_none()
    if not receipt:
        raise HTTPException(status_code=404, detail="Receipt not found")

    ext = _validate_audio_filename(file.filename or "")
    audio_bytes = await file.read()
    if not audio_bytes:
        raise HTTPException(status_code=400, detail="Empty audio file")

    with tempfile.NamedTemporaryFile(suffix=ext, delete=False) as tmp:
        tmp.write(audio_bytes)
        tmp_path = tmp.name
    try:
        result = await WhisperService().transcribe_audio(tmp_path)
    finally:
        try:
            os.unlink(tmp_path)
        except OSError:
            pass

    if "error" in result:
        raise HTTPException(status_code=502, detail=result["error"])

    transcript = result.get("transcript", "") or ""
    inspection = VoiceReceivingInspection(
        receipt_id=receipt_id,
        clerk_id=current_user.id,
        voice_file_url=f"blob://receiveiq-inspections/{file.filename}",
        voice_transcript=transcript,
        transcript_status="completed" if transcript else "failed",
        provider=result.get("provider"),
        model=result.get("model"),
    )
    db.add(inspection)
    await db.commit()
    await db.refresh(inspection)
    return {
        "id": str(inspection.id),
        "receipt_id": str(inspection.receipt_id),
        "transcript": inspection.voice_transcript,
        "provider": inspection.provider,
        "model": inspection.model,
    }


async def _gather_inspection_audit(receipt_id: uuid.UUID, db: AsyncSession, company_id: uuid.UUID):
    rec_q = await db.execute(
        select(ShipmentReceipt).where(
            ShipmentReceipt.id == receipt_id,
            ShipmentReceipt.company_id == company_id,
        )
    )
    receipt = rec_q.scalar_one_or_none()
    if not receipt:
        raise HTTPException(status_code=404, detail="Receipt not found")

    po = None
    if receipt.po_id:
        po_q = await db.execute(select(PurchaseOrder).where(PurchaseOrder.id == receipt.po_id))
        po = po_q.scalar_one_or_none()

    rl_q = await db.execute(
        select(ReceiptLineItem).where(ReceiptLineItem.receipt_id == receipt_id)
    )
    receipt_lines = rl_q.scalars().all()

    po_lines: List[PurchaseOrderLine] = []
    if receipt.po_id:
        pol_q = await db.execute(
            select(PurchaseOrderLine).where(PurchaseOrderLine.po_id == receipt.po_id)
        )
        po_lines = pol_q.scalars().all()

    da_q = await db.execute(
        select(DamageAssessment).where(DamageAssessment.shipment_id == receipt_id)
    )
    damage_rows = da_q.scalars().all()

    cc_q = await db.execute(
        select(ColdChainRecord).where(ColdChainRecord.receipt_id == receipt_id)
    )
    cold_rows = cc_q.scalars().all()

    disc_q = await db.execute(
        select(Discrepancy).where(Discrepancy.receipt_id == receipt_id)
    )
    discrepancies = disc_q.scalars().all()

    insp_q = await db.execute(
        select(VoiceReceivingInspection)
        .where(VoiceReceivingInspection.receipt_id == receipt_id)
        .order_by(VoiceReceivingInspection.created_at.desc())
    )
    inspection = insp_q.scalars().first()
    transcript = (inspection.voice_transcript if inspection else "") or ""

    receipt_dict: Dict[str, Any] = {
        "id": str(receipt.id),
        "receipt_number": receipt.receipt_number,
        "status": receipt.status.value if hasattr(receipt.status, "value") else str(receipt.status),
        "vendor_name": None,
        "carrier": receipt.bol_carrier,
    }
    po_dict: Dict[str, Any] = (
        {"id": str(po.id), "po_number": po.po_number, "vendor_name": None}
        if po else {"id": None, "po_number": None, "vendor_name": None}
    )

    receipt_line_dicts = [
        {
            "sku": rl.sku, "received_quantity": rl.received_quantity,
            "unit_of_measure": rl.unit_of_measure, "gtin": rl.gtin, "sscc": rl.sscc,
        }
        for rl in receipt_lines
    ]
    po_line_dicts = [
        {
            "sku": pl.sku, "quantity": pl.ordered_qty, "ordered_quantity": pl.ordered_qty,
            "gtin": pl.gtin, "uom": pl.uom,
        }
        for pl in po_lines
    ]
    damage_dicts = [
        {
            "damage_type": (
                da.damage_type.value if hasattr(da.damage_type, "value") else str(da.damage_type)
            ),
            "severity_score": da.severity_score,
            "recommended_action": (
                da.recommended_action.value
                if hasattr(da.recommended_action, "value")
                else str(da.recommended_action)
            ),
        }
        for da in damage_rows
    ]
    cold_dicts = [
        {
            "status": cc.status.value if hasattr(cc.status, "value") else str(cc.status),
            "min_recorded_temp": cc.min_recorded_temp,
            "max_recorded_temp": cc.max_recorded_temp,
        }
        for cc in cold_rows
    ]
    discrepancy_dicts = [
        {
            "id": str(d.id),
            "discrepancy_type": (
                d.discrepancy_type.value if hasattr(d.discrepancy_type, "value")
                else str(d.discrepancy_type)
            ),
        }
        for d in discrepancies
    ]

    analyzer = ReceivingVoiceAnalyzer()
    result = await analyzer.analyze(
        transcript,
        receipt_dict,
        receipt_line_dicts,
        po_line_dicts,
        damage_dicts,
        cold_dicts,
        discrepancy_dicts,
    )
    return receipt, receipt_dict, po_dict, transcript, result


@router.get("/{receipt_id}/voice-records")
async def list_receipt_voice_records(
    receipt_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Phase E — list persisted voice receiving-inspection transcripts for this receipt."""
    rec_q = await db.execute(
        select(ShipmentReceipt).where(
            ShipmentReceipt.id == receipt_id,
            ShipmentReceipt.company_id == current_user.company_id,
        )
    )
    if not rec_q.scalar_one_or_none():
        raise HTTPException(status_code=404, detail="Receipt not found")

    insp_q = await db.execute(
        select(VoiceReceivingInspection)
        .where(VoiceReceivingInspection.receipt_id == receipt_id)
        .order_by(VoiceReceivingInspection.created_at.desc())
    )
    records = insp_q.scalars().all()
    return [
        {
            "id": str(r.id),
            "voice_transcript": r.voice_transcript,
            "transcript_status": r.transcript_status,
            "provider": r.provider,
            "created_at": r.created_at.isoformat() if r.created_at else None,
        }
        for r in records
    ]


@router.post("/{receipt_id}/voice-audit")
async def voice_receiving_audit(
    receipt_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    _, receipt_dict, po_dict, transcript, result = await _gather_inspection_audit(
        receipt_id, db, current_user.company_id,
    )
    return {
        "status": "completed" if transcript else "no_transcript",
        "mode": result.get("mode"),
        "receipt_id": str(receipt_id),
        "transcript_excerpt": (transcript or "")[:500],
        "voice_signals": result.get("voice_signals", {}),
        "voice_quantities": result.get("voice_quantities", []),
        "voice_temperatures": result.get("voice_temperatures", []),
        "qty_drift": result.get("qty_drift"),
        "missing_damage_record": result.get("missing_damage_record"),
        "unrecorded_cold_chain_breach": result.get("unrecorded_cold_chain_breach"),
        "decision": result.get("decision"),
        "talking_points": result.get("talking_points", []),
    }


@router.get("/{receipt_id}/inspection-brief.pdf")
async def receiving_inspection_brief_pdf(
    receipt_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    _, receipt_dict, po_dict, transcript, result = await _gather_inspection_audit(
        receipt_id, db, current_user.company_id,
    )
    pdf_bytes = render_receiving_brief_pdf(
        receipt=receipt_dict,
        purchase_order=po_dict,
        transcript=transcript or None,
        voice_signals=result.get("voice_signals", {}),
        voice_quantities=result.get("voice_quantities", []),
        voice_temperatures=result.get("voice_temperatures", []),
        qty_drift=result.get("qty_drift"),
        missing_damage_record=result.get("missing_damage_record"),
        unrecorded_cold_chain_breach=result.get("unrecorded_cold_chain_breach"),
        decision=result.get("decision", "unspecified"),
        talking_points=result.get("talking_points", []),
        generated_by=getattr(current_user, "email", None) or str(current_user.id),
    )
    filename = safe_pdf_filename(str(receipt_id))
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
            "X-ReceiveIQ-Decision": str(result.get("decision", "unspecified")),
            "X-ReceiveIQ-Mode": result.get("mode", "unknown"),
            "X-ReceiveIQ-QtyDrift": "1" if result.get("qty_drift") else "0",
            "X-ReceiveIQ-ColdBreach": "1" if result.get("unrecorded_cold_chain_breach") else "0",
        },
    )
