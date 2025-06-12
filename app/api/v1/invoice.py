from fastapi import APIRouter
from fastapi.responses import JSONResponse

from app.models.schemas import FileProcessRequest
from app.tasks.invoice_tasks import process_invoices_task

router = APIRouter()


@router.post("/process")
async def process_invoices(payload: FileProcessRequest):
    process_invoices_task.delay(payload.file_ids)
    return JSONResponse(content={"status": "Processing started."})


