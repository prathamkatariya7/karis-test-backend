"""
Alert Router — Alerts CRUD + acknowledge
Matches the exact DTO format the K-ARIS Android app expects.
"""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from database import get_db, AlertRecord
from auth import get_current_user
from datetime import datetime, timezone

router = APIRouter(tags=["Alerts"])


# ── GET /api/app/vehicles/{vin}/alerts/ ──────────────────────────────

@router.get("/api/app/vehicles/{vin}/alerts/")
async def get_alerts(
    vin: str,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    result = await db.execute(
        select(AlertRecord).where(AlertRecord.vin == vin).order_by(AlertRecord.id.desc())
    )
    alerts = result.scalars().all()
    return {
        "success": True,
        "count": len(alerts),
        "alerts": [_alert_dto(a) for a in alerts],
    }


# ── GET /api/app/vehicles/{vin}/alerts/active/ ───────────────────────

@router.get("/api/app/vehicles/{vin}/alerts/active/")
async def get_active_alerts(
    vin: str,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    result = await db.execute(
        select(AlertRecord).where(
            AlertRecord.vin == vin, AlertRecord.status == "ACTIVE"
        ).order_by(AlertRecord.id.desc())
    )
    alerts = result.scalars().all()
    critical = sum(1 for a in alerts if a.severity == "CRITICAL")
    warning = sum(1 for a in alerts if a.severity == "WARNING")

    return {
        "success": True,
        "count": len(alerts),
        "critical_count": critical,
        "warning_count": warning,
        "alerts": [_alert_dto(a) for a in alerts],
    }


# ── POST /api/app/vehicles/{vin}/alerts/{alert_id}/acknowledge/ ──────

@router.post("/api/app/vehicles/{vin}/alerts/{alert_id}/acknowledge/")
async def acknowledge_alert(
    vin: str,
    alert_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    result = await db.execute(
        select(AlertRecord).where(AlertRecord.id == alert_id, AlertRecord.vin == vin)
    )
    alert = result.scalar_one_or_none()
    if not alert:
        raise HTTPException(status_code=404, detail="Alert not found")

    now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S+00:00")
    alert.status = "ACKNOWLEDGED"
    alert.acknowledged_at = now
    await db.commit()

    return {
        "success": True,
        "message": "Alert acknowledged successfully",
        "alert": {
            "id": alert.id,
            "status": alert.status,
            "acknowledged_at": now,
        },
    }


def _alert_dto(a: AlertRecord) -> dict:
    return {
        "id": a.id,
        "type": a.type,
        "alert_type": a.alert_type,
        "severity": a.severity,
        "status": a.status,
        "title": a.title,
        "message": a.message,
        "created_at": a.created_at,
        "acknowledged_at": a.acknowledged_at,
        "data": None,
        "vin": a.vin,
        "vcu_id": a.vcu_id,
    }
