import boto3
from botocore.client import Config
from app.config import settings

s3_client = boto3.client(
    's3',
    endpoint_url=settings.minio_endpoint,
    aws_access_key_id=settings.minio_root_user,
    aws_secret_access_key=settings.minio_root_password,
    config=Config(signature_version='s3v4'),
    region_name='eu-west-2',
)
