import base64
import json
import os
from datetime import datetime, timedelta
from functools import wraps
from pathlib import Path
from typing import Dict

import httpx
import requests
from fastapi import HTTPException, Request
from loguru import logger
from sqlalchemy.orm import Session

from app.config import settings
from app.models.db_models import InvoiceData, Token


async def get_access_token(code: str):
    response = requests.post(
        "https://identity.xero.com/connect/token",
        data={
            "grant_type": "authorization_code",
            "client_id": settings.xero_client_id,
            "client_secret": settings.xero_client_secret,
            "code": code,
            "redirect_uri": settings.xero_redirect_uri
        }
    )
    response.raise_for_status()
    return response.json()

async def get_connections(access_token: str):
    response = requests.get(
        "https://api.xero.com/connections",
        headers={"Authorization": f"Bearer {access_token}"}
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
    #     response = await client.post(
    #         "https://identity.xero.com/connect/token",
    #         data={
    #             "grant_type": "refresh_token",
    #             "refresh_token": refresh_token,
    #             "client_id": settings.xero_client_id,
    #             "client_secret": settings.xero_client_secret,
    #         },
    #         headers={"Content-Type": "application/x-www-form-urlencoded"}
    #     )
        encoded_secret = get_encoded_secret(settings.xero_client_id, settings.xero_client_secret)
        payload = f'grant_type=refresh_token&client_id={settings.xero_client_id}&refresh_token={refresh_token}'
        headers = {
            'Authorization': f'Basic {encoded_secret}',
            'Content-Type': 'application/x-www-form-urlencoded'
            }
        response = await client.post(
            url="https://identity.xero.com/connect/token",
            data=payload,
            headers=headers
        )
        response.raise_for_status()
        logger.info(f"Refresh token response status: {response.status_code}")
        logger.info("[INFO] Succesfully refreshed token")
        return response.json()


def token_required():
    def decorator(func):
        @wraps(func)
        async def wrapper(*args, **kwargs):
            # Extract Request and DB session from args or kwargs
            # FastAPI passes them automatically if defined in endpoint signature
            request: Request = kwargs.get("request")
            db: Session = kwargs.get("db")

            if request is None or db is None:
                raise HTTPException(500, detail="Request or DB session not found in endpoint parameters")

            # Load token from DB - get latest token row
            token_obj = db.query(Token).order_by(Token.obtained_at.desc()).first()
            if not token_obj:
                raise HTTPException(401, detail="No access token found")

            obtained_at = token_obj.obtained_at
            expires_in = token_obj.expires_at
            expiry_time = obtained_at + timedelta(seconds=expires_in)

            if datetime.utcnow() >= expiry_time:
                logger.info("[INFO] Access token expired — refreshing")
                # Assume you have this function async and returns new token data dict
                new_data = await refresh_token(token_obj.refresh_token)
                access_token = new_data["access_token"]
                connections = await get_connections(access_token)
                # Update DB token row
                token_obj.access_token = new_data["access_token"]
                token_obj.refresh_token = new_data.get("refresh_token", token_obj.refresh_token)
                token_obj.expires_at = new_data["expires_in"]
                token_obj.obtained_at = datetime.utcnow()

                db.commit()

                # Update session with new tokens
                request.session["access_token"] = new_data["access_token"]
                request.session["refresh_token"] = new_data.get("refresh_token", token_obj.refresh_token)
                request.session["expires_in"] = new_data["expires_in"]
                request.session["tenants"] = connections

            else:
                # Tokens still valid
                access_token = token_obj.access_token
                request.session["access_token"] = token_obj.access_token
                request.session["refresh_token"] = token_obj.refresh_token
                request.session["expires_in"] = token_obj.expires_at


            # Pass the fresh access_token to the decorated function
            kwargs["access_token"] = access_token

            return await func(*args, **kwargs)
        return wrapper
    return decorator



def to_xero_invoice_from_db(invoice: InvoiceData) -> Dict:
    def format_date(date_str: str) -> str:
        try:
            return str(datetime.strptime(date_str, "%Y-%m-%d").date())
        except Exception:
            return ""

    xero_invoice = {
        "Invoices": [
            {
                "Type": "ACCREC",
                "InvoiceNumber": invoice.invoice_number,
                "Contact": {
                    "Name": invoice.vendor_name or "Unknown Vendor"
                },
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


async def create_invoice(invoice_data, xero_tenant_id, access_token):
    xero_invoice = to_xero_invoice_from_db(invoice_data)
    logger.info("invoice created")
    url = "https://api.xero.com/api.xro/2.0/Invoices"
    headers = {
        "Authorization": f"Bearer {access_token}",
        "Xero-tenant-id": xero_tenant_id,
        "Accept": "application/json",
        "Content-Type": "application/json"
    }

    response = requests.post(url, headers=headers, json=xero_invoice)
    logger.info(f"response from xero: {response.status_code}")
    return response.status_code, response.json()
