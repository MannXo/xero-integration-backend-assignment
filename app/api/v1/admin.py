from sqlalchemy import desc, func
from sqlalchemy.future import select
from typing import List
from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.dependencies import get_admin_user
from app.core.session import get_db
from app.models.db_models import Client, InvoiceStatus, UploadedFile, User, MonthlyUsageView
from app.models.schemas import ClientWithUsageResponse


router = APIRouter(tags=["Admin"])


@router.get("/clients", response_model=List[ClientWithUsageResponse])
async def get_clients_with_usage(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_admin_user),
):
    stmt = select(Client).where(Client.organization_id == current_user.organization_id)
    result = await db.execute(stmt)
    clients = result.scalars().all()

    response = []
    for client in clients:
        usage_stmt = select(func.count(UploadedFile.id)).where(
            UploadedFile.client_id == client.id,
            UploadedFile.status.in_([InvoiceStatus.READY, InvoiceStatus.REVIEW, InvoiceStatus.PUBLISHED]),
        )
        usage_result = await db.execute(usage_stmt)
        usage_count = usage_result.scalar_one()
        response.append(ClientWithUsageResponse(id=client.id, name=client.name, usage=usage_count))

    return response


@router.get("/organization-usage")
async def get_organization_latest_month_usage(
    db: AsyncSession = Depends(get_db),
    admin_user: User = Depends(get_admin_user),
):
    org_id = admin_user.organization_id

    # Query the latest month record for this organization
    result: MonthlyUsageView = await db.execute(
        select(MonthlyUsageView.month, MonthlyUsageView.event_count)
        .where(MonthlyUsageView.organization_id == org_id)
        .order_by(desc(MonthlyUsageView.month))
        .limit(1)
    )
    latest_usage = result.first()

    if not latest_usage:
        return {"organization_id": org_id, "month": None, "event_count": 0}

    month, event_count = latest_usage
    return {
        "organization_id": org_id,
        "month": month.isoformat(),
        "event_count": event_count,
    }
