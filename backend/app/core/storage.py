import logging
from typing import Any, BinaryIO, Optional
import boto3
from botocore.client import Config
from boto3.s3.transfer import TransferConfig
from app.core.config import settings

logger = logging.getLogger(__name__)


def get_s3_client() -> Any:
    return boto3.client(
        "s3",
        endpoint_url=settings.S3_ENDPOINT,
        aws_access_key_id=settings.S3_ACCESS_KEY,
        aws_secret_access_key=settings.S3_SECRET_KEY,
        region_name=settings.S3_REGION,
        config=Config(signature_version="s3v4", connect_timeout=3, read_timeout=30),
    )


def check_storage_connection() -> bool:
    try:
        s3 = get_s3_client()
        s3.list_buckets()
        return True
    except Exception as exc:
        logger.warning(f"Storage health check failed: {exc}")
        return False


def ensure_bucket_exists(bucket_name: Optional[str] = None) -> bool:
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


def upload_fileobj_to_s3(
    fileobj: BinaryIO,
    s3_key: str,
    bucket_name: Optional[str] = None,
    content_type: str = "application/pdf",
) -> str:
    """
    Streams and uploads a file-like object to S3/MinIO with chunking
    and AES-256 server-side encryption.
    """
    if bucket_name is None:
        bucket_name = settings.S3_BUCKET

    if not ensure_bucket_exists(bucket_name):
        raise ConnectionError(f"Could not connect to S3 or ensure bucket '{bucket_name}' exists")

    s3 = get_s3_client()
    transfer_config = TransferConfig(
        multipart_threshold=5 * 1024 * 1024,
        multipart_chunksize=5 * 1024 * 1024,
        use_threads=True,
    )
    extra_args = {
        "ServerSideEncryption": "AES256",
        "ContentType": content_type,
    }
    s3.upload_fileobj(
        Fileobj=fileobj,
        Bucket=bucket_name,
        Key=s3_key,
        ExtraArgs=extra_args,
        Config=transfer_config,
    )
    return s3_key


def generate_presigned_url(
    s3_key: str,
    expires_in: int = 900,
    bucket_name: Optional[str] = None,
) -> str:
    """
    Generates a secure, short-lived pre-signed URL for accessing a booklet PDF or asset from S3/MinIO.
    Default TTL is 900 seconds (15 minutes) as per AD-7 and NFR-S3.
    """
    if bucket_name is None:
        bucket_name = settings.S3_BUCKET

    s3 = get_s3_client()
    url = s3.generate_presigned_url(
        ClientMethod="get_object",
        Params={
            "Bucket": bucket_name,
            "Key": s3_key,
        },
        ExpiresIn=expires_in,
    )
    return url


