import json
import logging

from app.core.logging import JsonFormatter, configure_logging


def _format(record: logging.LogRecord) -> dict:
    return json.loads(JsonFormatter().format(record))


def _make_record(msg: str, level: int = logging.INFO, **extra) -> logging.LogRecord:
    record = logging.LogRecord(
        name="app.test", level=level, pathname=__file__, lineno=1, msg=msg, args=(), exc_info=None
    )
    for key, value in extra.items():
        setattr(record, key, value)
    return record


def test_json_formatter_produces_valid_json_with_core_fields():
    record = _make_record("something happened")

    body = _format(record)

    assert body["level"] == "INFO"
    assert body["logger"] == "app.test"
    assert body["message"] == "something happened"
    assert "timestamp" in body


def test_json_formatter_surfaces_extra_fields_as_top_level_keys():
    record = _make_record("request handled", method="GET", path="/health", status_code=200, duration_ms=1.23)

    body = _format(record)

    assert body["method"] == "GET"
    assert body["path"] == "/health"
    assert body["status_code"] == 200
    assert body["duration_ms"] == 1.23


def test_json_formatter_includes_exception_text_when_present():
    try:
        raise ValueError("boom")
    except ValueError:
        import sys

        record = logging.LogRecord(
            name="app.test", level=logging.ERROR, pathname=__file__, lineno=1,
            msg="failed", args=(), exc_info=sys.exc_info(),
        )

    body = _format(record)

    assert "exception" in body
    assert "ValueError: boom" in body["exception"]


def test_configure_logging_installs_a_single_json_handler():
    configure_logging("DEBUG")
    root = logging.getLogger()

    assert root.level == logging.DEBUG
    assert len(root.handlers) == 1
    assert isinstance(root.handlers[0].formatter, JsonFormatter)

    configure_logging("INFO")  # restore a sane level for any test run after this one
