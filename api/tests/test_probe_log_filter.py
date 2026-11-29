"""Probe access-log filter: health and model probes stay quiet, API traffic stays visible."""

import logging

from app.main import _ProbeAccessLogFilter


def _record(message: str) -> logging.LogRecord:
    return logging.LogRecord(
        name="uvicorn.access",
        level=logging.INFO,
        pathname=__name__,
        lineno=0,
        msg=message,
        args=(),
        exc_info=None,
    )


def test_health_probe_is_silenced() -> None:
    record = _record('127.0.0.1:57933 - "GET /health HTTP/1.1" 200 OK')
    assert _ProbeAccessLogFilter().filter(record) is False


def test_models_probe_is_silenced() -> None:
    record = _record('127.0.0.1:57933 - "GET /v1/models HTTP/1.1" 404 Not Found')
    assert _ProbeAccessLogFilter().filter(record) is False


def test_api_traffic_still_logged() -> None:
    record = _record('127.0.0.1:60811 - "POST /api/checks HTTP/1.1" 201 Created')
    assert _ProbeAccessLogFilter().filter(record) is True
