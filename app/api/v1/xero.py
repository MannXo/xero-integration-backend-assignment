from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import RedirectResponse
from loguru import logger
from sqlalchemy.orm import Session
from starlette.requests import Request

from app.core.session import get_db
from app.models.db_models import InvoiceData, Token, UploadedFile
from app.services.xero_service import (create_invoice,
                                       token_required)

router = APIRouter()

@router.post("/xero/sync")
@token_required()
async def sync_invoices(request: Request, db: Session = Depends(get_db), access_token: str = None):
    if not request.session.get("tenants"):
        raise HTTPException(status_code=401, detail="Not authenticated")

    # User should select which tenant to sync
    xero_tenant_id = request.session["tenants"][0]["tenantId"]
    
    # Get valid access token from DB (assuming only one token stored, adjust if multiple)
    token_obj = db.query(Token).order_by(Token.obtained_at.desc()).first()
    if not token_obj or not token_obj.access_token:
        raise HTTPException(status_code=401, detail="No access token found")

    access_token = token_obj.access_token

    success, failed = 0, 0

    # Query all processed files from DB
    processed_files = db.query(UploadedFile).filter(UploadedFile.status == "Processed").all()

    success, failed = 0, 0
    for file in processed_files:
        try:
            # Get invoice data from DB for this file
            invoice = db.query(InvoiceData).filter(InvoiceData.uploaded_file_id == file.id).first()
            if not invoice:
                logger.error(f"No invoice data found for file: {file.filename}")
                failed += 1
                continue
            
            logger.info(f"Processing file {file.filename} to sync with Xero")

            status, resp = await create_invoice(invoice, xero_tenant_id, access_token)

            if 200 <= status < 300:
                success += 1
                logger.info(f"Successfully synced {file.filename}")
                file.status = "Published"
                db.commit()
            else:
                failed += 1
                logger.error(f"Failed to sync {file.filename}, status: {status}, response: {resp}")

        except Exception as e:
            logger.error(f"Exception syncing {file.filename}: {e}")
            db.rollback()
            failed += 1
    
    logger.error(f"Xero sync summary - Success: {success}, Failed: {failed}")
    return RedirectResponse("/", status_code=303)
