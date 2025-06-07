import json
from datetime import datetime

from fastapi import APIRouter, Depends
from fastapi.responses import RedirectResponse
from sqlalchemy.orm import Session
from starlette.requests import Request

from app.config import settings
from app.core.session import get_db
from app.models.db_models import Token
from app.services.xero_service import get_access_token, get_connections

router = APIRouter()

@router.get("/auth/xero")
async def authorize_xero():
    auth_url = (
        f"https://login.xero.com/identity/connect/authorize?"
        f"client_id={settings.xero_client_id}&response_type=code&"
        f"redirect_uri={settings.xero_redirect_uri}&scope=accounting.transactions"
    )

    return RedirectResponse(auth_url)

@router.get("/auth/xero/callback")
async def xero_callback(request: Request, code: str, db: Session = Depends(get_db)):
    tokens = await get_access_token(code)
    connections = await get_connections(tokens["access_token"])
    # Store tokens and connections in session (or database for multi-user)
    request.session["access_token"] = tokens["access_token"]
    request.session["refresh_token"] = tokens["refresh_token"]
    request.session["tenants"] = connections
    obtained_at = datetime.utcnow() #.isoformat()

    existing = db.query(Token).first()

    if existing:
        existing.access_token = tokens["access_token"]
        existing.refresh_token = tokens["refresh_token"]
        existing.expires_at = tokens["expires_in"]
        existing.obtained_at = obtained_at
    else:
        token = Token(
            access_token=tokens["access_token"],
            refresh_token=tokens["refresh_token"],
            expires_at=tokens["expires_in"],
            obtained_at=obtained_at
        )
        db.add(token)

    db.commit()
    return RedirectResponse("/")