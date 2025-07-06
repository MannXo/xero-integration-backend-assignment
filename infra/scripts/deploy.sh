#!/bin/bash
set -e

echo "Checking for Docker..."
if ! command -v docker &> /dev/null; then
    echo "Installing Docker..."
    curl -fsSL https://get.docker.com -o get-docker.sh
    sh get-docker.sh
fi

echo "Checking for Docker Compose..."
if ! command -v docker-compose &> /dev/null; then
    echo "Installing Docker Compose..."
    sudo apt install docker-compose -y
fi

if [ ! -f "./app.db" ]; then
    echo "app.db not found. Creating empty SQLite DB..."
    touch app.db
fi

echo "Pulling latest code..."
git pull origin master

echo "Starting containers..."
docker-compose up -d --build

echo "Deployment finished."

echo "Running Alembic migrations..."
docker exec -it fastapi-app alembic upgrade head

echo "Seeding base expense accounts..."
docker exec -i fastapi-app python3 -m app.database.load_base_expense_accounts
