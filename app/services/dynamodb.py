"""
DynamoDB service for post metadata.

Table schema:
  PK: post_id   (String)
  SK: metadata_type  (String)  e.g. "TAGS", "VIEWS", "ACTIVITY#<timestamp>"

Items:
  TAGS    → { tags: ["aws", "learning"], ... }
  VIEWS   → { view_count: 42, ... }
  ACTIVITY#<ts>  → { action: "created"|"updated"|"deleted", actor_id, ... }
"""
import logging
from datetime import datetime, timezone
from decimal import Decimal

import boto3
from botocore.exceptions import ClientError

from app.config import settings

logger = logging.getLogger(__name__)


def get_dynamodb():
    return boto3.resource(
        "dynamodb",
        region_name=settings.AWS_DEFAULT_REGION,
    )


def get_table():
    db = get_dynamodb()
    return db.Table(settings.DYNAMODB_TABLE_NAME)


# ── Tags ─────────────────────────────────────────────────────────────

def save_tags(post_id: str, tags: list[str]) -> None:
    table = get_table()
    table.put_item(Item={"post_id": post_id, "metadata_type": "TAGS", "tags": tags})
    logger.info("Saved tags for post %s: %s", post_id, tags)


def get_tags(post_id: str) -> list[str]:
    table = get_table()
    resp = table.get_item(Key={"post_id": post_id, "metadata_type": "TAGS"})
    return resp.get("Item", {}).get("tags", [])


# ── View Count ────────────────────────────────────────────────────────

def increment_view_count(post_id: str) -> int:
    table = get_table()
    resp = table.update_item(
        Key={"post_id": post_id, "metadata_type": "VIEWS"},
        UpdateExpression="ADD view_count :inc",
        ExpressionAttributeValues={":inc": Decimal("1")},
        ReturnValues="UPDATED_NEW",
    )
    count = int(resp["Attributes"].get("view_count", 0))
    logger.info("View count for post %s: %d", post_id, count)
    return count


def get_view_count(post_id: str) -> int:
    table = get_table()
    resp = table.get_item(Key={"post_id": post_id, "metadata_type": "VIEWS"})
    return int(resp.get("Item", {}).get("view_count", 0))


# ── Activity Log ──────────────────────────────────────────────────────

def log_activity(post_id: str, action: str, actor_id: str) -> None:
    table = get_table()
    ts = datetime.now(timezone.utc).isoformat()
    table.put_item(
        Item={
            "post_id": post_id,
            "metadata_type": f"ACTIVITY#{ts}",
            "action": action,
            "actor_id": actor_id,
            "timestamp": ts,
        }
    )
    logger.info("Activity logged: post=%s action=%s actor=%s", post_id, action, actor_id)


# ── Cleanup (on post delete) ──────────────────────────────────────────

def delete_post_metadata(post_id: str) -> None:
    """Delete all metadata items for a post."""
    table = get_table()
    # Query all items for this post_id
    resp = table.query(
        KeyConditionExpression="post_id = :pid",
        ExpressionAttributeValues={":pid": post_id},
    )
    with table.batch_writer() as batch:
        for item in resp.get("Items", []):
            batch.delete_item(
                Key={"post_id": item["post_id"], "metadata_type": item["metadata_type"]}
            )
    logger.info("Deleted all metadata for post %s", post_id)
