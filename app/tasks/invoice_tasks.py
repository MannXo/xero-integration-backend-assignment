import asyncio

from app.core.celery_worker import celery_app
from loguru import logger

from app.core.session import AsyncSessionLocal as async_session
from app.models.db_models import UploadedFile
from app.services.invoice_processor import process_selected_files
from app.services.minio_client import get_file_from_minio


@celery_app.task
def process_invoices_task(file_ids: list[int]):
    asyncio.run(_process_selected_files(file_ids))


async def _process_selected_files(file_ids: list[int]):
    async with async_session() as session:
        for file_id in file_ids:
            file: UploadedFile = await session.get(UploadedFile, file_id)
            if not file:
                logger.warning(f"File with id {file_id} not found.")
                continue

            try:
                content = await get_file_from_minio(file.minio_object_name)
                await process_selected_files(file, content, session)
            except Exception as e:
                logger.error(f"Failed to process file {file_id}: {e}")
