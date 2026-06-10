"""
Achievement Router — Badges/achievements endpoint.
Matches the exact DTO format the K-ARIS Android app expects.
"""
from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from database import get_db, BadgeRecord
from auth import get_current_user

router = APIRouter(tags=["Achievements"])


@router.get("/api/app/vehicles/{vin}/achievements/")
async def get_achievements(
    vin: str,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    result = await db.execute(
        select(BadgeRecord).order_by(BadgeRecord.badge_order)
    )
    badges = result.scalars().all()

    return {
        "success": True,
        "count": len(badges),
        "badges": [
            {
                "id": b.id,
                "name": b.name,
                "description": b.description,
                "category_name": b.category_name,
                "icon_res_id": b.icon_res_id,
                "is_unlocked": b.is_unlocked,
                "unlocked_at": b.unlocked_at,
                "progress": b.progress,
                "target_value": b.target_value,
                "current_value": b.current_value,
                "badge_order": b.badge_order,
            }
            for b in badges
        ],
    }
