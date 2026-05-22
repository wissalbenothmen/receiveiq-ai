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
from app.models.temperature_log import TemperatureLog
from app.models.cold_chain import ColdChainRecord, ColdChainStatus
from app.models.shipment import Shipment, ShipmentStatus
from app.models.user import User
from app.services.cold_chain_service import check_temperature_excursions, check_dwell_time, calculate_mkt
from app.services.audit_service import log_action
from app.config import get_settings

router = APIRouter(prefix="/cold-chain", tags=["cold_chain"])


class ColdChainRecordOut(BaseModel):
    id: uuid.UUID
    receipt_id: uuid.UUID
    logger_device_id: Optional[str]
    logger_type: Optional[str]
    min_recorded_temp: Optional[float]
    max_recorded_temp: Optional[float]
    mean_kinetic_temperature: Optional[float]
    required_min_temp: Optional[float]
    required_max_temp: Optional[float]
    status: ColdChainStatus
    dwell_minutes: Optional[float]
    max_dwell_minutes: Optional[float]
    excursion_details: Optional[dict] = None
    notes: Optional[str] = None
    created_at: Optional[datetime] = None

    model_config = ConfigDict(from_attributes=True)


@router.get("", response_model=list[ColdChainRecordOut])
async def list_all_cold_chain_records(
    limit: int = 50,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """List all cold-chain records for current user's company (recent first)."""
    result = await db.execute(
        select(ColdChainRecord)
        .where(ColdChainRecord.company_id == current_user.company_id)
        .order_by(ColdChainRecord.created_at.desc())
        .limit(limit)
    )
    return result.scalars().all()
settings = get_settings()


class TempReading(BaseModel):
    timestamp: str
    temp_c: float


class TemperatureLogCreate(BaseModel):
    shipment_id: uuid.UUID
    sku: Optional[str] = None
    logger_id: Optional[str] = None
    readings: list[TempReading]
    required_min_c: Optional[float] = None
    required_max_c: Optional[float] = None


class TempLogOut(BaseModel):
    id: uuid.UUID
    shipment_id: uuid.UUID
    sku: Optional[str]
    logger_id: Optional[str]
    min_temp_c: Optional[float]
    max_temp_c: Optional[float]
    mean_kinetic_temp_c: Optional[float]
    excursion_detected: str
    dwell_minutes: Optional[float]
    dwell_exceeded: str
    quarantine_applied: str

    model_config = ConfigDict(from_attributes=True)
@router.post("", response_model=TempLogOut, status_code=201)
async def log_temperature(
    body: TemperatureLogCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    ship_result = await db.execute(
        select(Shipment).where(Shipment.id == body.shipment_id, Shipment.company_id == current_user.company_id)
    )
    shipment = ship_result.scalar_one_or_none()
    if not shipment:
        raise HTTPException(status_code=404, detail="Shipment not found")

    readings_data = [r.model_dump() for r in body.readings]
    excursion_result = {}
    if body.required_min_c is not None and body.required_max_c is not None:
        excursion_result = check_temperature_excursions(readings_data, body.required_min_c, body.required_max_c)

    dwell_result = {}
    if shipment.arrived_at:
        dwell_result = check_dwell_time(
            shipment.arrived_at, shipment.unloaded_at, settings.MAX_DWELL_MINUTES
        )

    mkt = calculate_mkt(readings_data)
    quarantine = "true" if excursion_result.get("excursion_detected") == "true" else "false"

    log = TemperatureLog(
        shipment_id=body.shipment_id,
        sku=body.sku,
        logger_id=body.logger_id,
        readings=readings_data,
        min_temp_c=excursion_result.get("min_temp_c"),
        max_temp_c=excursion_result.get("max_temp_c"),
        mean_kinetic_temp_c=mkt,
        required_min_c=body.required_min_c,
        required_max_c=body.required_max_c,
        excursion_detected=excursion_result.get("excursion_detected", "false"),
        excursion_details=excursion_result.get("excursion_details"),
        dwell_minutes=dwell_result.get("dwell_minutes"),
        dwell_exceeded=dwell_result.get("dwell_exceeded", "false"),
        quarantine_applied=quarantine,
    )
    db.add(log)

    if quarantine == "true":
        shipment.status = ShipmentStatus.QUARANTINE

    await db.flush()
    await log_action(db, "temp_logged", "temperature_log", str(log.id),
                     current_user.id, body.shipment_id,
                     {"excursion": quarantine == "true", "mkt": mkt})
    return log


@router.get("/shipment/{shipment_id}", response_model=list[TempLogOut])
async def list_temp_logs(
    shipment_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    result = await db.execute(
        select(TemperatureLog).where(TemperatureLog.shipment_id == shipment_id)
        .order_by(TemperatureLog.recorded_at.desc())
    )
    return result.scalars().all()
