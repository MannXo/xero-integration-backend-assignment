import datetime
from typing import List

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import RedirectResponse
from loguru import logger
from sqlalchemy import delete
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from sqlalchemy.orm import selectinload
from starlette.requests import Request

from app.config import settings
from app.core.dependencies import get_current_user
from app.core.session import get_db
from app.models.db_models import InvoiceData, InvoiceStatus, Tenant, Token, UploadedFile, UsageEventType, User
from app.models.schemas import SyncRequest, TenantResponse, XeroAuthResponse
from app.services.usage_logger import log_usage_event
from app.services.xero_service import create_invoice, get_access_token, get_connections

router = APIRouter(tags=["Xero"])


@router.get("/auth", response_model=XeroAuthResponse)
async def authorize_xero(current_user: User = Depends(get_current_user)):
    """Generate the Xero authorization URL for the user to connect their account."""
    auth_url = (
        f"https://login.xero.com/identity/connect/authorize?"
        f"client_id={settings.xero_client_id}&response_type=code&"
        f"redirect_uri={settings.xero_redirect_uri}&scope=accounting.transactions&"
        f"state={current_user.id}"
    )

    return {"auth_url": auth_url}


@router.get("/auth/callback")
async def xero_callback(
    request: Request,
    code: str,
    state: str,
    db: AsyncSession = Depends(get_db),
):
    """Handle OAuth2 callback from Xero and store tenant tokens."""
    user_result = await db.execute(select(User).where(User.id == state))
    current_user = user_result.scalars().first()

    if not current_user:
        raise HTTPException(status_code=400, detail="Invalid user")

    tokens = await get_access_token(code)
    connections = await get_connections(tokens["access_token"])
    obtained_at = datetime.datetime.now(datetime.timezone.utc)

    stmt = select(Token).where(Token.user_id == current_user.id).order_by(Token.obtained_at.desc())
    result = await db.execute(stmt)
    existing_token = result.scalars().first()

    if existing_token:
        existing_token.access_token = tokens["access_token"]
        existing_token.refresh_token = tokens["refresh_token"]
        existing_token.expires_at = obtained_at + datetime.timedelta(seconds=tokens["expires_in"])
        existing_token.obtained_at = obtained_at
        existing_token.revoked = False

        await db.execute(delete(Tenant).where(Tenant.token_id == existing_token.id))
        token_to_use = existing_token

    else:
        token_to_use = Token(
            user_id=current_user.id,
            access_token=tokens["access_token"],
            refresh_token=tokens["refresh_token"],
            expires_at=obtained_at + datetime.timedelta(seconds=tokens["expires_in"]),
            obtained_at=obtained_at,
            revoked=False,
        )
        db.add(token_to_use)
        await db.flush()

    tenants_to_add = []
    for conn in connections:
        tenant = Tenant(
            token_id=token_to_use.id,
            tenant_id=conn["tenantId"],
            tenant_type=conn["tenantType"],
            tenant_name=conn["tenantName"],
        )
        tenants_to_add.append(tenant)

    db.add_all(tenants_to_add)

    await db.commit()
    return RedirectResponse("/")


@router.post("/sync")
async def sync_invoices(
    sync_request: SyncRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Manually trigger syncing of processed invoices to a connected Xero tenant."""
    logger.info(f"Received sync request: {sync_request.dict()}")
    tenant_id = sync_request.tenant_id
    stmt = (
        select(Tenant)
        .join(Token)
        .where(Tenant.tenant_id == tenant_id, Token.user_id == current_user.id, Token.id == Tenant.token_id)
    )
    result = await db.execute(stmt)
    tenant = result.scalars().first()

    if not tenant:
        raise HTTPException(status_code=401, detail="Invalid or unauthorized tenant ID")

    stmt = select(UploadedFile).where(
        UploadedFile.status == "Processed", UploadedFile.user_id == current_user.id
    )
    result = await db.execute(stmt)
    processed_files = result.scalars().all()
    processed_files_data = [{"id": f.id, "filename": f.filename} for f in processed_files]
    success, failed = 0, 0

    for file in processed_files_data:
        file_id = file["id"]
        filename = file["filename"]
        try:
            stmt = (
                select(InvoiceData)
                .where(InvoiceData.uploaded_file_id == file_id)
                .options(selectinload(InvoiceData.items))
            )
            result = await db.execute(stmt)
            invoice = result.scalars().first()

            if not invoice:
                logger.error(f"No invoice data found for file: {filename}")
                failed += 1
                continue

            logger.info(f"Processing file {filename} to sync with Xero")
            status_code, resp = await create_invoice(invoice, tenant_id, db=db, current_user=current_user)

            if 200 <= status_code < 300:
                file_stmt = select(UploadedFile).where(UploadedFile.id == file_id)
                file_result = await db.execute(file_stmt)
                file_obj = file_result.scalars().first()
                file_obj.status = InvoiceStatus.PUBLISHED
                await db.commit()
                logger.info(f"Successfully synced {filename}")
                success += 1
            else:
                logger.error(f"Failed to sync {filename}, status: {status_code}, response: {resp}")
                failed += 1

        except Exception as e:
            logger.error(f"Exception syncing {filename}: {e}")
            await db.rollback()
            failed += 1

    await log_usage_event(
        db=db,
        organization_id=current_user.organization_id,
        user_id=current_user.id,
        event_type=UsageEventType.XERO_SYNC,
    )

    logger.info(f"Xero sync summary - Success: {success}, Failed: {failed}")
    return RedirectResponse("/", status_code=303)


@router.get("/tenants", response_model=List[TenantResponse])
async def get_user_tenants(
    db: AsyncSession = Depends(get_db), current_user: User = Depends(get_current_user)
):
    tokens_result = await db.execute(
        select(Token).where(Token.user_id == current_user.id, Token.revoked == False)
    )
    tokens = tokens_result.scalars().all()

    if not tokens:
        return []

    tenants_result = await db.execute(select(Tenant).where(Tenant.token_id.in_([t.id for t in tokens])))
    tenants = tenants_result.scalars().all()

    return [{"tenant_id": str(t.tenant_id), "tenant_name": t.tenant_name} for t in tenants]
