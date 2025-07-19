import datetime
from typing import List
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import RedirectResponse
from loguru import logger
from sqlalchemy import delete
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from sqlalchemy.orm import selectinload
from starlette.requests import Request

from app.config import settings
from app.core.dependencies import get_current_user, validate_client_access
from app.core.session import get_db
from app.models.db_models import (
    Client,
    ExpenseAccount,
    InvoiceData,
    InvoiceStatus,
    Tenant,
    Token,
    UploadedFile,
    UsageEventType,
    User,
)
from app.models.schemas import XeroAuthResponse
from app.services.usage_logger import log_usage_event
from app.services.xero_service import (
    create_invoice,
    get_access_token,
    get_connections,
    get_expense_accounts_from_xero,
)

router = APIRouter(tags=["Xero"])


@router.get("/auth", response_model=XeroAuthResponse)
async def authorize_xero(
    client_id: UUID = Depends(validate_client_access),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Generate the Xero authorization URL for the user to connect their account."""
    client = await db.get(Client, client_id)
    if not client:
        raise HTTPException(status_code=404, detail="Client not found")

    auth_url = (
        f"https://login.xero.com/identity/connect/authorize?"
        f"client_id={settings.xero_client_id}&response_type=code&"
        f"redirect_uri={settings.xero_redirect_uri}&scope=accounting.transactions offline_access&"
        f"state={client.id}"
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

    try:
        client_result = await db.execute(select(Client).where(Client.id == state))
        client = client_result.scalars().first()

        if not client:
            logger.error(f"Client not found for state: {state}")
            raise HTTPException(status_code=400, detail="Invalid client")

        tokens = await get_access_token(code)
        if "access_token" not in tokens:
            logger.error(f"No access_token in response from Xero: {tokens}")
            raise HTTPException(status_code=400, detail="Missing access token in response")

        if "refresh_token" not in tokens:
            logger.warning(
                f"Missing refresh_token for client {client.id} — may be reauthorization or limited scope"
            )

        connections = await get_connections(tokens["access_token"])
        obtained_at = datetime.datetime.now(datetime.timezone.utc)

        stmt = (
            select(Token).join(Tenant).where(Tenant.client_id == client.id).order_by(Token.obtained_at.desc())
        )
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
            existing_tenant_stmt = select(Tenant).where(Tenant.tenant_id == conn["tenantId"])
            result = await db.execute(existing_tenant_stmt)
            existing = result.scalars().first()

            if existing:
                # Update existing tenant with new token
                existing.token_id = token_to_use.id
                existing.tenant_type = conn["tenantType"]
                existing.tenant_name = conn["tenantName"]
            else:
                tenant = Tenant(
                    token_id=token_to_use.id,
                    client_id=client.id,
                    tenant_id=conn["tenantId"],
                    tenant_type=conn["tenantType"],
                    tenant_name=conn["tenantName"],
                )
                tenants_to_add.append(tenant)

        db.add_all(tenants_to_add)

        await db.commit()
        return RedirectResponse("/")
    except KeyError as key:
        logger.error(f"Missing expected key in token response: {key} — tokens: {tokens}")
        raise HTTPException(status_code=500, detail="Unexpected token structure from Xero")
    except Exception as error:
        logger.error(f"Error during Xero callback: {error}")
        await db.rollback()
        raise HTTPException(status_code=500, detail="Failed to process Xero callback")


@router.post("/sync")
async def sync_invoices(
    client_id: UUID = Depends(validate_client_access),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Manually trigger syncing of processed invoices to a connected Xero tenant."""
    logger.info(f"Received sync request for client: {client_id}")
    tenant_stmt = select(Tenant).where(Tenant.client_id == client_id)
    tenant_result = await db.execute(tenant_stmt)
    tenant = tenant_result.scalars().first()

    if not tenant:
        raise HTTPException(status_code=403, detail="Unauthorized tenant access")

    token_stmt = select(Token).where(Token.id == tenant.token_id).order_by(Token.obtained_at.desc())
    token_result = await db.execute(token_stmt)
    token = token_result.scalars().first()

    if not token:
        raise HTTPException(status_code=400, detail="Client is not connected to Xero")

    stmt = select(UploadedFile).where(
        UploadedFile.status == InvoiceStatus.READY, UploadedFile.client_id == client_id
    )
    result = await db.execute(stmt)
    processed_files = result.scalars().all()
    if not processed_files:
        logger.info("No processed files found for syncing")
        return RedirectResponse("/", status_code=303)
    logger.info(f"Found {len(processed_files)} processed files to sync")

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
            status_code, resp = await create_invoice(
                invoice, tenant.tenant_id, db=db, current_user=current_user, client_id=client_id
            )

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


@router.post("/{file_id}/publish")
async def publish_invoice_to_xero(
    file_id: UUID,
    client_id: UUID = Depends(validate_client_access),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Publish a single processed invoice to Xero."""
    try:
        uploaded_file = await db.get(UploadedFile, file_id)

        if not uploaded_file or uploaded_file.status != InvoiceStatus.READY:
            raise HTTPException(status_code=400, detail="Invoice not ready or doesn't exist")

        tenant_stmt = select(Tenant).where(Tenant.client_id == uploaded_file.client_id)
        tenant_result = await db.execute(tenant_stmt)
        tenant = tenant_result.scalars().first()

        if not tenant:
            raise HTTPException(status_code=403, detail="Unauthorized tenant access")

        token_stmt = select(Token).where(Token.id == tenant.token_id).order_by(Token.obtained_at.desc())
        token_result = await db.execute(token_stmt)
        token = token_result.scalars().first()

        if not token:
            raise HTTPException(status_code=400, detail="Client is not connected to Xero")

        invoice_stmt = (
            select(InvoiceData)
            .where(InvoiceData.uploaded_file_id == file_id)
            .options(selectinload(InvoiceData.items))
        )
        invoice_result = await db.execute(invoice_stmt)
        invoice = invoice_result.scalars().first()

        if not invoice:
            raise HTTPException(status_code=404, detail="No invoice data found for file")

        logger.info(f"Publishing invoice from file {uploaded_file.filename} to Xero")
        status_code, resp = await create_invoice(
            invoice, tenant.tenant_id, db=db, current_user=current_user, client_id=uploaded_file.client_id
        )

        if 200 <= status_code < 300:
            uploaded_file.status = InvoiceStatus.PUBLISHED
            await db.commit()
            return {"message": "Invoice published successfully"}
        elif status_code == 400:
            # Log the full Xero response
            logger.error(f"Xero validation error: {resp}")
            message = resp["Message"]
            if resp["ErrorNumber"] == 10:
                elements = resp["Elements"]
                validation_error = elements[0]["ValidationErrors"]
                message = validation_error[0]["Message"]
            # Show only the top-level message in the response
            raise HTTPException(status_code=422, detail=message)
        else:
            # Other errors
            logger.error(f"Failed to publish invoice: {resp}")
            raise HTTPException(status_code=status_code, detail="Failed to sync invoice with Xero")

    except HTTPException as http_error:
        raise http_error

    except Exception as error:
        logger.error(f"Error publishing invoice for file {file_id}: {error}")
        await db.rollback()
        raise HTTPException(status_code=500, detail="Internal server error")


@router.get("/status")
async def get_xero_connection_status(
    client_id: UUID = Depends(validate_client_access),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Check if the given client is connected to Xero."""
    stmt = select(Client).where(Client.id == client_id)
    result = await db.execute(stmt)
    client = result.scalars().first()

    if not client or client.organization_id != current_user.organization_id:
        raise HTTPException(status_code=403, detail="Unauthorized client access")

    tenant_stmt = (
        select(Tenant)
        .join(Token, Tenant.token_id == Token.id)
        .where(Tenant.client_id == client.id, Token.revoked == False)
        .order_by(Token.obtained_at.desc())
    )
    tenant_result = await db.execute(tenant_stmt)
    connected = bool(tenant_result.scalars().first())

    stmt = select(ExpenseAccount).where(ExpenseAccount.client_id == client_id)
    result = await db.execute(stmt)
    imported = bool(result.scalars().first())

    return {
        "connected": connected,
        "expense_accounts_imported": imported,
    }


@router.post("/import-expense-accounts", response_model=dict)
async def import_expense_accounts(
    client_id: UUID = Depends(validate_client_access),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Import expense accounts from Xero for the given client."""

    logger.info(f"Received Import Expense Accounts request for client: {client_id}")

    tenant_stmt = select(Tenant).where(Tenant.client_id == client_id)
    tenant_result = await db.execute(tenant_stmt)
    tenant: Tenant = tenant_result.scalars().first()

    if not tenant or not tenant.tenant_id:
        raise HTTPException(status_code=400, detail="Client not connected to Xero")
    accounts = await get_expense_accounts_from_xero(
        xero_tenant_id=tenant.tenant_id, db=db, client_id=client_id, current_user=current_user
    )

    if not accounts:
        raise HTTPException(status_code=404, detail="No expense accounts found in Xero")

    new_accounts = 0
    for acc in accounts:
        exists = await db.execute(
            select(ExpenseAccount).where(
                ExpenseAccount.client_id == client_id, ExpenseAccount.code == acc["code"]
            )
        )
        if exists.scalar_one_or_none():
            continue

        db.add(
            ExpenseAccount(
                code=acc["code"],
                name=acc["name"],
                description=acc["description"],
                status=acc["status"],
                xero_account_id=acc["xero_account_id"],
                tax_type=acc["tax_type"],
                client_id=client_id,
            )
        )
        new_accounts += 1

    await db.commit()
    return {"imported": new_accounts}


@router.delete("/expense-accounts")
async def delete_expense_accounts(
    client_id: UUID = Depends(validate_client_access),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Delete all expense accounts for the given client, except default accounts."""

    stmt = delete(ExpenseAccount).where(ExpenseAccount.client_id == client_id)
    await db.execute(stmt)
    await db.commit()
    logger.info(f"Deleted all expense accounts for client {client_id}")

    return {"detail": "Expense accounts deleted for client"}
