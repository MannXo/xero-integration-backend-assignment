from fastapi import APIRouter, Depends, HTTPException
from app.models.schemas import UsageResponse, UserProfileResponse

from app.core.dependencies import get_current_user
from app.core.session import get_db
from app.models.db_models import User
from sqlalchemy.ext.asyncio import AsyncSession

router = APIRouter(tags=["User"])


@router.get("/usage")
async def get_user_usage(
    current_user: User = Depends(get_current_user),
):
    """Return the user's current usage and plan limits."""
    if not current_user:
        raise HTTPException(status_code=401, detail="Unauthorized")

    return UsageResponse(
        email=current_user.email,
        subscription_plan=current_user.subscription_plan,
        monthly_usage=current_user.monthly_usage,
        usage_limit=current_user.usage_limit,
        usage_reset_at=current_user.usage_reset_at,
    )


@router.get("/me", response_model=UserProfileResponse)
async def get_current_user_info(
    current_user: User = Depends(get_current_user),
):
    """Return the authenticated user's profile info."""
    if not current_user:
        raise HTTPException(status_code=401, detail="Unauthorized")

    return UserProfileResponse(
        email=current_user.email,
        subscription_plan=current_user.subscription_plan,
        monthly_usage=current_user.monthly_usage,
        usage_limit=current_user.usage_limit,
        usage_reset_at=current_user.usage_reset_at,
        created_at=current_user.created_at,
    )
