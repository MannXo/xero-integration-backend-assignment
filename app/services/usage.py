import datetime
from uuid import UUID
from fastapi import HTTPException, status
from sqlalchemy.future import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.models.db_models import MonthlyUsageView, Organization
from app.core.session import AsyncSessionLocal as async_session

USAGE_PERIOD_DAYS = 30


async def enforce_organization_usage_limit(organization_id: UUID, session: AsyncSession):
    now = datetime.datetime.now(datetime.timezone.utc)
    current_month = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)

    usage_stmt = select(MonthlyUsageView.event_count).where(
        MonthlyUsageView.organization_id == organization_id,
        MonthlyUsageView.month == current_month,
    )
    result = await session.execute(usage_stmt)
    usage_count = result.scalar() or 0

    # Get usage limit
    # org_stmt = select(Organization.usage_limit).where(Organization.id == organization_id)
    # org_result = await session.execute(org_stmt)
    # usage_limit = org_result.scalar()
    usage_limit = 100  # Placeholder for actual usage limit retrieval logic after model is implemented
    if usage_limit is None:
        raise HTTPException(status_code=404, detail="Organization not found")

    if usage_count >= usage_limit:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=(
                f"Usage limit exceeded. Your plan allows {usage_limit} invoices "
                f"per {USAGE_PERIOD_DAYS} days."
            ),
        )
