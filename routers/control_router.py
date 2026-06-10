"""
Control Router — Vehicle control commands, status, history.
Matches the exact DTO format the K-ARIS Android app expects.
"""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from database import get_db, ControlCommand, Vehicle
from auth import get_current_user
from datetime import datetime, timezone
import json

router = APIRouter(tags=["Controls"])


class ControlCommandRequest(BaseModel):
    cmd: str
    value: bool = None


# ── POST /api/app/vehicles/{vin}/control/ ────────────────────────────

@router.post("/api/app/vehicles/{vin}/control/")
async def send_control(
    vin: str,
    req: ControlCommandRequest,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    # Verify vehicle exists
    v_result = await db.execute(select(Vehicle).where(Vehicle.vin == vin))
    vehicle = v_result.scalar_one_or_none()
    if not vehicle:
        raise HTTPException(status_code=404, detail="Vehicle not found")

    now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S+00:00")

    # Store command
    cmd_record = ControlCommand(
        vin=vin, vcu_id=vehicle.vcu_id,
        command=req.cmd, value=req.value,
        status="EXECUTED", user=current_user.get("username", "testuser"),
        created_at=now, response_received_at=now,
        payload_json=json.dumps({"cmd": req.cmd, "value": req.value}),
    )
    db.add(cmd_record)
    await db.commit()
    await db.refresh(cmd_record)

    # Update simulator state immediately
    from simulator import get_simulator
    sim = get_simulator()
    sim.apply_control_command(req.cmd, req.value)

    return {
        "success": True,
        "message": f"Command '{req.cmd}' executed successfully",
        "data": {
            "command_id": str(cmd_record.id),
            "vin": vin,
            "vcu_id": vehicle.vcu_id,
            "command": req.cmd,
            "value": req.value,
            "status": "EXECUTED",
        },
    }


# ── GET /api/app/vehicles/{vin}/control/status/{command_id}/ ─────────

@router.get("/api/app/vehicles/{vin}/control/status/{command_id}/")
async def get_control_status(
    vin: str,
    command_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    cmd_id = int(command_id) if command_id.isdigit() else 0
    result = await db.execute(
        select(ControlCommand).where(ControlCommand.id == cmd_id)
    )
    cmd = result.scalar_one_or_none()
    if not cmd:
        raise HTTPException(status_code=404, detail="Command not found")

    return {
        "success": True,
        "command": {
            "id": str(cmd.id),
            "command": cmd.command,
            "status": cmd.status,
            "created_at": cmd.created_at,
            "response_received_at": cmd.response_received_at,
        },
    }


# ── GET /api/app/vehicles/{vin}/control/history/ ─────────────────────

@router.get("/api/app/vehicles/{vin}/control/history/")
async def get_control_history(
    vin: str,
    limit: int = 20,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    result = await db.execute(
        select(ControlCommand).where(ControlCommand.vin == vin)
        .order_by(ControlCommand.id.desc()).limit(limit)
    )
    commands = result.scalars().all()

    v_result = await db.execute(select(Vehicle).where(Vehicle.vin == vin))
    vehicle = v_result.scalar_one_or_none()

    return {
        "success": True,
        "vin": vin,
        "vcu_id": vehicle.vcu_id if vehicle else "",
        "total": len(commands),
        "commands": [
            {
                "id": c.id,
                "command": c.command,
                "status": c.status,
                "created_at": c.created_at,
                "response_received_at": c.response_received_at,
                "user": c.user,
                "payload": json.loads(c.payload_json) if c.payload_json else None,
                "response": json.loads(c.response_json) if c.response_json else None,
                "error_message": c.error_message,
            }
            for c in commands
        ],
    }
