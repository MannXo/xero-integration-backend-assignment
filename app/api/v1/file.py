from datetime import datetime
from pathlib import Path
from typing import List

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from fastapi.responses import RedirectResponse
from sqlalchemy.orm import Session
from starlette.requests import Request

from app.config import settings
from loguru import logger
from app.core.session import get_db
from app.models.db_models import UploadedFile
from app.models.schemas import FileStatus

router = APIRouter()
UPLOAD_DIR = Path("uploads")
MAX_MB = float(settings.max_file_size_mb)
ALLOWED_TYPES = {
    "application/pdf": ".pdf",
    "image/jpeg": ".jpg",
    "image/png": ".png"
}
processed_files: List[FileStatus] = []  # In-memory storage

@router.post("/upload")
async def upload_files(request: Request, files: List[UploadFile] = File(...),  db: Session = Depends(get_db)):
    if not request.session.get("access_token"):
        raise HTTPException(status_code=401, detail="Not authenticated with Xero")

    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    
    for file in files:
        uploaded_file = UploadedFile(filename=file.filename, upload_time=datetime.utcnow())
        uploaded_file.path = str(UPLOAD_DIR / file.filename)

        if file.content_type not in ALLOWED_TYPES:
            uploaded_file.status = "Failed"
            uploaded_file.error = "Invalid file type"
            db.add(uploaded_file)
            continue

        file_size_mb = len(await file.read()) / (1024 * 1024)
        await file.seek(0)

        if file_size_mb > MAX_MB:
            uploaded_file.status = "Failed"
            uploaded_file.error = f"File exceeds {MAX_MB} MB"
            db.add(uploaded_file)
            continue

        try:
            destination = UPLOAD_DIR / file.filename
            with open(destination, "wb") as f:
                f.write(await file.read())
            
            uploaded_file.status = "Pending"


        except Exception as e:
            uploaded_file.status = "Failed"
            uploaded_file.error = str(e)
            logger.error(f"failed uploading {file.filename} error: {str(e)}")

        db.add(uploaded_file)

    db.commit()
    return RedirectResponse("/", status_code=303)