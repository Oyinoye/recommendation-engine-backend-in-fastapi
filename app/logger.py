import logging
import sys

from .config import get_settings


def _build_logger() -> logging.Logger:
    settings = get_settings()
    logger = logging.getLogger("segment_context_fastapi")
    if logger.handlers:
        return logger

    level = getattr(logging, settings.LOG_LEVEL.upper(), logging.INFO)
    logger.setLevel(level)

    handler = logging.StreamHandler(sys.stdout)
    formatter = logging.Formatter(
        fmt="%(asctime)s %(levelname)s %(name)s %(message)s",
        datefmt="%Y-%m-%dT%H:%M:%S%z",
    )
    handler.setFormatter(formatter)
    logger.addHandler(handler)
    logger.propagate = False
    return logger


logger = _build_logger()


def serialize_error(error: Exception) -> dict:
    return {
        "name": error.__class__.__name__,
        "message": str(error),
    }
