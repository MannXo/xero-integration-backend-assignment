from fastapi import APIRouter, Depends, HTTPException
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.session import get_db
from app.models.schemas import RegisterResponse, LoginResponse
from app.services.auth import authenticate_user, create_user, generate_token

router = APIRouter(tags=["Auth"])


@router.post("/register-user", response_model=RegisterResponse)
async def register_user(form_data: OAuth2PasswordRequestForm = Depends(), db: AsyncSession = Depends(get_db)):
    """Register a new user with email and password."""
    user = await create_user(db, email=form_data.username, password=form_data.password)
    return RegisterResponse(msg="User created", user_id=user.id)


@router.post("/login", response_model=LoginResponse)
async def login(form_data: OAuth2PasswordRequestForm = Depends(), db: AsyncSession = Depends(get_db)):
    """Authenticate a user and return JWT access token."""
    user = await authenticate_user(db, form_data.username, form_data.password)
    if not user:
        raise HTTPException(status_code=401, detail="Invalid credentials")
    token = generate_token(user)

    return LoginResponse(
        access_token=token["access_token"],
        expires_at=token["expires_at"],
        token_type=token["token_type"],
    )
