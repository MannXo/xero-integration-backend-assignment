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
from app.models.schemas import InvoiceCorrectionRequest, InvoiceLineItemResponse, InvoiceResponse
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
    invoices: List[InvoiceData] = result.scalars().unique().all()

    if not invoices:
        raise HTTPException(status_code=404, detail="No invoices ready for correction found")

    response = []
    for inv in invoices:
        response.append(
            InvoiceResponse(
                id=inv.id,
                uploaded_file_id=inv.uploaded_file_id,
                invoice_number=inv.invoice_number,
                date=inv.date,
                due_date=inv.due_date,
                total_amount=inv.total_amount,
                currency=inv.currency,
                vendor_name=inv.vendor_name,
                customer_name=inv.customer_name,
                vat_percentage=inv.vat_percentage,
                vat_amount=inv.vat_amount,
                total_category=inv.total_category,
                status=inv.uploaded_file.status,
                items=[
                    InvoiceLineItemResponse(
                        id=item.id,
                        description=item.description,
                        quantity=item.quantity,
                        unit_price=item.unit_price,
                        line_total=item.line_total,
                        line_vat=item.line_vat,
                        category=item.category,
                    )
                    for item in inv.items
                ],
            )
        )

    return response


@router.get("/{file_id}", response_model=List[InvoiceResponse])
async def get_invoice_by_file_id(
    file_id: UUID,
    client_id: UUID = Depends(validate_client_access),
    db: AsyncSession = Depends(get_db),
):
    """Retrieve a single invoice by file ID for correction/review/publishing view."""
    stmt = (
        select(InvoiceData)
        .where(InvoiceData.uploaded_file_id == file_id)
        .options(selectinload(InvoiceData.items), selectinload(InvoiceData.uploaded_file))
    )

    result = await db.execute(stmt)
    invoice: InvoiceData = result.scalar_one_or_none()

    if not invoice:
        raise HTTPException(status_code=404, detail="Invoice not found")

    response = []
    response.append(
        InvoiceResponse(
            id=invoice.id,
            uploaded_file_id=invoice.uploaded_file_id,
            invoice_number=invoice.invoice_number,
            date=invoice.date,
            due_date=invoice.due_date,
            total_amount=invoice.total_amount,
            currency=invoice.currency,
            vendor_name=invoice.vendor_name,
            customer_name=invoice.customer_name,
            vat_percentage=invoice.vat_percentage,
            vat_amount=invoice.vat_amount,
            total_category=invoice.total_category,
            status=invoice.uploaded_file.status,
            items=[
                InvoiceLineItemResponse(
                    id=item.id,
                    description=item.description,
                    quantity=item.quantity,
                    unit_price=item.unit_price,
                    line_total=item.line_total,
                    line_vat=item.line_vat,
                    category=item.category,
                )
                for item in invoice.items
            ],
        )
    )

    return response
