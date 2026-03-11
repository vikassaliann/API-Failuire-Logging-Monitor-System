"""
main.py
-------
FastAPI application entry point.

Registers:
  - LoggingMiddleware (global — intercepts every request/response)
  - AuthService router     (/auth/*)
  - OrderService router    (/order/*)
  - PaymentService router  (/payment/*)

Run:
  uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
"""

import os

from fastapi import FastAPI
from fastapi.responses import JSONResponse

from app.middleware.logging_middleware import LoggingMiddleware
from app.services import auth_service, order_service, payment_service

app = FastAPI(
    title="API Failure Logging & Monitoring System",
    description=(
        "Sample multi-service FastAPI app wired to a FluentBit → Loki → Grafana "
        "observability pipeline. Demonstrates structured JSON logging, trace_id "
        "propagation, and automatic failure detection."
    ),
    version="1.0.0",
)

# ── Middleware (must be added BEFORE routers) 
app.add_middleware(LoggingMiddleware)

# ── Routers 
app.include_router(auth_service.router)
app.include_router(order_service.router)
app.include_router(payment_service.router)


# 
# Health & root endpoints
# 
@app.get("/health", tags=["Health"])
async def health():
    """Simple health check — used by Docker Compose healthcheck."""
    return JSONResponse(
        status_code=200,
        content={
            "status": "healthy",
            "service": os.getenv("SERVICE_NAME", "api-gateway"),
        },
    )


@app.get("/", tags=["Root"])
async def root():
    """API root — lists available service endpoints."""
    return JSONResponse(
        status_code=200,
        content={
            "message": "API Failure Logging & Monitoring System",
            "services": {
                "auth": [
                    "POST /auth/login",
                    "GET  /auth/verify",
                ],
                "order": [
                    "POST /order/create",
                    "GET  /order/{order_id}",
                ],
                "payment": [
                    "POST /payment/process",
                    "GET  /payment/status/{payment_id}",
                ],
            },
            "docs": "/docs",
            "health": "/health",
        },
    )
