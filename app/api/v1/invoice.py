from typing import List
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import JSONResponse
from loguru import logger
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from sqlalchemy.orm import selectinload

from app.core.dependencies import get_current_user, validate_client_access
from app.core.session import get_db
from app.models.db_models import InvoiceData, InvoiceStatus, UploadedFile, User
from app.models.schemas import InvoiceCorrectionRequest, InvoiceResponse
from app.services.invoice_correction import apply_invoice_corrections

router = APIRouter(tags=["Invoice"])


@router.patch("/{invoice_id}/corrections")
async def correct_invoice(
    invoice_id: str,
    payload: InvoiceCorrectionRequest,
    client_id: UUID = Depends(validate_client_access),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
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


@router.get("/review-invoices", response_model=List[InvoiceResponse])
async def get_invoices(
    client_id: UUID = Depends(validate_client_access),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Retrieve all invoices with status ready and review and their line items for the user."""
    stmt = (
        select(InvoiceData)
        .join(UploadedFile, InvoiceData.uploaded_file_id == UploadedFile.id)
        .where(
            UploadedFile.status.in_([InvoiceStatus.READY, InvoiceStatus.REVIEW]),
            UploadedFile.client_id == client_id,
        )
        .options(selectinload(InvoiceData.items), selectinload(InvoiceData.uploaded_file))
    )
    result = await db.execute(stmt)
    invoices = result.scalars().unique().all()

    if not invoices:
        raise HTTPException(status_code=404, detail="No invoices ready for correction found")
    return invoices
