import uuid

from fastapi import HTTPException, status
from passlib.context import CryptContext
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select

from app.models.db_models import Invitation, User, UserRole
from app.models.schemas import AcceptInviteRequest, InvitationCreateRequest
from app.tasks.email_tasks import send_invitation_email


async def create_invitation(
    invitation: InvitationCreateRequest,
    invited_by: uuid.UUID,
    db: AsyncSession,
    organization_id: uuid.UUID,
):
    result = await db.execute(select(Invitation).where(Invitation.email == invitation.email))
    existing = result.scalar_one_or_none()

    if existing:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="An invitation has already been sent to this email.",
        )

    token = str(uuid.uuid4())

    new_invite = Invitation(
        email=invitation.email,
        token=token,
        client_id=invitation.client_id,
        invited_by=invited_by,
        organization_id=organization_id,
    )

    db.add(new_invite)
    await db.commit()

    send_invitation_email.delay(invitation.email, token)

    return {"message": f"Invitation sent to {invitation.email}"}


async def accept_invitation(data: AcceptInviteRequest, db: AsyncSession):
    result = await db.execute(select(Invitation).where(Invitation.token == data.token))
    invite = result.scalar_one_or_none()

    if not invite or invite.used:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid or already used invitation token."
        )

    # Check if user already exists
    result = await db.execute(select(User).where(User.email == invite.email))
    existing_user = result.scalar_one_or_none()
    if existing_user:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail="A user with this email already exists."
        )

    # Create the user
    user = User(
        email=invite.email,
        hashed_password=hash_password(data.password),
        client_id=invite.client_id,
        organization_id=invite.organization_id,
        role=UserRole.CLIENT_USER,
    )

    db.add(user)
    invite.used = True
    await db.commit()

    return {"message": "Account created successfully. You can now log in."}


def hash_password(password: str) -> str:
    pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
    return pwd_context.hash(password)
