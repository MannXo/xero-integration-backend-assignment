from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from fastapi import HTTPException
from datetime import timedelta

from app.models.db_models import User
from app.core.security import hash_password, verify_password, create_access_token
from app.config import settings

async def get_user_by_email(session: AsyncSession, email: str):
    result = await session.execute(select(User).where(User.email == email))
    return result.scalar_one_or_none()

async def authenticate_user(session: AsyncSession, email: str, password: str):
    user = await get_user_by_email(session, email)
    if not user or not verify_password(password, user.hashed_password):
        return None
    return user

async def create_user(session: AsyncSession, email: str, password: str):
    existing = await get_user_by_email(session, email)
    if existing:
        raise HTTPException(status_code=400, detail="Email already registered")
    user = User(
        email=email,
        hashed_password=hash_password(password)
    )
    session.add(user)
    await session.commit()
    await session.refresh(user)
    return user

def generate_tokens(user: User):
    data = {"sub": str(user.id), "email": user.email}
    access_token = create_access_token(data, expires_delta=timedelta(minutes=settings.access_token_expire_minutes))
    return {"access_token": access_token, "token_type": "bearer"}
