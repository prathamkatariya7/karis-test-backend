"""
Auth Router — POST /api/login/, /api/logout/, /api/token/refresh/, GET /api/user/profile/
Matches the exact DTO format the K-ARIS Android app expects.
"""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from database import get_db, User, RefreshToken
from auth import (
    verify_password, create_access_token, create_refresh_token,
    decode_token, get_current_user
)
from datetime import datetime, timezone

router = APIRouter(prefix="/api", tags=["Auth"])


# ── Request / Response DTOs ───────────────────────────────────────────

class LoginRequest(BaseModel):
    username: str
    password: str

class LogoutRequest(BaseModel):
    refresh: str

class TokenRefreshRequest(BaseModel):
    refresh: str


# ── POST /api/login/ ─────────────────────────────────────────────────

@router.post("/login/")
async def login(req: LoginRequest, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(User).where(User.username == req.username))
    user = result.scalar_one_or_none()

    if not user or not verify_password(req.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Invalid credentials")

    access = create_access_token(user.id, user.username)
    refresh = create_refresh_token(user.id, user.username)

    # Store refresh token
    db.add(RefreshToken(token=refresh, user_id=user.id))
    await db.commit()

    return {
        "success": True,
        "tokens": {"access": access, "refresh": refresh},
        "user": _user_profile(user),
        "message": "Login successful",
    }


# ── POST /api/logout/ ────────────────────────────────────────────────

@router.post("/logout/", status_code=200)
async def logout(req: LogoutRequest, db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(RefreshToken).where(RefreshToken.token == req.refresh)
    )
    token_obj = result.scalar_one_or_none()
    if token_obj:
        token_obj.revoked = True
        await db.commit()
    return {"success": True, "message": "Logged out"}


# ── POST /api/token/refresh/ ─────────────────────────────────────────

@router.post("/token/refresh/")
async def refresh_token(req: TokenRefreshRequest, db: AsyncSession = Depends(get_db)):
    payload = decode_token(req.refresh)
    if payload.get("type") != "refresh":
        raise HTTPException(status_code=401, detail="Invalid token type")

    # Check not revoked
    result = await db.execute(
        select(RefreshToken).where(
            RefreshToken.token == req.refresh,
            RefreshToken.revoked == False,
        )
    )
    if not result.scalar_one_or_none():
        raise HTTPException(status_code=401, detail="Token revoked")

    user_id = int(payload["sub"])
    username = payload["username"]
    new_access = create_access_token(user_id, username)

    return {"success": True, "access": new_access}


# ── GET /api/user/profile/ ───────────────────────────────────────────

@router.get("/user/profile/")
async def get_profile(
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    user_id = int(current_user["sub"])
    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    return {"success": True, "user": _user_profile(user)}


def _user_profile(user: User) -> dict:
    return {
        "id": user.id,
        "username": user.username,
        "email": user.email,
        "first_name": user.first_name,
        "last_name": user.last_name,
        "role": user.role,
        "role_display": user.role_display,
        "phone": user.phone,
        "vehicle_no": user.vehicle_no,
        "aadhar": user.aadhar,
        "address": user.address,
    }
