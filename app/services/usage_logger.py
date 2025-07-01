from app.models.db_models import UsageEvent, UsageEventType
from sqlalchemy.ext.asyncio import AsyncSession
import datetime
from uuid import UUID


async def log_usage_event(
    db: AsyncSession,
    organization_id: UUID,
    user_id: UUID,
    event_type: UsageEventType,
    invoice_id: UUID = None,
    notes: str = None,
):
    event = UsageEvent(
        organization_id=organization_id,
        user_id=user_id,
        event_type=event_type,
        invoice_id=invoice_id,
        notes=notes,
        timestamp=datetime.datetime.now(datetime.timezone.utc),
    )
    db.add(event)
    await db.commit()
