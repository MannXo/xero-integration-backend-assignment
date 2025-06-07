from fastapi import APIRouter
from fastapi.responses import RedirectResponse
from starlette.requests import Request
from fastapi import BackgroundTasks

from app.services.invoice_processor import process_pending_invoices

router = APIRouter()


@router.post("/process")
async def process_invoices(request: Request, background_tasks: BackgroundTasks):
    background_tasks.add_task(process_pending_invoices)
    return RedirectResponse("/", status_code=303)


