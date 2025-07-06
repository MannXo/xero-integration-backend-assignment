import asyncio
from app.core.session import AsyncSessionLocal
from app.models.db_models import ExpenseAccount
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
import csv
import os

BASE_CSV_PATH = "resources/base_coa.csv"


async def seed_base_accounts(session: AsyncSession):
    existing = await session.execute(select(ExpenseAccount).where(ExpenseAccount.client_id == None))
    if existing.scalars().first():
        print("Base expense accounts already exist.")
        return

    print("Seeding base accounts from CSV...")
    with open(BASE_CSV_PATH, newline="", encoding="utf-8") as csvfile:
        reader = csv.DictReader(csvfile)
        for row in reader:
            account = ExpenseAccount(
                client_id=None,
                code=row["Code"],
                name=row["Name"],
                description=row["Description"],
                type="EXPENSE",
                status="ACTIVE",
                is_default=True,
            )
            session.add(account)
        await session.commit()
        print("Done.")


if __name__ == "__main__":

    async def run():
        async with AsyncSessionLocal() as session:
            await seed_base_accounts(session)

    asyncio.run(run())
