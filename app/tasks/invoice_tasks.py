import asyncio
from importlib.resources import files
from uuid import UUID

from sqlalchemy.future import select
from app.core.celery_worker import celery_app
from celery import shared_task
from loguru import logger

from app.core.session import AsyncSessionLocal as async_session
from app.models.db_models import InvoiceStatus, UploadedFile, UsageEventType, User
from app.services.invoice_processor import process_selected_files
from app.services.usage import enforce_organization_usage_limit
from app.services.usage_logger import log_usage_event


@shared_task(name="process_invoices_task")
def process_invoices_task(file_ids: list[str], user_id: str):
    try:
        loop = asyncio.get_event_loop()
        loop.run_until_complete(_process_selected_files(file_ids, user_id))
    except Exception as e:
        logger.error(f"Task failed: {str(e)}")
        raise


async def _process_selected_files(file_ids: list[str], user_id: str):
    async with async_session() as session:
        try:
            result = await session.execute(select(User).where(User.id == user_id))
            user = result.scalars().first()

            for file_id in file_ids:
                await enforce_organization_usage_limit(user.organization_id, session)
                file: UploadedFile = await session.get(UploadedFile, file_id)
                if not file:
                    logger.warning(f"File with id {file_id} not found.")
                    continue

                try:
                    await process_selected_files(file, session, user)

                    await log_usage_event(
                        db=session,
                        organization_id=user.organization_id,
                        user_id=user.id,
                        event_type=UsageEventType.INVOICE_PROCESSED,
                        notes=f"Processed invoice {file.id}",
                    )

                except Exception as error:
                    file.status = InvoiceStatus.FAILED
                    await session.commit()
                    logger.error(f"Failed to process file {file_id}: {error}")

        except Exception as error:
            for file in files:
                file.status = InvoiceStatus.FAILED
            await session.commit()
            logger.error(f"Error in processing invoices task: {error}")
            raise
