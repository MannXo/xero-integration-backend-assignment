from typing import List
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from sqlalchemy.orm import selectinload

from app.core.dependencies import get_admin_user, get_current_user
from app.core.session import get_db
from app.models.db_models import Client, User, UserRole
from app.models.schemas import InvitationCreateRequest, UsageResponse, UserProfileResponse
from app.services import invitation_service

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
        organization_id=current_user.organization_id,
        role=current_user.role,
        client_id=current_user.client_id if current_user.client_id else None,
        client_name=current_user.client.name if current_user.client else None,
        created_at=current_user.created_at,
    )


@router.get("/org/users", response_model=List[UserProfileResponse])
async def list_org_users(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    if current_user.role not in [UserRole.ADMIN, UserRole.MEMBER]:
        raise HTTPException(status_code=403, detail="Access denied")

    stmt = (
        select(User)
        .where(User.organization_id == current_user.organization_id)
        .options(selectinload(User.client))
    )
    result = await db.execute(stmt)
    users = result.scalars().all()

    return [
        UserProfileResponse(
            email=user.email,
            subscription_plan=user.subscription_plan,
            monthly_usage=user.monthly_usage,
            organization_id=user.organization_id,
            role=user.role,
            client_id=user.client_id if user.client_id else None,
            client_name=user.client.name if user.client else None,
            created_at=user.created_at,
        )
        for user in users
    ]


@router.get("/client/{client_id}/users", response_model=List[UserProfileResponse])
async def list_client_users(
    client_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    # Only org admins can access this
    if current_user.role not in [UserRole.ADMIN, UserRole.MEMBER]:
        raise HTTPException(status_code=403, detail="Access denied")

    client_stmt = select(Client).where(Client.id == client_id)
    client_result = await db.execute(client_stmt)
    client = client_result.scalar_one_or_none()
    if not client:
        raise HTTPException(status_code=404, detail="Client not found")
    if client.organization_id != current_user.organization_id:
        raise HTTPException(status_code=403, detail="Access denied")

    stmt = select(User).where(User.client_id == client_id)
    result = await db.execute(stmt)
    users = result.scalars().all()

    return [
        UserProfileResponse(
            email=user.email,
            subscription_plan=user.subscription_plan,
            monthly_usage=user.monthly_usage,
            organization_id=user.organization_id,
            role=user.role,
            client_id=user.client_id,
            client_name=client.name,
            created_at=user.created_at,
        )
        for user in users
    ]


@router.post("/invite")
async def invite_user(
    invitation: InvitationCreateRequest,
    db: AsyncSession = Depends(get_db),
    admin_user: User = Depends(get_admin_user),
):
    result = await invitation_service.create_invitation(
        invitation, invited_by=admin_user.id, db=db, organization_id=admin_user.organization_id
    )
    return result
