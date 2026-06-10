"""
Trip Router — Trips list + trip detail with route points.
Matches the exact DTO format the K-ARIS Android app expects.
"""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from database import get_db, TripRecord
from auth import get_current_user
import json

router = APIRouter(tags=["Trips"])


# ── GET /api/app/vehicles/{vin}/trips/ ───────────────────────────────

@router.get("/api/app/vehicles/{vin}/trips/")
async def get_trips(
    vin: str,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    result = await db.execute(
        select(TripRecord).where(TripRecord.vin == vin)
        .order_by(TripRecord.id.desc())
    )
    trips = result.scalars().all()
    return {
        "success": True,
        "count": len(trips),
        "trips": [_trip_dto(t) for t in trips],
    }


# ── GET /api/app/vehicles/{vin}/trips/{trip_id}/ ─────────────────────

@router.get("/api/app/vehicles/{vin}/trips/{trip_id}/")
async def get_trip_detail(
    vin: str,
    trip_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    result = await db.execute(
        select(TripRecord).where(TripRecord.id == trip_id, TripRecord.vin == vin)
    )
    trip = result.scalar_one_or_none()
    if not trip:
        raise HTTPException(status_code=404, detail="Trip not found")

    # Parse route JSON
    route = []
    if trip.route_json:
        try:
            route = json.loads(trip.route_json)
        except Exception:
            pass

    dto = _trip_dto(trip)
    # Add detail-specific fields
    dto["start_location"] = {
        "latitude": trip.start_lat or 0.0,
        "longitude": trip.start_lng or 0.0,
    }
    dto["end_location"] = {
        "latitude": trip.end_lat or 0.0,
        "longitude": trip.end_lng or 0.0,
    }
    dto["route"] = route

    return {"success": True, "trip": dto}


def _trip_dto(t: TripRecord) -> dict:
    return {
        "id": t.id,
        "vin": t.vin,
        "vcu_id": t.vcu_id,
        "user_id": t.user_id,
        "start_time": t.start_time,
        "end_time": t.end_time,
        "duration_seconds": t.duration_seconds,
        "distance_km": t.distance_km,
        "start_soc": t.start_soc,
        "end_soc": t.end_soc,
        "energy_consumed_wh": t.energy_consumed_wh,
        "max_speed_kmh": t.max_speed_kmh,
        "avg_speed_kmh": t.avg_speed_kmh,
        "eco_score": t.eco_score,
        "co2_saved_kg": t.co2_saved_kg,
        "efficiency_wh_km": t.efficiency_wh_km,
        "fuel_saved_litres": t.fuel_saved_litres,
        "money_saved_rupees": t.money_saved_rupees,
        "harsh_braking_count": t.harsh_braking_count,
        "rapid_acceleration_count": t.rapid_acceleration_count,
        "regen_wh_total": t.regen_wh_total,
        "extra_km_from_regen": t.extra_km_from_regen,
        "money_saved_inr": t.money_saved_inr,
    }
