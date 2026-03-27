"""
CloudWatch logging setup via watchtower.
Falls back to console logging in local dev (APP_ENV=local).
"""
import logging
import sys
from app.config import settings


def setup_logging() -> None:
    log_level = logging.INFO
    handlers: list[logging.Handler] = []

    if settings.APP_ENV != "local":
        try:
            import boto3
            import watchtower

            cw_client = boto3.client(
                "logs",
                region_name=settings.AWS_DEFAULT_REGION,
            )
            cw_handler = watchtower.CloudWatchLogHandler(
                log_group_name=settings.CLOUDWATCH_LOG_GROUP,
                log_stream_name=settings.CLOUDWATCH_LOG_STREAM,
                boto3_client=cw_client,
            )
            handlers.append(cw_handler)
        except Exception as e:
            print(f"[WARNING] Could not set up CloudWatch logging: {e}", file=sys.stderr)

    # Always add stdout handler
    stream_handler = logging.StreamHandler(sys.stdout)
    stream_handler.setFormatter(
        logging.Formatter(
            fmt='{"time":"%(asctime)s","level":"%(levelname)s","name":"%(name)s","message":"%(message)s"}',
            datefmt="%Y-%m-%dT%H:%M:%S",
        )
    )
    handlers.append(stream_handler)

    logging.basicConfig(level=log_level, handlers=handlers, force=True)
    logging.getLogger("uvicorn.access").setLevel(logging.WARNING)
