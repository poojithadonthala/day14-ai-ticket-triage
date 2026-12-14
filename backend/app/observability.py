"""OpenTelemetry tracing and JSON structured logging for the ticket API.

This module intentionally records only operational metadata. Ticket titles,
descriptions, prompts, model responses and credentials must never be added to
spans or log records.
"""

import atexit
import json
import logging
import os
from datetime import UTC, datetime

from opentelemetry import trace
from opentelemetry.exporter.otlp.proto.grpc.trace_exporter import OTLPSpanExporter
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor
from opentelemetry.trace import ProxyTracerProvider

SERVICE_NAME = "ai-ticket-triage-api"
DEFAULT_OTLP_ENDPOINT = "http://jaeger:4317"

_LOGGING_CONFIGURED = False


class JsonFormatter(logging.Formatter):
    """Format log records as single-line JSON with trace correlation fields."""

    def format(self, record: logging.LogRecord) -> str:
        payload = {
            "timestamp": datetime.fromtimestamp(
                record.created, tz=UTC
            ).isoformat(timespec="milliseconds").replace("+00:00", "Z"),
            "severity": record.levelname,
            "service": SERVICE_NAME,
            "event": getattr(record, "event", record.name),
        }

        event_fields = getattr(record, "event_fields", None)
        if event_fields:
            payload.update(event_fields)
        else:
            payload["message"] = record.getMessage()

        trace_id = getattr(record, "trace_id", None)
        span_id = getattr(record, "span_id", None)
        if trace_id:
            payload["trace_id"] = trace_id
        if span_id:
            payload["span_id"] = span_id

        if record.exc_info:
            payload["exception"] = self.formatException(record.exc_info)

        return json.dumps(payload, ensure_ascii=False, default=str)


def configure_logging() -> None:
    """Install JSON logging without disturbing handlers installed by tooling."""
    global _LOGGING_CONFIGURED
    if _LOGGING_CONFIGURED:
        return

    formatter = JsonFormatter()
    root_logger = logging.getLogger()
    root_logger.setLevel(os.getenv("LOG_LEVEL", "INFO").upper())

    for handler in root_logger.handlers:
        handler.setFormatter(formatter)
    if not root_logger.handlers:
        stream_handler = logging.StreamHandler()
        stream_handler.setFormatter(formatter)
        root_logger.addHandler(stream_handler)

    for logger_name in ("uvicorn", "uvicorn.error", "uvicorn.access"):
        for handler in logging.getLogger(logger_name).handlers:
            handler.setFormatter(formatter)

    _LOGGING_CONFIGURED = True


def configure_tracing(app) -> None:
    """Configure the OpenTelemetry SDK and instrument the FastAPI app.

    Tracing is disabled when OTEL_SDK_DISABLED is set so tests and local
    tooling can attach their own in-memory provider.
    """
    if _sdk_disabled():
        # Still install the middleware; its proxy tracer resolves against a
        # provider registered later (used by the observability tests).
        _instrument_fastapi(app)
        return

    if isinstance(trace.get_tracer_provider(), ProxyTracerProvider):
        endpoint = os.getenv("OTEL_EXPORTER_OTLP_ENDPOINT", DEFAULT_OTLP_ENDPOINT)
        resource = Resource.create(
            {
                "service.name": os.getenv("OTEL_SERVICE_NAME", SERVICE_NAME),
                "service.version": "1.1.0",
            }
        )
        provider = TracerProvider(resource=resource)
        provider.add_span_processor(
            BatchSpanProcessor(
                OTLPSpanExporter(
                    endpoint=endpoint,
                    insecure=endpoint.startswith("http://"),
                )
            )
        )
        trace.set_tracer_provider(provider)
        atexit.register(provider.shutdown)

    _instrument_fastapi(app)


def _instrument_fastapi(app) -> None:
    from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor

    FastAPIInstrumentor.instrument_app(app)


def _sdk_disabled() -> bool:
    value = os.getenv("OTEL_SDK_DISABLED", "").strip().lower()
    return value in {"1", "true", "yes", "on"}


def log_event(event: str, severity: int = logging.INFO, **fields) -> None:
    """Emit a safe structured event correlated with the active span."""
    extra = {"event": event, "event_fields": fields}

    span_context = trace.get_current_span().get_span_context()
    if span_context.is_valid:
        extra["trace_id"] = format(span_context.trace_id, "032x")
        extra["span_id"] = format(span_context.span_id, "016x")

    logging.getLogger("app.events").log(severity, event, extra=extra)
