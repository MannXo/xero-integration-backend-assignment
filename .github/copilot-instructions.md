# GitHub Copilot Instructions

## Project Overview
This is a **FastAPI** backend application for an invoice processing and Xero integration system. It uses **PostgreSQL** (Async SQLAlchemy), **Celery** for background tasks, **Minio** for object storage, and **Redis** as a message broker.

## Architecture & Patterns

### Core Framework
- **FastAPI**: Use `async def` for all route handlers.
- **Dependency Injection**: Heavily used for DB sessions (`get_db`) and auth (`get_current_user`).
  - Example: `async def endpoint(db: AsyncSession = Depends(get_db), user: User = Depends(get_current_user))`
- **Configuration**: Managed via `pydantic-settings` in `app/config.py`. Access via `settings` object.

### Database (SQLAlchemy & Alembic)
- **ORM**: Use **Async SQLAlchemy** (2.0 style).
- **Models**: Defined in `app/models/db_models.py`. All models inherit from `app.core.session.Base`.
- **Migrations**: Managed by **Alembic**.
  - **Create**: `alembic revision --autogenerate -m "message"`
  - **Apply**: `alembic upgrade head` (runs automatically in `start.sh`)
- **Queries**: Use `await db.execute(select(Model).where(...))` pattern.

### Business Logic
- **Service Layer**: Complex logic resides in `app/services/` (e.g., `auth.py`, `invoice_correction.py`), not in route handlers.
- **Tasks**: Long-running operations (file processing, sync) are offloaded to **Celery** (`app/tasks/` or `app/core/celery_worker.py`).

### Authentication & Authorization
- **Auth**: JWT Bearer tokens. Handled in `app/services/auth.py`.
- **Roles**: `UserRole` enum (ADMIN, MEMBER, CLIENT_USER).
- **Protection**: Use `Depends(get_current_user)` or `Depends(get_admin_user)`.

## Development Workflow

### Running the App
- **Docker**: `docker-compose up --build` starts the full stack (App, DB, Redis, Minio, Celery, Nginx).
- **Local**: `uvicorn app.main:app --reload --host 0.0.0.0 --port 5000`
- **Startup Script**: `start.sh` handles migrations and data seeding (`app.database.load_base_expense_accounts`).

### Testing
- **Framework**: `pytest`.
- **Location**: `tests/`.
- **Async Tests**: Ensure tests handling DB or API calls are async.

## Key Files
- `app/main.py`: App entry point, middleware, and router inclusion.
- `app/config.py`: Environment configuration.
- `app/models/db_models.py`: Database schema definitions.
- `app/api/v1/`: API route definitions.
- `docker-compose.yml`: Infrastructure definition.
