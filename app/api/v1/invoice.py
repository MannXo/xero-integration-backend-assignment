from typing import List

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import JSONResponse
from loguru import logger
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from sqlalchemy.orm import selectinload

from app.core.dependencies import get_current_user
from app.core.session import get_db
from app.models.db_models import InvoiceData, UploadedFile, User
from app.models.schemas import (FileProcessRequest, InvoiceCorrectionRequest,
                                InvoiceResponse)
from app.services.invoice_correction import apply_invoice_corrections
from app.tasks.invoice_tasks import process_invoices_task

router = APIRouter(tags=["Invoice"])


@router.post("/process")
async def process_invoices(
    payload: FileProcessRequest,
    current_user: User = Depends(get_current_user)):
    """Start background processing for uploaded invoice files."""
    process_invoices_task.delay(payload.file_ids, current_user.id)
    return JSONResponse(content={"status": "Processing started."})

@router.patch("/{invoice_id}/corrections")
async def correct_invoice(
    invoice_id: str,
    payload: InvoiceCorrectionRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Apply manual corrections to a processed invoice."""
    try:
        updated = await apply_invoice_corrections(db, invoice_id, payload.model_dump(exclude_unset=True))
        if not updated:
            return JSONResponse(content={"status": "No changes detected."})
        return JSONResponse(content={"status": "Invoice updated successfully."})
    except ValueError as error:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(error))
    except Exception as error:
        logger.error(f"Internal Server Error: {error}")
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Internal Server Error")

@router.get("/processed-invoices", response_model=List[InvoiceResponse])
async def get_invoices(current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    """Retrieve all processed invoices and their line items for the user."""
    result = await db.execute(
        select(InvoiceData)
        .join(UploadedFile)
        .where(UploadedFile.user_id == current_user.id, UploadedFile.status == "Processed")
        .options(selectinload(InvoiceData.items))
    )
    invoices = result.scalars().all()
    return invoices