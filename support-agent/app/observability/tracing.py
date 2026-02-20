"""OpenTelemetry tracing setup with optional Phoenix export."""

from __future__ import annotations

import hashlib
import logging
from contextlib import contextmanager
from typing import Any, Generator

from opentelemetry import trace
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor, ConsoleSpanExporter

from app.config import settings

logger = logging.getLogger(__name__)

_tracer: trace.Tracer | None = None


def _is_collector_reachable() -> bool:
    """Quick check if the OTLP endpoint is listening before committing to it."""
    import socket
    from urllib.parse import urlparse

    try:
        parsed = urlparse(settings.otel_exporter_otlp_endpoint)
        host = parsed.hostname or "localhost"
        port = parsed.port or 4317
        with socket.create_connection((host, port), timeout=2):
            return True
    except (OSError, socket.timeout):
        return False


def setup_tracing() -> None:
    """Initialise OpenTelemetry tracer with OTLP or no-op exporter."""
    global _tracer

    resource = Resource.create({"service.name": "support-agent"})
    provider = TracerProvider(resource=resource)

    if _is_collector_reachable():
        try:
            from opentelemetry.exporter.otlp.proto.grpc.trace_exporter import OTLPSpanExporter
            otlp_exporter = OTLPSpanExporter(
                endpoint=settings.otel_exporter_otlp_endpoint, insecure=True
            )
            provider.add_span_processor(BatchSpanProcessor(otlp_exporter))
            logger.info("OTLP trace exporter configured: %s", settings.otel_exporter_otlp_endpoint)
        except Exception:
            logger.info("OTLP exporter import failed, tracing spans only (no export)")
    else:
        logger.info(
            "OTLP collector not reachable at %s — tracing disabled (spans are no-op). "
            "To enable, add an otel-collector service or set OTEL_EXPORTER_OTLP_ENDPOINT.",
            settings.otel_exporter_otlp_endpoint,
        )

    trace.set_tracer_provider(provider)
    _tracer = trace.get_tracer("support-agent")


def get_tracer() -> trace.Tracer:
    global _tracer
    if _tracer is None:
        setup_tracing()
        _tracer = trace.get_tracer("support-agent")
    return _tracer


def hash_session_id(session_id: str) -> str:
    """Hash session ID for safe logging."""
    return hashlib.sha256(session_id.encode()).hexdigest()[:12]


@contextmanager
def traced_operation(
    name: str,
    attributes: dict[str, Any] | None = None,
) -> Generator[trace.Span, None, None]:
    """Context manager for creating a traced span with attributes."""
    tracer = get_tracer()
    with tracer.start_as_current_span(name) as span:
        if attributes:
            for k, v in attributes.items():
                span.set_attribute(k, str(v) if not isinstance(v, (int, float, bool)) else v)
        yield span
