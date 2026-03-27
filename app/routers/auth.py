"""
Auth router — Google OAuth only.
Single flow: first-time users are auto-registered, returning users are logged in.

  GET /auth/google/login     → redirect to Google consent
  GET /auth/google/callback  → create-or-login → JWT
  GET /auth/me               → current user (protected)
"""
import logging
from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session
from authlib.integrations.starlette_client import OAuth

from app.config import settings
from app.database import get_db
from app.models.user import User
from app.schemas.user import UserOut, TokenResponse
from app.dependencies import create_access_token, get_current_user

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/auth", tags=["Auth"])

# ── Google OAuth client ───────────────────────────────────────────────
oauth = OAuth()
oauth.register(
    name="google",
    client_id=settings.GOOGLE_CLIENT_ID,
    client_secret=settings.GOOGLE_CLIENT_SECRET,
    server_metadata_url="https://accounts.google.com/.well-known/openid-configuration",
    client_kwargs={"scope": "openid email profile"},
)


# ── Login (auto-registers on first visit) ─────────────────────────────

@router.get("/google/login")
async def google_login(request: Request):
    """Redirect user to Google's OAuth consent screen."""
    redirect_uri = str(request.base_url) + "auth/google/callback"
    return await oauth.google.authorize_redirect(request, redirect_uri)


@router.get("/google/callback", response_model=TokenResponse)
async def google_callback(request: Request, db: Session = Depends(get_db)):
    """
    Google redirects here after the user consents.
    - First visit  → creates the user automatically
    - Return visit → fetches existing user
    Returns a JWT access token either way.
    """
    try:
        token = await oauth.google.authorize_access_token(request)
    except Exception as e:
        logger.error("Google OAuth error: %s", e)
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Google OAuth failed")

    info = token.get("userinfo") or await oauth.google.userinfo(token=token)
    email = info["email"]

    user = db.query(User).filter(User.email == email).first()
    if user:
        # Refresh name/picture on every login
        user.name = info.get("name", email)
        user.picture = info.get("picture")
        logger.info("Existing user logged in: %s", email)
    else:
        user = User(
            email=email,
            name=info.get("name", email),
            picture=info.get("picture"),
        )
        db.add(user)
        logger.info("New user auto-registered via Google OAuth: %s", email)

    db.commit()
    db.refresh(user)

    return TokenResponse(access_token=create_access_token({"sub": user.id}))


# ── Current user ──────────────────────────────────────────────────────

@router.get("/me", response_model=UserOut)
def get_me(current_user: User = Depends(get_current_user)):
    """Return the authenticated user's profile."""
    return current_user
