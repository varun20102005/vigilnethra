"""
VigilNetra Unit Tests - Structured Logging, Secret Redaction, and JSON Formatting.
"""

import os
import logging
from app.utils.logger import SecretRedactionFilter, JSONFormatter, setup_logger


def test_secret_redaction_filter():
    redaction_filter = SecretRedactionFilter()

    record = logging.LogRecord(
        name="TestLogger",
        level=logging.INFO,
        pathname="test.py",
        lineno=10,
        msg="Connecting with api_key='sk_live_secret123' and password='my_secret_pass'",
        args=(),
        exc_info=None
    )

    redaction_filter.filter(record)
    assert "[REDACTED]" in record.msg
    assert "sk_live_secret123" not in record.msg
    assert "my_secret_pass" not in record.msg


def test_json_formatter():
    formatter = JSONFormatter()
    record = logging.LogRecord(
        name="VigilNetra.AI",
        level=logging.WARNING,
        pathname="test.py",
        lineno=42,
        msg="Accident hazard detected: FIRE",
        args=(),
        exc_info=None
    )

    output = formatter.format(record)
    assert '"level": "WARNING"' in output
    assert '"logger": "VigilNetra.AI"' in output
    assert '"message": "Accident hazard detected: FIRE"' in output


def test_setup_logger_creation(tmp_path):
    log_file = tmp_path / "test.log"
    json_log = tmp_path / "test.json.log"

    test_logger = setup_logger("TestModule", log_file=str(log_file), json_log_file=str(json_log))
    test_logger.info("Test log entry")

    assert os.path.exists(log_file)
    assert os.path.exists(json_log)
