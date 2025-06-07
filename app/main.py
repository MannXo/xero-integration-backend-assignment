from fastapi import FastAPI, Request
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session
from starlette.middleware.sessions import SessionMiddleware

from app.api.v1 import auth, file, process, xero
from app.config import settings
from app.core.logging import setup_logging
from app.core.session import Base, engine, get_db
from app.models.db_models import UploadedFile

setup_logging()
Base.metadata.create_all(bind=engine)

app = FastAPI(title="XeroSync Invoices")

app.mount("/static", StaticFiles(directory="app/static"), name="static")

templates = Jinja2Templates(directory="app/templates")

app.add_middleware(SessionMiddleware, secret_key="your-secret-key")

app.include_router(file.router, prefix="/api/v1")
app.include_router(auth.router, prefix="/api/v1")
app.include_router(xero.router, prefix="/api/v1")
app.include_router(process.router, prefix="/api/v1")


@app.get("/")
async def index(request: Request):
    db: Session = next(get_db())
    files = db.query(UploadedFile).order_by(UploadedFile.upload_time.desc()).all()

    any_processed = any(f.status == "Processed" for f in files)
    any_pending = any(f.status == "Pending" for f in files)

    return templates.TemplateResponse("index.html", {
        "request": request,
        "access_token": request.session.get("access_token"),
        "refresh_token": request.session.get("refresh_token"),
        "tenants": request.session.get("tenants", []),
        "selected_tenant_id": request.session.get("tenants", [{}])[0].get("tenantId", ""),
        "files": files,
        "max_size_mb": settings.max_file_size_mb,
        "any_processed": any_processed,
        "any_pending": any_pending
    })

