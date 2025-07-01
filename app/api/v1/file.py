import datetime
from io import BytesIO
from typing import List
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from fastapi.responses import StreamingResponse
from loguru import logger
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from starlette.status import HTTP_404_NOT_FOUND

from app.config import settings
from app.core.dependencies import get_current_user
from app.core.session import get_db
from app.models.db_models import InvoiceStatus, UploadedFile, UsageEventType, User
from app.models.schemas import FileListItem, UploadFilesResponse
from app.services.minio_client import (
    delete_file_from_minio,
    generate_presigned_url,
    get_file_from_minio,
    guess_mime_type,
    upload_file_to_minio,
)
from app.services.usage_logger import log_usage_event
from app.tasks.invoice_tasks import process_invoices_task

router = APIRouter(tags=["File"])
MAX_MB = float(settings.max_file_size_mb)
ALLOWED_TYPES = {"application/pdf": ".pdf", "image/jpeg": ".jpg", "image/png": ".png"}


@router.post("/upload", response_model=UploadFilesResponse)
async def upload_files(
    files: List[UploadFile] = File(...),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Upload one or more invoice files (PDF, JPG, PNG) to Storage."""
    if not files:
        raise HTTPException(status_code=400, detail="No files uploaded")

    uploaded_files = []
    for uploaded_file in files:
        if uploaded_file.content_type not in ALLOWED_TYPES:
            raise HTTPException(status_code=400, detail=f"Unsupported file type for {uploaded_file.filename}")

        content = await uploaded_file.read()
        if len(content) > MAX_MB * 1024 * 1024:
            raise HTTPException(
                status_code=400,
                detail=f"File {uploaded_file.filename} too large. Max allowed size is {MAX_MB} MB",
            )

        # Rewind file for MinIO
        uploaded_file.file.seek(0)
        generated_uuid = uuid4()
        object_key = f"{current_user.id}/{generated_uuid}_{uploaded_file.filename}"
        upload_file_to_minio(uploaded_file.file, object_key, uploaded_file.content_type)

        uploaded = UploadedFile(
            id=generated_uuid,
            user_id=current_user.id,
            filename=uploaded_file.filename,
            minio_object_name=object_key,
            upload_time=datetime.datetime.now(datetime.timezone.utc),
            status=InvoiceStatus.IN_PROGRESS,
        )
        db.add(uploaded)
        uploaded_files.append({"file_id": uploaded.id, "filename": uploaded_file.filename})

    await db.commit()

    await log_usage_event(
        db=db,
        organization_id=current_user.organization_id,
        user_id=current_user.id,
        event_type=UsageEventType.FILE_UPLOAD,
        notes=f"Uploaded file(s): {uploaded_files}",
    )

    file_ids = [f["file_id"] for f in uploaded_files]
    process_invoices_task.delay(file_ids, current_user.id)

    logger.info(f"User {current_user.id} uploaded {len(files)} files")

    return {"message": f"{len(files)} files uploaded successfully", "files": uploaded_files}


@router.get("/list_files", response_model=List[FileListItem])
async def list_files(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """List uploaded files for the authenticated user."""
    try:
        result = await db.execute(select(UploadedFile).where(UploadedFile.user_id == current_user.id))
        files = result.scalars().all()

        return [
            {
                "id": file.id,
                "filename": file.filename,
                "object_key": file.minio_object_name,
                "status": file.status,
                "upload_time": file.upload_time,
            }
            for file in files
        ]
    except Exception as e:
        logger.error(f"Error listing files for user {current_user.id}: {e}")
        raise HTTPException(status_code=500, detail="Internal server error")


@router.get("/{file_id}/download")
async def download_file(
    file_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Download a previously uploaded file by its ID."""
    try:
        file = await db.get(UploadedFile, file_id)
        if not file or file.user_id != current_user.id:
            logger.warning(
                f"Download failed: file {file_id} not found or unauthorized for user {current_user.id}"
            )
            raise HTTPException(status_code=HTTP_404_NOT_FOUND, detail="File not found")

        content = await get_file_from_minio(file.minio_object_name)
        if content is None:
            logger.error(f"File {file.minio_object_name} missing in MinIO storage")
            raise HTTPException(status_code=HTTP_404_NOT_FOUND, detail="File missing in storage")

        # Create a streaming response to return the raw bytes with appropriate headers
        return StreamingResponse(
            BytesIO(content),
            media_type="application/octet-stream",
            headers={"Content-Disposition": f'inline; filename="{file.filename}"'},
        )
    except Exception as e:
        logger.error(f"Error downloading file {file_id} for user {current_user.id}: {e}")
        raise HTTPException(status_code=500, detail="Internal server error")


@router.delete("/delete/{file_id}")
async def delete_file(
    file_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Delete a previously uploaded file by its ID."""
    try:
        file = await db.get(UploadedFile, file_id)
        if not file or file.user_id != current_user.id:
            logger.warning(
                f"Delete failed: file {file_id} not found or unauthorized for user {current_user.id}"
            )
            raise HTTPException(status_code=HTTP_404_NOT_FOUND, detail="File not found")

        await delete_file_from_minio(file.minio_object_name)
        await db.delete(file)
        await db.commit()

        logger.info(f"File {file_id} deleted by user {current_user.id}")
        return {"message": "File deleted successfully"}

    except Exception as e:
        logger.error(f"Error deleting file {file_id} for user {current_user.id}: {e}")
        raise HTTPException(status_code=500, detail="Internal server error")


@router.get("/{file_id}/preview")
async def preview_file(
    file_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    file = await db.get(UploadedFile, file_id)
    if not file or file.user_id != current_user.id:
        raise HTTPException(status_code=404, detail="File not found")

    content = await get_file_from_minio(file.minio_object_name)
    if content is None:
        raise HTTPException(status_code=404, detail="File missing in storage")

    mime_type = guess_mime_type(file.filename)

    return StreamingResponse(
        BytesIO(content),
        media_type=mime_type,
    )


@router.get("/{file_id}/metadata")
async def get_file_metadata(
    file_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    file = await db.get(UploadedFile, file_id)
    if not file or file.user_id != current_user.id:
        raise HTTPException(status_code=404, detail="File not found or unauthorized")

    mime_type = guess_mime_type(file.filename)
    if not mime_type:
        mime_type = "application/octet-stream"

    return {
        "filename": file.filename,
        "mime_type": mime_type,
    }


@router.get("/{file_id}/presigned-url")
async def get_presigned_url(
    file_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    file = await db.get(UploadedFile, file_id)
    if not file or file.user_id != current_user.id:
        raise HTTPException(status_code=404, detail="File not found or unauthorized")
    presigned_url = await generate_presigned_url(file.minio_object_name)
    return {"url": presigned_url}
