import datetime
import secrets
from uuid import UUID

from fastapi import HTTPException, status
from jose import JWTError, jwt
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select

from app.config import settings
from app.core.security import create_access_token, hash_password, verify_password
from app.models.db_models import User, UserRole
from app.tasks.email_tasks import send_verification_email


async def get_user_by_email(session: AsyncSession, email: str):
    result = await session.execute(select(User).where(User.email == email))
    return result.scalar_one_or_none()


async def authenticate_user(session: AsyncSession, email: str, password: str):
    user = await get_user_by_email(session, email)
    if not user or not verify_password(password, user.hashed_password):
        return None
    return user


async def create_user(
    session: AsyncSession, email: str, password: str, organization_id: UUID, role: UserRole = UserRole.MEMBER
):
    existing = await get_user_by_email(session, email)
    if existing:
        raise HTTPException(status_code=400, detail="Email already registered")
    verification_token = secrets.token_urlsafe(32)
    user = User(
        email=email,
        hashed_password=hash_password(password),
        organization_id=organization_id,
        role=role,
        is_verified=False,
        verification_token=verification_token,
        token_created_at=datetime.datetime.now(datetime.timezone.utc),
    )
    session.add(user)
    send_verification_email.delay(user.email, verification_token)
    await session.commit()
    await session.refresh(user)

    return user


def decode_token(token: str):
    try:
        payload = jwt.decode(token, settings.secret_key, algorithms=[settings.algorithm])
        return payload
    except JWTError:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token")


def generate_token(user: User):
    data = {"sub": str(user.id), "email": user.email}
    expires_delta = datetime.timedelta(minutes=settings.access_token_expire_minutes)
    expires_at = datetime.datetime.now(datetime.timezone.utc) + expires_delta

    access_token = create_access_token(data, expires_delta=expires_delta)
    return {
        "access_token": access_token,
        "token_type": "bearer",
        "expires_at": expires_at.isoformat(),
    }
