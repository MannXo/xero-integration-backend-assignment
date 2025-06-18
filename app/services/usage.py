import datetime
from fastapi import HTTPException, status

from app.models.db_models import User

USAGE_PERIOD_DAYS = 30

async def enforce_user_usage_limit(user: User, session):
    now = datetime.datetime.now(datetime.timezone.utc)
    if user.usage_reset_at is None or user.usage_reset_at + datetime.timedelta(days=USAGE_PERIOD_DAYS) <= now:
        user.monthly_usage = 0
        user.usage_reset_at = now

    if user.monthly_usage >= user.usage_limit:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=f"Usage limit exceeded. Your plan allows {user.usage_limit} invoices per {USAGE_PERIOD_DAYS} days."
        )
    
    await session.commit()
