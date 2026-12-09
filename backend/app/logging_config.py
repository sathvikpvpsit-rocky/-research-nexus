"""
Centralized Python Logging Configuration for Research Nexus.

Logs application lifecycle, HTTP requests, AI/RAG operations, and exceptions
while strictly redacting API keys, Bearer tokens, and password fields.
"""

import logging
import re
from logging.handlers import RotatingFileHandler
from pathlib import Path

_SECRET_PATTERNS = [
    (re.compile(r'gsk_[A-Za-z0-9_-]{8,}'), '[REDACTED_GROQ_KEY]'),
    (re.compile(r'jina_[A-Za-z0-9_-]{8,}'), '[REDACTED_JINA_KEY]'),
    (re.compile(r'(Bearer\s+)[A-Za-z0-9._~+/-]{8,}', re.IGNORECASE), r'\1[REDACTED_TOKEN]'),
    (
        re.compile(r'("(?:password|password_hash|token_hash|access_token|api_key)"\s*:\s*")[^"]*(")', re.IGNORECASE),
        r'\1[REDACTED]\2',
    ),
]


class SensitiveDataRedactingFilter(logging.Filter):
    """Sanitize log messages so secrets, tokens, and passwords are never written."""

    def filter(self, record: logging.LogRecord) -> bool:
        try:
            rendered = record.getMessage()
            for pattern, replacement in _SECRET_PATTERNS:
                rendered = pattern.sub(replacement, rendered)
            record.msg = rendered
            record.args = ()
        except Exception:
            pass
        return True


def configure_logging(log_dir: str | Path | None = None, level: int = logging.INFO) -> logging.Logger:
    """Configure root 'research_nexus' logger with rotating file and stream handlers."""
    logger = logging.getLogger('research_nexus')
    logger.setLevel(level)
    logger.propagate = False

    if logger.handlers:
        return logger

    formatter = logging.Formatter(
        '%(asctime)s | %(levelname)s | %(name)s | %(message)s',
        datefmt='%Y-%m-%dT%H:%M:%SZ',
    )
    redactor = SensitiveDataRedactingFilter()

    stream_handler = logging.StreamHandler()
    stream_handler.setLevel(level)
    stream_handler.setFormatter(formatter)
    stream_handler.addFilter(redactor)
    logger.addHandler(stream_handler)

    if log_dir is not None:
        target_dir = Path(log_dir)
        target_dir.mkdir(parents=True, exist_ok=True)
        file_handler = RotatingFileHandler(
            target_dir / 'research_nexus.log',
            maxBytes=2 * 1024 * 1024,
            backupCount=3,
            encoding='utf-8',
        )
        file_handler.setLevel(level)
        file_handler.setFormatter(formatter)
        file_handler.addFilter(redactor)
        logger.addHandler(file_handler)

    return logger


def get_logger(name: str = 'research_nexus') -> logging.Logger:
    return logging.getLogger(name)
