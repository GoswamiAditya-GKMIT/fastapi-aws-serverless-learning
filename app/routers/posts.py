"""
Posts CRUD router — integrates RDS, DynamoDB, and S3.
All routes are protected (require JWT).
"""
import logging
import uuid
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import get_current_user
from app.models.user import User
from app.models.post import Post
from app.schemas.post import PostOut
from app.services import s3, dynamodb

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/posts", tags=["Posts"])

ALLOWED_IMAGE_TYPES = {"image/jpeg", "image/png", "image/webp", "image/gif"}


def _build_post_out(post: Post, include_view_increment: bool = False) -> PostOut:
    """Enrich a Post ORM object with DynamoDB metadata."""
    tags = dynamodb.get_tags(post.id)
    if include_view_increment:
        view_count = dynamodb.increment_view_count(post.id)
    else:
        view_count = dynamodb.get_view_count(post.id)

    return PostOut(
        id=post.id,
        title=post.title,
        content=post.content,
        image_url=post.image_url,
        author_id=post.author_id,
        author_name=post.author.name if post.author else None,
        created_at=post.created_at,
        updated_at=post.updated_at,
        tags=tags,
        view_count=view_count,
    )


# ── Create ─────────────────────────────────────────────────────────────

@router.post("/", response_model=PostOut, status_code=status.HTTP_201_CREATED)
async def create_post(
    title: str = Form(...),
    content: str = Form(...),
    tags: str = Form(""),
    image: Optional[UploadFile] = File(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Create a new post. Optionally attach an image (uploaded to S3)."""
    post_id = str(uuid.uuid4())

    image_url, image_key = None, None
    if image:
        if image.content_type not in ALLOWED_IMAGE_TYPES:
            raise HTTPException(status_code=400, detail=f"Invalid image type: {image.content_type}")
        file_bytes = await image.read()
        image_url, image_key = s3.upload_image(file_bytes, image.content_type, post_id, image.filename)

    post = Post(
        id=post_id,
        title=title,
        content=content,
        image_url=image_url,
        image_key=image_key,
        author_id=current_user.id,
    )
    db.add(post)
    db.commit()
    db.refresh(post)

    # Save tags and log activity in DynamoDB
    tag_list = [t.strip() for t in tags.split(",") if t.strip()]
    dynamodb.save_tags(post.id, tag_list)
    dynamodb.log_activity(post.id, "created", current_user.id)

    logger.info("Post created: id=%s author=%s", post.id, current_user.email)
    return _build_post_out(post)


# ── List ───────────────────────────────────────────────────────────────

@router.get("/", response_model=list[PostOut])
def list_posts(
    skip: int = 0,
    limit: int = 20,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """List all posts (paginated). DynamoDB view counts are attached."""
    posts = db.query(Post).order_by(Post.created_at.desc()).offset(skip).limit(limit).all()
    return [_build_post_out(p) for p in posts]


# ── Get single ─────────────────────────────────────────────────────────

@router.get("/{post_id}", response_model=PostOut)
def get_post(
    post_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get a single post. Increments the DynamoDB view counter."""
    post = db.query(Post).filter(Post.id == post_id).first()
    if not post:
        raise HTTPException(status_code=404, detail="Post not found")
    return _build_post_out(post, include_view_increment=True)


# ── Update ─────────────────────────────────────────────────────────────

@router.put("/{post_id}", response_model=PostOut)
async def update_post(
    post_id: str,
    title: Optional[str] = Form(None),
    content: Optional[str] = Form(None),
    tags: Optional[str] = Form(None),
    image: Optional[UploadFile] = File(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Update a post. Only the owner can update."""
    post = db.query(Post).filter(Post.id == post_id).first()
    if not post:
        raise HTTPException(status_code=404, detail="Post not found")
    if post.author_id != current_user.id:
        raise HTTPException(status_code=403, detail="Not authorised to edit this post")

    if title is not None:
        post.title = title
    if content is not None:
        post.content = content

    if image:
        if image.content_type not in ALLOWED_IMAGE_TYPES:
            raise HTTPException(status_code=400, detail=f"Invalid image type: {image.content_type}")
        # Delete existing image from S3
        if post.image_key:
            s3.delete_image(post.image_key)
        file_bytes = await image.read()
        post.image_url, post.image_key = s3.upload_image(
            file_bytes, image.content_type, post.id, image.filename
        )

    db.commit()
    db.refresh(post)

    if tags is not None:
        tag_list = [t.strip() for t in tags.split(",") if t.strip()]
        dynamodb.save_tags(post.id, tag_list)

    dynamodb.log_activity(post.id, "updated", current_user.id)
    logger.info("Post updated: id=%s", post.id)
    return _build_post_out(post)


# ── Delete ─────────────────────────────────────────────────────────────

@router.delete("/{post_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_post(
    post_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Delete a post, its S3 image, and all DynamoDB metadata."""
    post = db.query(Post).filter(Post.id == post_id).first()
    if not post:
        raise HTTPException(status_code=404, detail="Post not found")
    if post.author_id != current_user.id:
        raise HTTPException(status_code=403, detail="Not authorised to delete this post")

    # Clean up S3 image
    if post.image_key:
        s3.delete_image(post.image_key)

    # Clean up DynamoDB metadata
    dynamodb.log_activity(post.id, "deleted", current_user.id)
    dynamodb.delete_post_metadata(post.id)

    db.delete(post)
    db.commit()
    logger.info("Post deleted: id=%s", post_id)
