"""
FastAPI application entry point.
- Registers all routers
- Configures session middleware (required for Google OAuth state exchange)
- Sets up logging (CloudWatch in production, console locally)
- Exposes `handler` for AWS Lambda via Mangum
"""
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from mangum import Mangum
from starlette.middleware.sessions import SessionMiddleware

from app.config import settings
from app.services.cloudwatch import setup_logging
from app.routers import auth, posts

# ── Logging ───────────────────────────────────────────────────────────
setup_logging()
logger = logging.getLogger(__name__)


# ── Lifespan ──────────────────────────────────────────────────────────
@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Application starting up — env=%s", settings.APP_ENV)
    yield
    logger.info("Application shutting down")


# ── App ───────────────────────────────────────────────────────────────
app = FastAPI(
    title="AWS Learning API",
    description="FastAPI + Google OAuth + AWS S3/RDS/DynamoDB/Lambda learning project",
    version="1.0.0",
    lifespan=lifespan,
)

# Session middleware is required by Authlib for the OAuth state/nonce challenge.
# In production (Lambda), use a long random SECRET_KEY.
app.add_middleware(SessionMiddleware, secret_key=settings.SECRET_KEY)

# ── Routers ───────────────────────────────────────────────────────────
app.include_router(auth.router)
app.include_router(posts.router)


@app.get("/health", tags=["Health"])
def health_check():
    return {"status": "ok", "env": settings.APP_ENV}


# ── Lambda handler ────────────────────────────────────────────────────
# Mangum wraps the ASGI app so Lambda + API Gateway can call it.
# lifespan="off" because Lambda doesn't support persistent lifespan events.
handler = Mangum(app, lifespan="off")
