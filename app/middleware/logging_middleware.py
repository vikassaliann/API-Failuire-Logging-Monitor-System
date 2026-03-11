"""
logging_middleware.py
---------------------
Starlette/FastAPI middleware that automatically logs every HTTP request and
response as structured JSON using python-json-logger.

Features:
  - Auto-generates a UUID4 trace_id per request (or reads X-Trace-ID header)
  - Propagates trace_id back in the X-Trace-ID response header
  - Logs: timestamp, service, endpoint, method, status_code, response_time_ms,
           trace_id, error_message, failed flag
  - Flags a request as FAILED when:
      • status_code >= 500
      • response_time_ms > SLOW_RESPONSE_THRESHOLD_MS (env var, default 2000)
  - Resolves service name from request path (/auth, /order, /payment)
  - Writes to stdout AND a rotating file at LOG_DIR/<service>.log
"""

import logging
import os
import time
import uuid
from logging.handlers import RotatingFileHandler

from pythonjsonlogger import jsonlogger
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response

SERVICE_NAME: str = os.getenv("SERVICE_NAME", "api-gateway")
SLOW_THRESHOLD_MS: int = int(os.getenv("SLOW_RESPONSE_THRESHOLD_MS", "2000"))
LOG_DIR: str = os.getenv("LOG_DIR", "/app/logs")


def _build_logger() -> logging.Logger:
    """Build and return a JSON logger writing to stdout + rotating file."""
    logger = logging.getLogger("api.access")
    logger.setLevel(logging.DEBUG)

    if logger.handlers:
        return logger  # already configured (e.g. module hot-reload)

    formatter = jsonlogger.JsonFormatter(
        fmt="%(asctime)s %(name)s %(levelname)s %(message)s",
        datefmt="%Y-%m-%dT%H:%M:%S",
        rename_fields={"asctime": "timestamp", "levelname": "level"},
    )

    # ── stdout handler ──
    stream_handler = logging.StreamHandler()
    stream_handler.setFormatter(formatter)
    logger.addHandler(stream_handler)

    # ── rotating file handler ──
    os.makedirs(LOG_DIR, exist_ok=True)
    log_file = os.path.join(LOG_DIR, f"{SERVICE_NAME}.log")
    file_handler = RotatingFileHandler(
        log_file,
        maxBytes=10 * 1024 * 1024,  # 10 MB
        backupCount=5,
        encoding="utf-8",
    )
    file_handler.setFormatter(formatter)
    logger.addHandler(file_handler)

    return logger


logger = _build_logger()


def _resolve_service(path: str) -> str:
    """
    Derive a low-cardinality service label from the request path.
    Falls back to the SERVICE_NAME env var for unknown paths (e.g. /health).
    """
    if path.startswith("/auth"):
        return "auth"
    elif path.startswith("/order"):
        return "order"
    elif path.startswith("/payment"):
        return "payment"
    else:
        return SERVICE_NAME


class LoggingMiddleware(BaseHTTPMiddleware):
    """
    Middleware that wraps every request/response cycle with structured JSON logging.

    Usage (in FastAPI app):
        from app.middleware.logging_middleware import LoggingMiddleware
        app.add_middleware(LoggingMiddleware)
    """

    async def dispatch(self, request: Request, call_next) -> Response:
        # ── 1. Resolve / generate trace_id 
        trace_id: str = request.headers.get("X-Trace-ID") or str(uuid.uuid4())

        # Stash trace_id in request state so service handlers can read it
        request.state.trace_id = trace_id

        # ── 2. Resolve service name from path 
        service: str = _resolve_service(str(request.url.path))

        # ── 3. Timer start 
        start_ns = time.perf_counter_ns()

        # ── 4. Call downstream handler 
        error_message: str = ""
        try:
            response: Response = await call_next(request)
        except Exception as exc:  # noqa: BLE001
            error_message = str(exc)
            response = Response("Internal Server Error", status_code=500)

        # ── 5. Compute elapsed time 
        elapsed_ms: float = (time.perf_counter_ns() - start_ns) / 1_000_000

        # ── 6. Failure detection 
        is_slow = elapsed_ms > SLOW_THRESHOLD_MS
        is_error = response.status_code >= 500
        failed = is_error or is_slow

        # ── 7. Emit structured log 
        log_record = {
            "service": service,
            "endpoint": str(request.url.path),
            "method": request.method,
            "status_code": response.status_code,
            "response_time_ms": round(elapsed_ms, 2),
            "trace_id": trace_id,
            "failed": failed,
            "slow_request": is_slow,
            "error_message": error_message,
        }

        if failed:
            logger.error("request completed", extra=log_record)
        else:
            logger.info("request completed", extra=log_record)

        # ── 8. Propagate trace_id to caller 
        response.headers["X-Trace-ID"] = trace_id

        return response