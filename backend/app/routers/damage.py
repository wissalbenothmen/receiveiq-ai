from __future__ import annotations
import uuid
from datetime import datetime
from typing import Optional
from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from pydantic import BaseModel, ConfigDict
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.auth import get_current_user
from app.database import get_db
from app.models.damage_assessment import DamageAssessment, DamageType, DamageAction
from app.models.shipment import Shipment
from app.models.user import User
from app.services.damage_analyzer import analyze_damage_photos
from app.services.audit_service import log_action

router = APIRouter(prefix="/damage", tags=["damage"])


class DamageOut(BaseModel):
    id: uuid.UUID
    shipment_id: uuid.UUID
    damage_type: DamageType
    severity_score: float
    recommended_action: DamageAction
    gpt_reasoning: Optional[str]
    insurance_claim_eligible: str
    affected_skus: Optional[list] = None
    affected_qty: Optional[float] = None
    photo_urls: Optional[list] = None
    created_at: Optional[datetime] = None

    model_config = ConfigDict(from_attributes=True)


@router.get("", response_model=list[DamageOut])
async def list_all_damage_assessments(
    limit: int = 50,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """List all damage assessments for current user's company (recent first)."""
    result = await db.execute(
        select(DamageAssessment)
        .join(Shipment, Shipment.id == DamageAssessment.shipment_id)
        .where(Shipment.company_id == current_user.company_id)
        .order_by(DamageAssessment.created_at.desc())
        .limit(limit)
    )
    return result.scalars().all()
@router.post("", response_model=DamageOut, status_code=201)
async def assess_damage(
    shipment_id: uuid.UUID = Form(...),
    receiving_line_id: Optional[uuid.UUID] = Form(None),
    photos: list[UploadFile] = File(default=[]),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    photo_data_urls = []
    for photo in photos[:20]:
        content = await photo.read()
        import base64
        mime = photo.content_type or "image/jpeg"
        b64 = base64.b64encode(content).decode()
        photo_data_urls.append(f"data:{mime};base64,{b64}")

    result = await analyze_damage_photos(photo_data_urls)

    assessment = DamageAssessment(
        shipment_id=shipment_id,
        receiving_line_id=receiving_line_id,
        assessed_by=current_user.id,
        photo_urls=[f"photo_{i}" for i in range(len(photos))],
        damage_type=DamageType(result.get("damage_type", "none")),
        severity_score=float(result.get("severity_score", 0.0)),
        recommended_action=DamageAction(result.get("recommended_action", "accept")),
        gpt_reasoning=result.get("gpt_reasoning"),
        affected_skus=result.get("affected_skus"),
        affected_qty=result.get("estimated_affected_qty"),
        insurance_claim_eligible=result.get("insurance_claim_eligible", "false"),
    )
    db.add(assessment)
    await db.flush()
    await log_action(db, "damage_assessed", "damage_assessment", str(assessment.id),
                     current_user.id, shipment_id,
                     {"severity_score": assessment.severity_score, "action": assessment.recommended_action.value},
                     ai_reasoning=result.get("gpt_reasoning"))
    return assessment


@router.get("/shipment/{shipment_id}", response_model=list[DamageOut])
async def list_damage_assessments(
    shipment_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    result = await db.execute(
        select(DamageAssessment).where(DamageAssessment.shipment_id == shipment_id)
        .order_by(DamageAssessment.created_at.desc())
    )
    return result.scalars().all()
