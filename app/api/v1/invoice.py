from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import JSONResponse
from loguru import logger
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from sqlalchemy.orm import selectinload

from app.core.dependencies import get_current_user
from app.core.session import get_db
from app.models.db_models import InvoiceData, UploadedFile, User
from app.models.schemas import FileProcessRequest, InvoiceCorrectionRequest
from app.services.invoice_correction import apply_invoice_corrections
from app.tasks.invoice_tasks import process_invoices_task

router = APIRouter()


@router.post("/process")
async def process_invoices(
    payload: FileProcessRequest,
    db = Depends(get_db),
    current_user: User = Depends(get_current_user)):
    process_invoices_task.delay(payload.file_ids, current_user.id)
    return JSONResponse(content={"status": "Processing started."})

@router.patch("/{invoice_id}/corrections")
async def correct_invoice(
    invoice_id: str,
    payload: InvoiceCorrectionRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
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

@router.get("/processed-invoices")
async def get_invoices(current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(InvoiceData)
        .join(UploadedFile)
        .where(UploadedFile.user_id == current_user.id, UploadedFile.status == "Processed")
        .options(selectinload(InvoiceData.items))
    )
    invoices = result.scalars().all()
    return [
        {
            "id": str(inv.id),
            "invoice_number": inv.invoice_number,
            "date": inv.date.isoformat() if inv.date else None,
            "due_date": inv.due_date.isoformat() if inv.due_date else None,
            "total_amount": inv.total_amount,
            "currency": inv.currency,
            "vendor_name": inv.vendor_name,
            "customer_name": inv.customer_name,
            "vat_percentage": inv.vat_percentage,
            "vat_amount": inv.vat_amount,
            "total_category": inv.total_category,
            "items": [
                {
                    "id": str(item.id),
                    "description": item.description,
                    "quantity": item.quantity,
                    "unit_price": item.unit_price,
                    "line_total": item.line_total,
                    "line_vat": item.line_vat,
                    "category": item.category,
                    "tax_type": item.tax_type
                } for item in inv.items
            ]
        } for inv in invoices
    ]