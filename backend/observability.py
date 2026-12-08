import logging
import os
from contextlib import contextmanager

_logger = logging.getLogger("x-cv")

OBSERVABILITY_ENABLED = os.getenv("OBSERVABILITY_ENABLED", "true").lower() not in {"0", "false", "no"}

try:
    from prometheus_client import REGISTRY, Counter, Gauge, Histogram
    from prometheus_fastapi_instrumentator import Instrumentator
except Exception:  # pragma: no cover
    REGISTRY = None
    Counter = Gauge = Histogram = Instrumentator = None


def _metric(factory, name, documentation, labels=(), **kwargs):
    if factory is None:
        class _Noop:
            def labels(self, **_): return self
            def inc(self, *_): return None
            def observe(self, *_): return None
            def set(self, *_): return None
        return _Noop()
    if REGISTRY is not None and name in getattr(REGISTRY, "_names_to_collectors", {}):
        return REGISTRY._names_to_collectors[name]
    try:
        return factory(name, documentation, labels, **kwargs) if labels else factory(name, documentation, **kwargs)
    except ValueError:
        if REGISTRY is not None and name in getattr(REGISTRY, "_names_to_collectors", {}):
            return REGISTRY._names_to_collectors[name]
        raise


# --- Prometheus metrics (low-cardinality labels only) ---
DETECT_REQUESTS = _metric(Counter, "app_detect_requests_total", "Total detect requests by outcome.", ["status"])
DETECT_INFERENCE_SECONDS = _metric(
    Histogram,
    "app_detect_inference_seconds",
    "YOLO inference duration in seconds.",
    buckets=(0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1, 2, 5, 10, 30),
)
DETECTION_EVENTS = _metric(Counter, "app_detection_events_total", "Detection events created by type.", ["event_type"])
ALERTS_CREATED = _metric(Counter, "app_alerts_total", "Alerts created by type.", ["alert_type"])
CAMERA_ACTIVE = _metric(Gauge, "app_camera_active", "Number of active camera streams.")
CAMERA_OPERATIONS = _metric(Counter, "app_camera_operations_total", "Camera operations by action and status.", ["action", "status"])
AUTH_LOGINS = _metric(Counter, "app_auth_logins_total", "Login attempts by status.", ["status"])
DB_ERRORS = _metric(Counter, "app_db_errors_total", "Database/API client errors by operation.", ["operation"])


class _TraceContextFilter(logging.Filter):
    def filter(self, record):
        if not hasattr(record, "otelTraceID"):
            record.otelTraceID = "0"
        if not hasattr(record, "otelSpanID"):
            record.otelSpanID = "0"
        return True


def _configure_logging():
    level = os.getenv("LOG_LEVEL", "INFO").upper()
    handler = logging.StreamHandler()
    handler.setFormatter(
        logging.Formatter(
            "%(asctime)s %(levelname)s [%(name)s] %(message)s trace_id=%(otelTraceID)s span_id=%(otelSpanID)s"
        )
    )
    handler.addFilter(_TraceContextFilter())
    root = logging.getLogger()
    if not root.handlers:
        root.addHandler(handler)
    else:
        for h in root.handlers:
            h.addFilter(_TraceContextFilter())
    root.setLevel(level)


def _setup_tracing(app):
    endpoint = os.getenv("OTEL_EXPORTER_OTLP_ENDPOINT", "").strip()
    if not endpoint:
        _logger.info("OTEL_EXPORTER_OTLP_ENDPOINT not set; tracing disabled")
        return None

    try:
        from opentelemetry import trace
        from opentelemetry.exporter.otlp.proto.grpc.trace_exporter import OTLPSpanExporter
        from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor
        from opentelemetry.instrumentation.httpx import HTTPXClientInstrumentor
        from opentelemetry.instrumentation.logging import LoggingInstrumentor
        from opentelemetry.sdk.resources import Resource
        from opentelemetry.sdk.trace import TracerProvider
        from opentelemetry.sdk.trace.export import BatchSpanProcessor

        service_name = os.getenv("OTEL_SERVICE_NAME", "x-cv")
        resource = Resource.create(
            {
                "service.name": service_name,
                "deployment.environment": os.getenv("DEPLOYMENT_ENV", "prod"),
            }
        )
        provider = TracerProvider(resource=resource)
        insecure = os.getenv("OTEL_EXPORTER_OTLP_INSECURE", "true").lower() in {"1", "true", "yes"}
        exporter = OTLPSpanExporter(endpoint=endpoint, insecure=insecure)
        provider.add_span_processor(BatchSpanProcessor(exporter))
        trace.set_tracer_provider(provider)

        LoggingInstrumentor().instrument(set_logging_format=False)
        HTTPXClientInstrumentor().instrument()
        FastAPIInstrumentor.instrument_app(
            app,
            tracer_provider=provider,
            excluded_urls="health,metrics",
        )
        _logger.info("OpenTelemetry tracing enabled (endpoint=%s)", endpoint)
        return trace.get_tracer("x-cv")
    except Exception:
        _logger.exception("Failed to initialize tracing; continuing without traces")
        return None


def _setup_metrics(app):
    if Instrumentator is None:
        _logger.warning("prometheus-fastapi-instrumentator not installed; /metrics disabled")
        return
    instrumentator = Instrumentator(
        should_group_status_codes=False,
        should_ignore_untemplated=True,
        should_respect_env_var=False,
        excluded_handlers=["/health", "/metrics"],
        env_var_name="ENABLE_METRICS",
    )
    instrumentator.instrument(app).expose(app, endpoint="/metrics", include_in_schema=False)
    _logger.info("Prometheus metrics enabled at /metrics")


_tracer = None


def get_tracer():
    return _tracer


@contextmanager
def start_span(name: str, attributes: dict | None = None):
    tracer = get_tracer()
    if tracer is None:
        yield None
        return
    with tracer.start_as_current_span(name) as span:
        if attributes:
            for k, v in attributes.items():
                try:
                    span.set_attribute(k, v)
                except Exception:
                    pass
        yield span


def setup_observability(app):
    global _tracer
    _configure_logging()
    if not OBSERVABILITY_ENABLED:
        _logger.info("Observability disabled by OBSERVABILITY_ENABLED")
        return
    _setup_metrics(app)
    _tracer = _setup_tracing(app)
