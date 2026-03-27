import logging
import boto3
from botocore.exceptions import ClientError
from app.config import settings

logger = logging.getLogger(__name__)


def get_s3_client():
    return boto3.client(
        "s3",
        region_name=settings.AWS_DEFAULT_REGION,
    )


def upload_image(file_bytes: bytes, content_type: str, post_id: str, filename: str) -> tuple[str, str]:
    """
    Upload an image to S3.
    Returns (public_url, s3_key).
    """
    import mimetypes

    ext = filename.rsplit(".", 1)[-1] if "." in filename else "jpg"
    key = f"posts/{post_id}/{filename}"

    s3 = get_s3_client()
    s3.put_object(
        Bucket=settings.S3_BUCKET_NAME,
        Key=key,
        Body=file_bytes,
        ContentType=content_type,
    )

    url = f"https://{settings.S3_BUCKET_NAME}.s3.{settings.AWS_DEFAULT_REGION}.amazonaws.com/{key}"
    logger.info("Uploaded image to S3: key=%s", key)
    return url, key


def delete_image(key: str) -> None:
    """Delete an image from S3 by its key."""
    if not key:
        return
    try:
        s3 = get_s3_client()
        s3.delete_object(Bucket=settings.S3_BUCKET_NAME, Key=key)
        logger.info("Deleted image from S3: key=%s", key)
    except ClientError as e:
        logger.error("Failed to delete S3 object %s: %s", key, e)
