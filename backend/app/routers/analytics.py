from __future__ import annotations
from datetime import datetime, timezone, timedelta
from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from app.auth import get_current_user
from app.database import get_db
from app.models.shipment import Shipment, ShipmentStatus
from app.models.receiving_line import ReceivingLine, DiscrepancySeverity
from app.models.damage_assessment import DamageAssessment, DamageAction
from app.models.vendor import Vendor
from app.models.user import User
from app.models.shipment_receipt import ShipmentReceipt, ReceiptStatus
from app.models.discrepancy import Discrepancy, DiscrepancySeverity as DiscSeverity
from app.models.cold_chain import ColdChainRecord, ColdChainStatus

router = APIRouter(prefix="/analytics", tags=["analytics"])


@router.get("/dashboard")
async def dashboard(
    days: int = Query(default=30, ge=1, le=365),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    company_id = current_user.company_id
    since = datetime.now(timezone.utc) - timedelta(days=days)

    # Total receipts
    total_receipts = await db.scalar(
        select(func.count(ShipmentReceipt.id)).where(ShipmentReceipt.company_id == company_id)
    ) or 0

    # Discrepancy stats
    total_discrepancies = await db.scalar(
        select(func.count(Discrepancy.id))
        .join(ShipmentReceipt, Discrepancy.receipt_id == ShipmentReceipt.id)
        .where(ShipmentReceipt.company_id == company_id)
    ) or 0
    critical_discrepancies = await db.scalar(
        select(func.count(Discrepancy.id))
        .join(ShipmentReceipt, Discrepancy.receipt_id == ShipmentReceipt.id)
        .where(
            ShipmentReceipt.company_id == company_id,
            Discrepancy.severity == DiscSeverity.CRITICAL,
        )
    ) or 0
    # Discrepancy rate = receipts with at least one discrepancy / total receipts (capped at 100%)
    receipts_with_disc = await db.scalar(
        select(func.count(func.distinct(Discrepancy.receipt_id)))
        .join(ShipmentReceipt, Discrepancy.receipt_id == ShipmentReceipt.id)
        .where(ShipmentReceipt.company_id == company_id)
    ) or 0
    discrepancy_rate_pct = round(min((receipts_with_disc / total_receipts * 100), 100.0), 1) if total_receipts else 0.0

    # Damage rejection rate
    total_damage = await db.scalar(select(func.count(DamageAssessment.id))) or 0
    rejected_damage = await db.scalar(
        select(func.count(DamageAssessment.id)).where(DamageAssessment.recommended_action == DamageAction.REJECT)
    ) or 0
    damage_rejection_rate_pct = round((rejected_damage / total_damage * 100), 1) if total_damage else 0.0

    # Cold chain excursions
    cold_chain_excursions = await db.scalar(
        select(func.count(ColdChainRecord.id)).where(
            ColdChainRecord.company_id == company_id,
            ColdChainRecord.status == ColdChainStatus.EXCURSION,
        )
    ) or 0

    # Cross-dock candidates
    cross_dock_candidates = await db.scalar(
        select(func.count(ShipmentReceipt.id)).where(
            ShipmentReceipt.company_id == company_id,
            ShipmentReceipt.is_cross_dock_candidate == True,
        )
    ) or 0

    # Receipts by status
    status_rows = await db.execute(
        select(ShipmentReceipt.status, func.count(ShipmentReceipt.id))
        .where(ShipmentReceipt.company_id == company_id)
        .group_by(ShipmentReceipt.status)
    )
    receipts_by_status = {r[0].value: r[1] for r in status_rows}

    return {
        "total_receipts": total_receipts,
        "discrepancy_rate_pct": discrepancy_rate_pct,
        "critical_discrepancies": critical_discrepancies,
        "damage_rejection_rate_pct": damage_rejection_rate_pct,
        "cold_chain_excursions": cold_chain_excursions,
        "cross_dock_candidates": cross_dock_candidates,
        "receipts_by_status": receipts_by_status,
        "generated_at": datetime.now(timezone.utc).isoformat(),
    }


@router.get("/receiving-throughput")
async def receiving_throughput(
    days: int = Query(default=7, ge=1, le=90),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    company_id = current_user.company_id
    since = datetime.now(timezone.utc) - timedelta(days=days)

    rows = await db.execute(
        select(
            func.date(ShipmentReceipt.created_at).label("date"),
            func.count(ShipmentReceipt.id).label("count"),
        )
        .where(
            ShipmentReceipt.company_id == company_id,
            ShipmentReceipt.created_at >= since,
        )
        .group_by(func.date(ShipmentReceipt.created_at))
        .order_by(func.date(ShipmentReceipt.created_at))
    )
    return [{"date": str(r[0]), "count": r[1]} for r in rows]


@router.get("/shipments-summary")
async def shipments_summary(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Legacy shipments analytics — kept for backward compatibility."""
    company_id = current_user.company_id

    total_shipments = await db.scalar(
        select(func.count(Shipment.id)).where(Shipment.company_id == company_id)
    ) or 0
    in_progress = await db.scalar(
        select(func.count(Shipment.id)).where(
            Shipment.company_id == company_id,
            Shipment.status == ShipmentStatus.IN_PROGRESS
        )
    ) or 0
    quarantine = await db.scalar(
        select(func.count(Shipment.id)).where(
            Shipment.company_id == company_id,
            Shipment.status == ShipmentStatus.QUARANTINE
        )
    ) or 0
    completed = await db.scalar(
        select(func.count(Shipment.id)).where(
            Shipment.company_id == company_id,
            Shipment.status == ShipmentStatus.COMPLETED
        )
    ) or 0

    critical_discs = await db.scalar(
        select(func.count(ReceivingLine.id)).where(
            ReceivingLine.discrepancy_severity == DiscrepancySeverity.CRITICAL
        )
    ) or 0
    total_lines = await db.scalar(select(func.count(ReceivingLine.id))) or 0
    total_damage = await db.scalar(select(func.count(DamageAssessment.id))) or 0
    avg_damage_score = await db.scalar(select(func.avg(DamageAssessment.severity_score)))

    top_vendors_rows = await db.execute(
        select(Vendor.name, Vendor.compliance_score, Vendor.compliance_tier)
        .order_by(Vendor.compliance_score.asc()).limit(5)
    )
    low_performers = [{"name": r[0], "score": r[1], "tier": r[2]} for r in top_vendors_rows]

    status_rows = await db.execute(
        select(Shipment.status, func.count(Shipment.id))
        .where(Shipment.company_id == company_id)
        .group_by(Shipment.status)
    )
    status_distribution = [{"status": r[0].value, "count": r[1]} for r in status_rows]

    return {
        "shipments": {
            "total": total_shipments,
            "in_progress": in_progress,
            "quarantine": quarantine,
            "completed": completed,
            "status_distribution": status_distribution,
        },
        "discrepancies": {
            "total_lines": total_lines,
            "critical": critical_discs,
        },
        "damage": {
            "total_assessments": total_damage,
            "avg_severity_score": round(float(avg_damage_score or 0), 1),
        },
        "low_performing_vendors": low_performers,
    }
