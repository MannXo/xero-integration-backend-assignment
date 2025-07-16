from typing import Optional
from uuid import UUID

from fastapi import FastAPI, Query, Request
from fastapi.openapi.utils import get_openapi
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from starlette.middleware.sessions import SessionMiddleware

import app.models.db_models as db_models
from app.api.v1 import api_router
from app.core.logging import setup_logging
from app.core.middleware import LoggingMiddleware

setup_logging()

app = FastAPI(title="Luci - Snap Backend API", version="0.1.0")

app.mount("/static", StaticFiles(directory="app/static"), name="static")

templates = Jinja2Templates(directory="app/templates")

app.add_middleware(SessionMiddleware, secret_key="your-secret-key")
app.add_middleware(LoggingMiddleware)

app.include_router(api_router, prefix="/api/v1")


@app.get("/", response_class=HTMLResponse)
async def read_root(request: Request):
    return templates.TemplateResponse("index.html", {"request": request})


@app.get("/login", response_class=HTMLResponse)
async def read_login(request: Request):
    return templates.TemplateResponse("login.html", {"request": request})


@app.get("/correction")
async def read_correction(
    request: Request, client_id: UUID = Query(...), file_id: Optional[UUID] = Query(None)
):
    return templates.TemplateResponse(
        "correction.html", {"request": request, "client_id": client_id, "file_id": file_id}
    )


@app.get("/admin", response_class=HTMLResponse)
async def read_admin(request: Request):
    return templates.TemplateResponse("admin.html", {"request": request})


@app.get("/invite/accept", response_class=HTMLResponse)
async def invite_accept_page(request: Request, token: str = Query(...)):
    return templates.TemplateResponse("invite_signup.html", {"request": request, "token": token})


@app.get("/openapi.json", include_in_schema=False)
def custom_openapi():
    if app.openapi_schema:
        return app.openapi_schema
    description = """
        Upload invoices, sync with Xero, and manage invoice data securely.

        🔐 Authorization

        This API uses **Bearer Token** (JWT) authentication.

        1. Click the **"Authorize"** button at the top right of this page.
        2. Enter your token in the format: `Bearer YOUR_TOKEN_HERE`.
        3. Once authorized, the token will be used for all secured endpoints.

        To obtain a token, first log in via the `/auth/login` endpoint.

        ⚠️ Note: All endpoints — except for registration and login — require a valid Bearer token in the Authorization header.
        """
    openapi_schema = get_openapi(
        title="Luci - Snap Backend API",
        version="0.1.0",
        description=description,
        routes=app.routes,
    )
    openapi_schema["components"]["securitySchemes"] = {
        "BearerAuth": {"type": "http", "scheme": "bearer", "bearerFormat": "JWT"}
    }
    # Apply globally
    for path in openapi_schema["paths"].values():
        for method in path.values():
            method["security"] = [{"BearerAuth": []}]
    app.openapi_schema = openapi_schema
    return app.openapi_schema


app.openapi = custom_openapi
