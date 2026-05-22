from __future__ import annotations
import uuid
from typing import Optional
from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from pydantic import BaseModel, ConfigDict
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.auth import get_current_user
from app.database import get_db
from app.models.shipment_document import ShipmentDocument, DocumentType, DocumentStatus
from app.models.user import User
from app.services.ocr_service import extract_bill_of_lading, extract_packing_list, transcribe_voice_note
from app.services.audit_service import log_action

router = APIRouter(prefix="/documents", tags=["documents"])


class DocumentOut(BaseModel):
    id: uuid.UUID
    shipment_id: uuid.UUID
    document_type: DocumentType
    filename: str
    ocr_parsed: Optional[dict]
    ocr_confidence: Optional[float]
    low_confidence_fields: Optional[list]
    processing_status: DocumentStatus

    model_config = ConfigDict(from_attributes=True)
@router.post("", response_model=DocumentOut, status_code=201)
async def upload_document(
    shipment_id: uuid.UUID = Form(...),
    document_type: DocumentType = Form(...),
    file: UploadFile = File(...),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    content = await file.read()
    doc = ShipmentDocument(
        shipment_id=shipment_id,
        uploaded_by=current_user.id,
        document_type=document_type,
        filename=file.filename or "upload",
        file_size_bytes=len(content),
        processing_status=DocumentStatus.PROCESSING,
    )
    db.add(doc)
    await db.flush()

    try:
        if document_type == DocumentType.BILL_OF_LADING:
            extracted = await extract_bill_of_lading(content, file.filename or "")
        elif document_type == DocumentType.PACKING_LIST:
            extracted = await extract_packing_list(content, file.filename or "")
        else:
            extracted = {}

        doc.ocr_parsed = extracted
        doc.ocr_confidence = extracted.get("confidence")
        doc.low_confidence_fields = extracted.get("low_confidence_fields", [])
        doc.processing_status = (
            DocumentStatus.NEEDS_REVIEW
            if doc.low_confidence_fields
            else DocumentStatus.COMPLETED
        )
    except Exception as exc:
        doc.processing_status = DocumentStatus.FAILED
        doc.processing_error = str(exc)

    await log_action(db, "document_uploaded", "shipment_document", str(doc.id),
                     current_user.id, shipment_id, {"type": document_type.value})
    return doc


@router.post("/voice-transcribe")
async def transcribe_voice(
    audio: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
):
    content = await audio.read()
    text = await transcribe_voice_note(content, audio.filename or "audio.wav")
    return {"transcript": text}


@router.get("/shipment/{shipment_id}", response_model=list[DocumentOut])
async def list_documents(
    shipment_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    result = await db.execute(
        select(ShipmentDocument).where(ShipmentDocument.shipment_id == shipment_id)
        .order_by(ShipmentDocument.created_at.desc())
    )
    return result.scalars().all()
