import logging
from typing import Any
import boto3
from botocore.client import Config
from app.core.config import settings

logger = logging.getLogger(__name__)


def get_s3_client() -> Any:
    return boto3.client(
        "s3",
        endpoint_url=settings.S3_ENDPOINT,
        aws_access_key_id=settings.S3_ACCESS_KEY,
        aws_secret_access_key=settings.S3_SECRET_KEY,
        region_name=settings.S3_REGION,
        config=Config(signature_version="s3v4", connect_timeout=3, read_timeout=3),
    )


def check_storage_connection() -> bool:
    try:
        s3 = get_s3_client()
        s3.list_buckets()
        return True
    except Exception as exc:
        logger.warning(f"Storage health check failed: {exc}")
        return False


def ensure_bucket_exists(bucket_name: str = None) -> bool:
    if bucket_name is None:
        bucket_name = settings.S3_BUCKET
    try:
        s3 = get_s3_client()
        buckets = [b["Name"] for b in s3.list_buckets().get("Buckets", [])]
        if bucket_name not in buckets:
            s3.create_bucket(Bucket=bucket_name)
            logger.info(f"Created S3 bucket: {bucket_name}")
        return True
    except Exception as exc:
        logger.warning(f"Failed to ensure bucket {bucket_name}: {exc}")
        return False
