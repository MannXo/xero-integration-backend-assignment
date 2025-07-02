from fastapi import APIRouter, Depends

from app.core.dependencies import get_admin_user, get_current_user

from .admin import router as admin_router
from .auth import router as auth_router
from .file import router as file_router
from .invoice import router as process_router
from .user import router as user_router
from .xero import router as xero_router

api_router = APIRouter()

# Public routes
api_router.include_router(auth_router, prefix="/auth")
api_router.include_router(xero_router, prefix="/xero")

# Protected routes
api_router.include_router(file_router, prefix="/files", dependencies=[Depends(get_current_user)])

api_router.include_router(process_router, prefix="/invoice", dependencies=[Depends(get_current_user)])

api_router.include_router(user_router, prefix="/user", dependencies=[Depends(get_current_user)])

api_router.include_router(admin_router, prefix="/admin", dependencies=[Depends(get_admin_user)])
