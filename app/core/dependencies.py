from uuid import UUID

from fastapi import Depends, HTTPException, Request, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from sqlalchemy.orm import selectinload

from app.core.session import get_db
from app.models.db_models import User, UserRole
from app.services.auth import decode_token

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/v1/auth/login")


async def get_current_user(token: str = Depends(oauth2_scheme), db: AsyncSession = Depends(get_db)):
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Not authenticated",
        headers={"WWW-Authenticate": "Bearer"},
    )
    payload = decode_token(token)
    user_id: str = payload.get("sub")
    if user_id is None:
        raise credentials_exception

    result = await db.execute(select(User).where(User.id == user_id).options(selectinload(User.client)))
    user = result.scalar_one_or_none()
    if user is None:
        raise credentials_exception

    # Sanity check for client users
    if user.role == UserRole.CLIENT_USER and not user.client_id:
        raise HTTPException(status_code=400, detail="Client user missing client association.")

    return user


async def get_admin_user(current_user: User = Depends(get_current_user)):
    if current_user.role != UserRole.ADMIN:
        raise HTTPException(status_code=403, detail="Admin access required")
    return current_user


async def validate_client_access(
    request: Request,
    user: User = Depends(get_current_user),
) -> UUID:
    form = await request.form() if request.method in ["POST", "PUT"] else {}
    query = dict(request.query_params)
    client_id = form.get("client_id") or query.get("client_id")
    if not client_id:
        raise HTTPException(status_code=400, detail="client_id missing")

    try:
        client_id = UUID(client_id)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid client_id")

    if user.role == UserRole.CLIENT_USER and user.client_id != client_id:
        raise HTTPException(status_code=403, detail="Access denied")

    return client_id
