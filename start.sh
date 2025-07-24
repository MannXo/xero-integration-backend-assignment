#!/bin/bash
set -e

echo "Running migrations..."
alembic upgrade head

echo "Seeding base data..."
python3 -m app.database.load_base_expense_accounts

echo "Starting app..."
exec uvicorn app.main:app --host 0.0.0.0 --port 5000