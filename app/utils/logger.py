import os
import json
import re
import logging
from logging.handlers import RotatingFileHandler, TimedRotatingFileHandler
from datetime import datetime, timezone
from app.config.settings import settings


class SecretRedactionFilter(logging.Filter):
    """Filters out API keys, tokens, passwords, and sensitive credentials from log output."""

    SECRET_PATTERNS = [
        re.compile(r"(api[_-]?key\s*[:=]\s*)(['\"]?[A-Za-z0-9_\-]+['\"]?)", re.IGNORECASE),
        re.compile(r"(secret\s*[:=]\s*)(['\"]?[A-Za-z0-9_\-]+['\"]?)", re.IGNORECASE),
        re.compile(r"(password\s*[:=]\s*)(['\"]?[^\s'\"]+['\"]?)", re.IGNORECASE),
        re.compile(r"(token\s*[:=]\s*)(['\"]?[A-Za-z0-9_\.\-]+['\"]?)", re.IGNORECASE),
    ]

    def filter(self, record: logging.LogRecord) -> bool:
        if isinstance(record.msg, str):
            for pattern in self.SECRET_PATTERNS:
                record.msg = pattern.sub(r"\1[REDACTED]", record.msg)
        return True


class JSONFormatter(logging.Formatter):
    """Formats log statements into machine-readable JSON objects."""

    def format(self, record: logging.LogRecord) -> str:
        log_obj = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
            "file": record.filename,
            "line": record.lineno,
        }
        if record.exc_info:
            log_obj["exception"] = self.formatException(record.exc_info)
        return json.dumps(log_obj)


def setup_logger(name: str = "VigilNetra", log_file: str = "logs/vigilnetra.log", json_log_file: str = "logs/vigilnetra.json.log") -> logging.Logger:
    """Configures structured logger with console, 10MB rotating file, and JSON daily log output."""
    os.makedirs(os.path.dirname(log_file), exist_ok=True)

    logger = logging.getLogger(name)
    logger.setLevel(getattr(logging, settings.LOG_LEVEL.upper(), logging.INFO))

    if not logger.handlers:
        redaction_filter = SecretRedactionFilter()

        # Console Handler
        c_handler = logging.StreamHandler()
        c_format = logging.Formatter('%(asctime)s [%(levelname)s] %(name)s: %(message)s')
        c_handler.setFormatter(c_format)
        c_handler.addFilter(redaction_filter)
        logger.addHandler(c_handler)

        # Standard Rotating File Handler (Max 10MB, 5 backups)
        r_handler = RotatingFileHandler(log_file, maxBytes=10 * 1024 * 1024, backupCount=5, encoding='utf-8')
        r_format = logging.Formatter('%(asctime)s [%(levelname)s] %(name)s (%(filename)s:%(lineno)d): %(message)s')
        r_handler.setFormatter(r_format)
        r_handler.addFilter(redaction_filter)
        logger.addHandler(r_handler)

        # Daily Timed Rotating JSON File Handler
        json_handler = TimedRotatingFileHandler(json_log_file, when="midnight", interval=1, backupCount=7, encoding='utf-8')
        json_handler.setFormatter(JSONFormatter())
        json_handler.addFilter(redaction_filter)
        logger.addHandler(json_handler)

    return logger


logger = setup_logger()
