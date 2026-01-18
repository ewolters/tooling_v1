"""Logging configuration with structured output support."""

import logging
import sys
from typing import Any

from .config import get_settings


class JsonFormatter(logging.Formatter):
    """JSON formatter for structured logging."""

    def format(self, record: logging.LogRecord) -> str:
        import json
        from datetime import datetime, timezone

        log_data: dict[str, Any] = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }

        if record.exc_info:
            log_data["exception"] = self.formatException(record.exc_info)

        # Include extra fields
        for key, value in record.__dict__.items():
            if key not in {
                "name",
                "msg",
                "args",
                "created",
                "filename",
                "funcName",
                "levelname",
                "levelno",
                "lineno",
                "module",
                "msecs",
                "pathname",
                "process",
                "processName",
                "relativeCreated",
                "stack_info",
                "exc_info",
                "exc_text",
                "thread",
                "threadName",
                "taskName",
                "message",
            }:
                log_data[key] = value

        return json.dumps(log_data)


def setup_logging(
    level: str | None = None,
    format_type: str | None = None,
    logger_name: str | None = None,
) -> logging.Logger:
    """Configure logging for the application.

    Args:
        level: Log level (DEBUG, INFO, WARNING, ERROR, CRITICAL)
        format_type: Output format ('text' or 'json')
        logger_name: Name for the logger (default: 'juniperware')

    Returns:
        Configured logger instance
    """
    settings = get_settings()
    level = level or settings.log_level
    format_type = format_type or settings.log_format
    logger_name = logger_name or "juniperware"

    logger = logging.getLogger(logger_name)
    logger.setLevel(level)

    # Remove existing handlers
    logger.handlers.clear()

    # Create handler
    handler = logging.StreamHandler(sys.stderr)
    handler.setLevel(level)

    # Set formatter
    if format_type == "json":
        handler.setFormatter(JsonFormatter())
    else:
        handler.setFormatter(
            logging.Formatter(
                "%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
                datefmt="%Y-%m-%d %H:%M:%S",
            )
        )

    logger.addHandler(handler)
    return logger


def get_logger(name: str = "juniperware") -> logging.Logger:
    """Get a logger instance.

    Args:
        name: Logger name (will be prefixed with 'juniperware.')

    Returns:
        Logger instance
    """
    if not name.startswith("juniperware"):
        name = f"juniperware.{name}"
    return logging.getLogger(name)
