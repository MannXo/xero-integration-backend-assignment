import datetime

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select

from app.core.dependencies import get_admin_user
from app.core.session import get_db
from app.models.db_models import Client, Invitation, Organization, UsageEventType, User, UserRole
from app.models.schemas import (
    AcceptInviteRequest,
    CreateUserRequest,
    LoginResponse,
    RegisterClientRequest,
    RegisterOrgRequest,
    RegisterResponse,
)
from app.services import invitation_service
from app.services.auth import authenticate_user, create_user, generate_token
from app.services.usage_logger import log_usage_event

router = APIRouter(tags=["Auth"])


@router.post("/register-user", response_model=RegisterResponse)
async def register_user(
    data: CreateUserRequest, db: AsyncSession = Depends(get_db), admin_user: User = Depends(get_admin_user)
):
    """Register a new user with email and password."""
    user: User = await create_user(
        db,
        email=data.email,
        password=data.password,
        organization_id=admin_user.organization_id,
        role=data.role,
    )

    return RegisterResponse(msg="User created", user_id=user.id)


@router.post("/register-org", response_model=RegisterResponse)
async def register_org(
    payload: RegisterOrgRequest,
    db: AsyncSession = Depends(get_db),
):
    """Create a new organization and an admin user."""
    org = Organization(name=payload.org_name)
    db.add(org)
    await db.flush()

    user: User = await create_user(
        db,
        email=payload.email,
        password=payload.password,
        organization_id=org.id,
        role=UserRole.ADMIN,
    )

    await db.commit()

    return RegisterResponse(msg="Organization and user created", user_id=user.id)


@router.post("/register-client")
async def register_client_company(
    payload: RegisterClientRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_admin_user),
):
    """Create a client company under the current user's organization."""

    client = Client(
        name=payload.name,
        organization_id=current_user.organization_id,
    )

    db.add(client)
    await db.commit()
    await db.refresh(client)

    return {"msg": "Client created", "client_id": client.id}


@router.post("/login", response_model=LoginResponse)
async def login(form_data: OAuth2PasswordRequestForm = Depends(), db: AsyncSession = Depends(get_db)):
    """Authenticate a user and return JWT access token."""
    user: User = await authenticate_user(db, form_data.username, form_data.password)
    if not user:
        raise HTTPException(status_code=401, detail="Invalid credentials")
    
    # Only admin users are required to verify their email before logging in.
    # This ensures that administrative privileges are only granted to verified users.
    if user.role== UserRole.ADMIN and not user.is_verified:
        raise HTTPException(status_code=403, detail="Email not verified.")
    token = generate_token(user)

    await log_usage_event(
        db=db,
        organization_id=user.organization_id,
        user_id=user.id,
        event_type=UsageEventType.LOGIN,
    )

    return LoginResponse(
        access_token=token["access_token"],
        expires_at=token["expires_at"],
        token_type=token["token_type"],
    )


@router.get("/invite/validate")
async def validate_invite_token(token: str = Query(...), db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Invitation).where(Invitation.token == token))
    invite = result.scalar_one_or_none()

    if not invite or invite.used:
        raise HTTPException(400, detail="Invalid or used invitation")

    client = await db.get(Client, invite.client_id)

    return {"email": invite.email, "client_name": client.name if client else "Unknown"}


@router.post("/accept-invite")
async def accept_invitation(data: AcceptInviteRequest, db: AsyncSession = Depends(get_db)):
    return await invitation_service.accept_invitation(data, db=db)


@router.get("/verify")
async def verify_email(token: str = Query(...), db: AsyncSession = Depends(get_db)):
    stmt = select(User).where(User.verification_token == token)
    result = await db.execute(stmt)
    user = result.scalar_one_or_none()

    if not user:
        raise HTTPException(status_code=400, detail="Invalid verification token.")

    if user.is_verified:
        return {"message": "Email already verified."}

    token_age = datetime.datetime.now(datetime.timezone.utc) - user.token_created_at
    if token_age.total_seconds() > 86400:
        raise HTTPException(status_code=400, detail="Token expired. Request a new one.")

    user.is_verified = True
    user.verification_token = None
    user.token_created_at = None

    await db.commit()
    return {"message": "Email verified successfully."}
