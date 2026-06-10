"""
Admin Router — Control dashboard API for managing the simulator.
Provides endpoints for the frontend dashboard to control simulation.
"""
from fastapi import APIRouter, Depends, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel
from typing import Optional
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from database import get_db, AlertRecord, FaultRecord
from datetime import datetime, timezone
import json

router = APIRouter(prefix="/admin", tags=["Admin Dashboard"])
templates = Jinja2Templates(directory="templates")


class SimulatorUpdate(BaseModel):
    mode: Optional[str] = None         # parked, riding, charging, fault
    speed: Optional[int] = None
    soc: Optional[float] = None
    dte: Optional[int] = None
    drive_mode: Optional[int] = None   # 1=Drive, 2=Sports, 3=Boost, 4=Park
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    # Control states
    power: Optional[bool] = None
    headlights: Optional[bool] = None
    hazard: Optional[bool] = None
    lock: Optional[bool] = None
    seat_lock: Optional[bool] = None
    horn: Optional[bool] = None
    immobilizer: Optional[bool] = None
    charging_connected: Optional[bool] = None
    # Tyre
    front_tyre: Optional[int] = None
    rear_tyre: Optional[int] = None
    # Temps
    motor_temp: Optional[int] = None
    controller_temp: Optional[int] = None
    battery_temp: Optional[float] = None


class AlertInjection(BaseModel):
    alert_type: str       # e.g. "over_speed"
    severity: str = "WARNING"
    title: Optional[str] = None
    message: Optional[str] = None


class FaultInjection(BaseModel):
    code: str             # e.g. "HOCF"
    title: Optional[str] = None
    severity: str = "CRITICAL"
    category: str = "df1"
    description: Optional[str] = None


# ── Dashboard Page ────────────────────────────────────────────────────

@router.get("/", response_class=HTMLResponse)
async def dashboard_page(request: Request):
    return templates.TemplateResponse("dashboard.html", {"request": request})


# ── GET /admin/api/state ─────────────────────────────────────────────

@router.get("/api/state")
async def get_simulator_state():
    from simulator import get_simulator
    sim = get_simulator()
    return {
        "mode": sim.mode,
        "state": sim.state,
        "connected_clients": sim.connected_clients_count,
    }


# ── POST /admin/api/update ───────────────────────────────────────────

@router.post("/api/update")
async def update_simulator(update: SimulatorUpdate):
    from simulator import get_simulator
    sim = get_simulator()
    sim.apply_admin_update(update.model_dump(exclude_none=True))
    return {"success": True, "state": sim.state}


# ── POST /admin/api/alert ────────────────────────────────────────────

@router.post("/admin/api/alert")
async def inject_alert_duplicate(alert: AlertInjection, db: AsyncSession = Depends(get_db)):
    """Duplicate path fix — redirects to the correct handler."""
    return await inject_alert(alert, db)


@router.post("/api/alert")
async def inject_alert(alert: AlertInjection, db: AsyncSession = Depends(get_db)):
    from simulator import get_simulator
    import config

    # Default titles/messages for known types
    defaults = {
        "over_speed": ("Over Speeding Alert", "Vehicle speed exceeded 65 km/h. Please reduce speed."),
        "low_soc": ("Low Battery Alert", "Battery level dropped below 15%. Please charge."),
        "thermal_runaway": ("Thermal Runaway Alert", "Battery thermal event detected. Stop immediately."),
        "low_tyre_pressure": ("Low Tyre Pressure", "Tyre pressure below safe threshold."),
        "bms_fault": ("Battery Fault", "Battery Management System error detected."),
        "motor_fault": ("Motor Fault", "Motor error detected. Performance may be limited."),
        "controller_fault": ("Controller Fault", "Controller error detected. Stop safely."),
        "geofence_breach": ("Geofence Breach", "Vehicle has left the designated area."),
        "maintenance_due": ("Maintenance Due", "Scheduled maintenance is due."),
        "charging_complete": ("Charging Complete", "Vehicle charging is complete."),
    }
    default_title, default_msg = defaults.get(alert.alert_type, ("Alert", "Alert triggered"))
    title = alert.title or default_title
    message = alert.message or default_msg

    now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S+00:00")

    # Save to DB
    record = AlertRecord(
        vin=config.DEFAULT_VIN, vcu_id=config.DEFAULT_VCU_ID,
        type=alert.alert_type, alert_type=alert.alert_type,
        severity=alert.severity, status="ACTIVE",
        title=title, message=message, created_at=now,
    )
    db.add(record)
    await db.commit()
    await db.refresh(record)

    # Push via WebSocket
    sim = get_simulator()
    alert_data = {
        "id": record.id,
        "type": alert.alert_type,
        "alert_type": alert.alert_type,
        "severity": alert.severity,
        "status": "ACTIVE",
        "title": title,
        "message": message,
        "created_at": now,
        "acknowledged_at": None,
        "data": None,
        "vin": config.DEFAULT_VIN,
        "vcu_id": config.DEFAULT_VCU_ID,
    }
    await sim.push_alert(alert_data)

    return {"success": True, "alert": alert_data}


# ── POST /admin/api/fault ────────────────────────────────────────────

@router.post("/api/fault")
async def inject_fault(fault: FaultInjection, db: AsyncSession = Depends(get_db)):
    import config
    now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S+00:00")

    record = FaultRecord(
        vin=config.DEFAULT_VIN, time=now,
        code=fault.code, field=fault.code,
        title=fault.title or f"Fault: {fault.code}",
        severity=fault.severity, category=fault.category,
        description=fault.description or f"Motor fault {fault.code} detected",
        status="ACTIVE", created_at=now,
        active_faults_list=json.dumps([fault.code]),
    )
    db.add(record)
    await db.commit()

    return {"success": True, "fault_id": record.id}


# ── POST /admin/api/mode ─────────────────────────────────────────────

@router.post("/api/mode/{mode}")
async def set_mode(mode: str):
    from simulator import get_simulator
    sim = get_simulator()
    sim.set_mode(mode)
    return {"success": True, "mode": mode}
