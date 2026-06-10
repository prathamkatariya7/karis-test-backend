"""
Fault Router — Motor faults list, active, summary
Matches the exact DTO format the K-ARIS Android app expects.
"""
from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from database import get_db, FaultRecord
from auth import get_current_user
from datetime import datetime, timezone
import json

router = APIRouter(tags=["Faults"])


# ── GET /api/app/vehicles/{vin}/faults/ ──────────────────────────────

@router.get("/api/app/vehicles/{vin}/faults/")
async def get_faults(
    vin: str,
    limit: int = 50,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    result = await db.execute(
        select(FaultRecord).where(FaultRecord.vin == vin)
        .order_by(FaultRecord.id.desc()).limit(limit)
    )
    faults = result.scalars().all()
    return {
        "success": True,
        "vin": vin,
        "count": len(faults),
        "faults": [_fault_dto(f) for f in faults],
    }


# ── GET /api/app/vehicles/{vin}/faults/active/ ───────────────────────

@router.get("/api/app/vehicles/{vin}/faults/active/")
async def get_active_faults(
    vin: str,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    result = await db.execute(
        select(FaultRecord).where(
            FaultRecord.vin == vin, FaultRecord.status == "ACTIVE"
        )
    )
    faults = result.scalars().all()
    active_codes = [f.code for f in faults]

    return {
        "success": True,
        "vin": vin,
        "has_active_faults": len(active_codes) > 0,
        "active_faults": active_codes,
        "last_checked": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S+00:00"),
    }


# ── GET /api/app/vehicles/{vin}/faults/summary/ ─────────────────────

@router.get("/api/app/vehicles/{vin}/faults/summary/")
async def get_fault_summary(
    vin: str,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    result = await db.execute(
        select(FaultRecord).where(FaultRecord.vin == vin)
    )
    faults = result.scalars().all()

    critical = sum(1 for f in faults if f.severity == "CRITICAL")
    warning = sum(1 for f in faults if f.severity == "WARNING")
    info = sum(1 for f in faults if f.severity == "INFO")

    # Most common fault code
    code_counts = {}
    for f in faults:
        code_counts[f.code] = code_counts.get(f.code, 0) + 1
    most_common = max(code_counts, key=code_counts.get) if code_counts else None

    return {
        "success": True,
        "vin": vin,
        "total_faults_30d": len(faults),
        "critical_count": critical,
        "warning_count": warning,
        "info_count": info,
        "most_common": most_common,
        "last_fault": faults[0].created_at if faults else None,
    }


def _fault_dto(f: FaultRecord) -> dict:
    active_list = []
    if f.active_faults_list:
        try:
            active_list = json.loads(f.active_faults_list)
        except Exception:
            pass

    return {
        "id": f.id,
        "time": f.time,
        "code": f.code,
        "field": f.field,
        "title": f.title,
        "severity": f.severity,
        "category": f.category,
        "description": f.description,
        "status": f.status,
        "created_at": f.created_at,
        "resolved_at": f.resolved_at,
        "fault_codes": None,
        "active_faults": active_list,
        "details": None,
        "data": None,
    }
