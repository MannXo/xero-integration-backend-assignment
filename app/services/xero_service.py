import base64
import datetime
from functools import wraps
from typing import Dict
from uuid import UUID
from sqlalchemy.orm import selectinload

import httpx
import requests
from fastapi import HTTPException
from loguru import logger
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select

from app.config import settings
from app.models.db_models import InvoiceData, Tenant, Token, User


async def get_access_token(code: str):
    response = requests.post(
        "https://identity.xero.com/connect/token",
        data={
            "grant_type": "authorization_code",
            "client_id": settings.xero_client_id,
            "client_secret": settings.xero_client_secret,
            "code": code,
            "redirect_uri": settings.xero_redirect_uri,
        },
    )
    response.raise_for_status()
    return response.json()


async def get_connections(access_token: str):
    response = requests.get(
        "https://api.xero.com/connections", headers={"Authorization": f"Bearer {access_token}"}
    )
    response.raise_for_status()
    return response.json()


def get_encoded_secret(xero_client_id, xero_client_secret):
    credentials = f"{xero_client_id}:{xero_client_secret}"

    # Encode to Base64
    encoded_credentials = base64.b64encode(credentials.encode()).decode()

    return encoded_credentials


async def refresh_token(refresh_token: str):
    async with httpx.AsyncClient() as client:
        encoded_secret = get_encoded_secret(settings.xero_client_id, settings.xero_client_secret)
        payload = (
            f"grant_type=refresh_token&client_id={settings.xero_client_id}&refresh_token={refresh_token}"
        )
        headers = {
            "Authorization": f"Basic {encoded_secret}",
            "Content-Type": "application/x-www-form-urlencoded",
        }
        response = await client.post(
            url="https://identity.xero.com/connect/token", data=payload, headers=headers
        )
        response.raise_for_status()
        logger.info(f"Refresh token response status: {response.status_code}")
        logger.info("[INFO] Succesfully refreshed token")
        return response.json()


def token_required():
    def decorator(func):
        @wraps(func)
        async def wrapper(*args, **kwargs):
            db: AsyncSession = kwargs.get("db")
            current_user: User = kwargs.get("current_user")
            client_id: UUID = kwargs.get("client_id")

            if db is None or current_user is None or client_id is None:
                error_msg = f"Missing dependencies: db={db is None}, current_user={current_user is None}, client_id={client_id is None}"
                logger.error(error_msg)
                raise HTTPException(500, detail=error_msg)

            stmt = (
                select(Token)
                .join(Token.tenants)
                .join(Tenant.client)
                .options(selectinload(Token.tenants).selectinload(Tenant.client))
                .where(Tenant.client_id == client_id)
                .order_by(Token.obtained_at.desc())
            )

            result = await db.execute(stmt)
            token_obj = result.scalars().first()

            if not token_obj:
                raise HTTPException(401, detail="No Xero access token found for this client")

            now = datetime.datetime.now(datetime.timezone.utc)
            if now >= token_obj.expires_at:
                logger.info("[INFO] Access token expired — refreshing")
                new_data = await refresh_token(token_obj.refresh_token)

                token_obj.access_token = new_data["access_token"]
                token_obj.refresh_token = new_data.get("refresh_token", token_obj.refresh_token)
                token_obj.expires_at = now + datetime.timedelta(seconds=new_data["expires_in"])
                token_obj.obtained_at = now

                await db.commit()

            kwargs["access_token"] = token_obj.access_token
            return await func(*args, **kwargs)

        return wrapper

    return decorator


def to_xero_invoice_from_db(invoice: InvoiceData) -> Dict:
    def format_date(date_str: str) -> str:
        try:
            return str(datetime.datetime.strptime(date_str, "%Y-%m-%d").date())
        except Exception:
            return ""

    xero_invoice = {
        "Invoices": [
            {
                "Type": "ACCREC",
                "InvoiceNumber": invoice.invoice_number,
                "Contact": {"Name": invoice.vendor_name or "Unknown Vendor"},
                "LineItems": [],
                "Date": format_date(invoice.date or ""),
                "DueDate": format_date(invoice.due_date or ""),
                "CurrencyCode": invoice.currency or "GBP",
                "Status": "DRAFT",
                "Reference": invoice.customer_name or "N/A",
                "LineAmountTypes": "Exclusive",
                "SubTotal": float(invoice.total_amount or 0) - float(invoice.vat_amount or 0),
                "TotalTax": float(invoice.vat_amount or 0),
                "Total": float(invoice.total_amount or 0),
            }
        ]
    }

    for item in invoice.items:
        xero_item = {
            "Description": item.description or "No Description",
            "Quantity": float(item.quantity or 0),
            "UnitAmount": float(item.unit_price or 0),
            "AccountCode": (item.category.split(" - ")[0] or ""),
            "TaxAmount": float(item.line_vat or 0),
        }
        xero_invoice["Invoices"][0]["LineItems"].append(xero_item)

    return xero_invoice


@token_required()
async def create_invoice(invoice_data, xero_tenant_id, access_token, db, current_user, client_id):
    xero_invoice = to_xero_invoice_from_db(invoice_data)
    logger.info("invoice ready")
    url = "https://api.xero.com/api.xro/2.0/Invoices"
    headers = {
        "Authorization": f"Bearer {access_token}",
        "Xero-tenant-id": xero_tenant_id,
        "Accept": "application/json",
        "Content-Type": "application/json",
    }

    response = requests.post(url, headers=headers, json=xero_invoice)
    logger.info(f"response from xero: {response.status_code}")
    if response.status_code == 401:
        if "invalid_grant" in response.text or "Unauthorized" in response.text:
            logger.warning("[XERO] Access token revoked by user")
            raise HTTPException(401, detail="XERO_AUTH_REVOKED")
    return response.status_code, response.json()


@token_required()
async def get_expense_accounts_from_xero(xero_tenant_id, access_token, db, current_user, client_id):
    url = "https://api.xero.com/api.xro/2.0/Accounts?where=Type%3D%3D%22EXPENSE%22"
    headers = {
        "Authorization": f"Bearer {access_token}",
        "Xero-tenant-id": xero_tenant_id,
        "Accept": "application/json",
        "Content-Type": "application/json",
    }

    response = requests.get(url, headers=headers)
    logger.info(f"[XERO] Accounts response: {response.status_code}")

    if response.status_code == 401:
        if "invalid_grant" in response.text or "Unauthorized" in response.text:
            logger.warning("[XERO] Access token revoked by user")
            raise HTTPException(status_code=401, detail="XERO_AUTH_REVOKED")

    if not response.ok:
        logger.error(f"[XERO] Failed to fetch accounts: {response.text}")
        raise HTTPException(status_code=500, detail="Failed to fetch accounts from Xero")

    data: Dict = response.json()
    accounts = data.get("Accounts", [])

    expense_accounts = [
        {
            "code": acc["Code"],
            "name": acc["Name"],
            "description": acc["Description"],
            "status": acc["Status"],
            "xero_account_id": acc["AccountID"],
            "tax_type": acc["TaxType"],
        }
        for acc in accounts
        if acc.get("Description")
    ]

    logger.info(f"[XERO] Fetched {len(expense_accounts)} expense accounts")
    return expense_accounts
