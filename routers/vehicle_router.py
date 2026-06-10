"""
Vehicle Router — All vehicle-related REST endpoints.
Matches the exact DTO format the K-ARIS Android app expects.
"""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
from database import get_db, Vehicle, VehicleSpecs, AlertRecord
from auth import get_current_user
import config

router = APIRouter(tags=["Vehicles"])


# ── GET /api/app/vehicles/ ───────────────────────────────────────────

@router.get("/api/app/vehicles/")
async def get_app_vehicles(
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    result = await db.execute(select(Vehicle))
    vehicles = result.scalars().all()
    return {
        "success": True,
        "count": len(vehicles),
        "vehicles": [
            {
                "vin": v.vin, "vcu_id": v.vcu_id, "model_name": v.model_name,
                "make": v.make, "model": v.model, "variant": v.variant,
                "colour": v.colour, "vehicle_no": v.vehicle_no,
                "is_active": v.is_active, "online": v.online,
                "last_seen": None, "battery_soc": 78.5, "odometer": 1523.4,
            }
            for v in vehicles
        ],
    }


# ── GET /api/rbac/vehicles/ ──────────────────────────────────────────

@router.get("/api/rbac/vehicles/")
async def get_rbac_vehicles(
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    result = await db.execute(select(Vehicle))
    vehicles = result.scalars().all()
    return {
        "success": True,
        "role": "owner",
        "role_display": "Vehicle Owner",
        "vehicle_count": len(vehicles),
        "vehicles": [
            {
                "vin": v.vin, "model_name": v.model_name,
                "make": v.make, "model": v.model, "variant": v.variant,
                "battery_type": v.battery_type,
                "service_due_date": v.service_due_date,
                "service_due_distance": v.service_due_distance,
            }
            for v in vehicles
        ],
    }


# ── GET /api/app/vehicles/{vin}/ ─────────────────────────────────────

@router.get("/api/app/vehicles/{vin}/")
async def get_vehicle_detail(
    vin: str,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    result = await db.execute(select(Vehicle).where(Vehicle.vin == vin))
    v = result.scalar_one_or_none()
    if not v:
        raise HTTPException(status_code=404, detail="Vehicle not found")

    # Count active alerts
    alert_count_result = await db.execute(
        select(func.count()).select_from(AlertRecord).where(
            AlertRecord.vin == vin, AlertRecord.status == "ACTIVE"
        )
    )
    active_alerts = alert_count_result.scalar() or 0

    return {
        "success": True,
        "vehicle": {
            "vin": v.vin, "vcu_id": v.vcu_id, "model_name": v.model_name,
            "make": v.make, "model": v.model, "variant": v.variant,
            "colour": v.colour, "vehicle_no": v.vehicle_no,
            "battery_type": v.battery_type,
            "manufacturing_date": v.manufacturing_date,
            "warranty_expiry_date": v.warranty_expiry_date,
            "is_active": v.is_active,
            "status": {
                "online": v.online,
                "firmware_version": "4.2.0",
                "last_seen": None,
            },
            "stats": {
                "odometer": 1523.4,
                "battery_soc": 78.5,
                "battery_health": 98,
            },
            "location": {
                "latitude": 18.5204,
                "longitude": 73.8567,
                "speed": 0.0,
                "updated_at": None,
            },
            "tyre_pressure": {
                "front": 30,
                "rear": 32,
                "updated_at": None,
            },
            "active_alerts_count": active_alerts,
        },
    }


# ── GET /api/app/vehicles/{vin}/info/ ────────────────────────────────

@router.get("/api/app/vehicles/{vin}/info/")
async def get_vehicle_info(
    vin: str,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    result = await db.execute(select(Vehicle).where(Vehicle.vin == vin))
    v = result.scalar_one_or_none()
    if not v:
        raise HTTPException(status_code=404, detail="Vehicle not found")

    return {
        "success": True,
        "vehicle": {
            "vin": v.vin, "vcu_id": v.vcu_id, "model_name": v.model_name,
            "model": v.model, "variant": v.variant, "colour": v.colour,
            "vehicle_no": v.vehicle_no,
            "manufacturing_date": v.manufacturing_date,
            "warranty_expiry_date": v.warranty_expiry_date,
            "service_status": v.service_status,
            "status": {"online": v.online, "firmware_version": "4.2.0", "last_seen": None},
            "stats": {"odometer": 1523.4, "battery_soc": 78.5, "battery_health": 98},
        },
    }


# ── GET /api/vehicle-static/complete/{vin}/ ──────────────────────────

@router.get("/api/vehicle-static/complete/{vin}/")
async def get_complete_vehicle(
    vin: str,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    v_result = await db.execute(select(Vehicle).where(Vehicle.vin == vin))
    v = v_result.scalar_one_or_none()
    if not v:
        raise HTTPException(status_code=404, detail="Vehicle not found")

    s_result = await db.execute(select(VehicleSpecs).where(VehicleSpecs.vin == vin))
    s = s_result.scalar_one_or_none()

    return {
        "success": True,
        "role": "owner",
        "role_display": "Vehicle Owner",
        "vin": vin,
        "data": {
            "vehicle_info": {
                "vin": v.vin, "vcu_id": v.vcu_id, "vehicle_no": v.vehicle_no,
                "model_name": v.model_name, "variant": v.variant,
                "colour": v.colour,
                "service_due_date": v.service_due_date,
                "service_due_distance": v.service_due_distance,
                "service_status": v.service_status,
                "is_service_due": v.is_service_due,
            },
            "vehicle_specs": {
                "vin": vin,
                "model_name": v.model_name,
                "motor_power": s.motor_power if s else 3000,
                "top_speed": s.top_speed if s else 65,
                "battery_capacity": s.battery_capacity if s else 3456,
                "range_km": s.range_km if s else 120,
                "seating_capacity": s.seating_capacity if s else 2,
                "charging_time_0_to_80": s.charging_time_0_to_80 if s else 3.5,
                "charging_time_0_to_100": s.charging_time_0_to_100 if s else 5.0,
                "fast_charging_supported": s.fast_charging_supported if s else False,
            },
            "vin": vin,
            "role": "owner",
        },
    }


# ── GET /api/app/vehicles/{vin}/live/ ────────────────────────────────

@router.get("/api/app/vehicles/{vin}/live/")
async def get_live_telemetry(
    vin: str,
    current_user: dict = Depends(get_current_user),
):
    # Import here to avoid circular deps
    from simulator import get_simulator
    sim = get_simulator()
    state = sim.get_telemetry_snapshot()

    return {
        "success": True,
        "latency_ms": 12.5,
        "vcu_id": config.DEFAULT_VCU_ID,
        "telemetry": state,
        "realtime": {
            "websocket_url": f"ws://localhost:{config.PORT}/ws/vehicle/{config.DEFAULT_VCU_ID}/",
            "recommended": True,
            "note": "Use WebSocket for real-time updates",
        },
    }
