import mimetypes
import boto3
from botocore.client import Config
from loguru import logger
from minio.error import S3Error

from app.config import settings

minio_client = boto3.client(
    "s3",
    endpoint_url=settings.minio_endpoint,
    aws_access_key_id=settings.minio_root_user,
    aws_secret_access_key=settings.minio_root_password,
    config=Config(signature_version="s3v4"),
    region_name="eu-west-2",
)


def upload_file_to_minio(file_data: bytes, key: str, content_type: str):
    try:
        minio_client.put_object(
            Bucket=settings.minio_bucket_name, Key=key, Body=file_data, ContentType=content_type
        )
    except S3Error as error:
        logger.error(f"MinIO upload_file failed: {error}")
        raise


async def generate_presigned_url(key: str, expires_in: int = 3600):
    return minio_client.generate_presigned_url(
        "get_object", Params={"Bucket": settings.minio_bucket_name, "Key": key}, ExpiresIn=expires_in
    )


async def get_file_from_minio(object_key: str) -> bytes:
    try:
        response = minio_client.get_object(Bucket=settings.minio_bucket_name, Key=object_key)
        return response["Body"].read()
    except S3Error as error:
        logger.error(f"MinIO get_file failed: {error}")
        raise


async def delete_file_from_minio(object_key: str):
    try:
        minio_client.delete_object(Bucket=settings.minio_bucket_name, Key=object_key)
        logger.info(f"Deleted object from MinIO: {object_key}")
    except S3Error as error:
        logger.error(f"MinIO delete_file failed: {error}")
        raise


def guess_mime_type(filename: str) -> str:
    mime_type, _ = mimetypes.guess_type(filename)
    return mime_type or "application/octet-stream"
