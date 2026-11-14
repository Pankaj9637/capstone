import logging
import sys
import json
import re
from contextvars import ContextVar
from typing import Any, Dict

# Context variable for request correlation ID
request_id_ctx: ContextVar[str] = ContextVar("request_id_ctx", default="")

# Sensitive patterns to scrub from all log records
SENSITIVE_PATTERNS = [
    re.compile(r"password['\"]\s*:\s*['\"][^'\"]+['\"]", re.IGNORECASE),
    re.compile(r"bearer\s+[A-Za-z0-9\-._~+/]+=*", re.IGNORECASE),
    re.compile(r"secret['\"]\s*:\s*['\"][^'\"]+['\"]", re.IGNORECASE),
    re.compile(r"session['\"]\s*:\s*['\"][^'\"]+['\"]", re.IGNORECASE),
    re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b"),  # Raw emails in logs
    re.compile(r"\b\d{3}[-.]?\d{3}[-.]?\d{4}\b"),  # US phone numbers
    re.compile(r"\b(?:\+?91[\-\s]?)?[789]\d{9}\b"),  # Indian phone numbers
]


class PrivacySafeFormatter(logging.Formatter):
    """
    Structured log formatter that injects request_id and scrubs any accidental PII
    or authentication tokens before writing to log streams.
    """
    def format(self, record: logging.LogRecord) -> str:
        req_id = request_id_ctx.get()
        log_data: Dict[str, Any] = {
            "timestamp": self.formatTime(record, self.datefmt),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
            "request_id": req_id or "-",
        }
        if record.exc_info:
            log_data["exception"] = self.formatException(record.exc_info)

        raw_str = json.dumps(log_data)
        for pattern in SENSITIVE_PATTERNS:
            raw_str = pattern.sub("[REDACTED_BY_LOGGER]", raw_str)
        return raw_str


def setup_logging(debug: bool = False) -> logging.Logger:
    level = logging.DEBUG if debug else logging.INFO
    root_logger = logging.getLogger()
    root_logger.setLevel(level)

    # Remove existing handlers
    for handler in list(root_logger.handlers):
        root_logger.removeHandler(handler)

    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setLevel(level)
    console_handler.setFormatter(PrivacySafeFormatter())
    root_logger.addHandler(console_handler)

    # Quiet external verbose loggers
    logging.getLogger("uvicorn.access").setLevel(logging.WARNING)
    logging.getLogger("sqlalchemy.engine").setLevel(logging.WARNING)
    logging.getLogger("transformers").setLevel(logging.WARNING)
    logging.getLogger("sentence_transformers").setLevel(logging.WARNING)

    return logging.getLogger("college_rag")


logger = setup_logging()
