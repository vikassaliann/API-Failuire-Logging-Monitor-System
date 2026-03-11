"""
payment_service.py
------------------
PaymentService router — /payment prefix.

Endpoints:
  POST /payment/process              — process a payment
  GET  /payment/status/{payment_id}  — fetch payment status

Failure simulation:
  • 20% chance of 500 Internal Server Error  (highest failure rate to make alerts fire)
  • 10% chance of artificial 3.5-second delay (slow request)

trace_id is read from request.state (set by LoggingMiddleware) and also
forwarded as X-Trace-ID in any downstream calls, demonstrating propagation.
"""

import asyncio
import random
import uuid

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel

router = APIRouter(prefix="/payment", tags=["Payment"])


class ProcessPaymentRequest(BaseModel):
    order_id: str = "ord-abc123"
    amount: float = 99.99
    currency: str = "USD"


@router.post("/process")
async def process_payment(body: ProcessPaymentRequest, request: Request):
    """Process a payment for a given order."""
    trace_id: str = getattr(request.state, "trace_id", "unknown")

    # Simulate slow response
    if random.random() < 0.10:
        await asyncio.sleep(3.5)

    # Simulate server error (payment gateway down)
    if random.random() < 0.20:
        raise HTTPException(
            status_code=500,
            detail="Payment gateway timeout — transaction not processed",
        )

    payment_id = str(uuid.uuid4())[:8]

    return JSONResponse(
        status_code=200,
        content={
            "status": "processed",
            "service": "payment",
            "trace_id": trace_id,
            "payment_id": payment_id,
            "order_id": body.order_id,
            "amount": body.amount,
            "currency": body.currency,
        },
    )


@router.get("/status/{payment_id}")
async def payment_status(payment_id: str, request: Request):
    """Get the status of a payment transaction."""
    trace_id: str = getattr(request.state, "trace_id", "unknown")

    # Simulate slow response
    if random.random() < 0.10:
        await asyncio.sleep(3.5)

    # Simulate server error
    if random.random() < 0.20:
        raise HTTPException(
            status_code=500,
            detail="Payment record lookup failed — storage error",
        )

    statuses = ["completed", "pending", "completed", "completed", "refunded"]

    return JSONResponse(
        status_code=200,
        content={
            "status": random.choice(statuses),
            "service": "payment",
            "trace_id": trace_id,
            "payment_id": payment_id,
            "amount": round(random.uniform(10.0, 500.0), 2),
            "currency": "USD",
        },
    )
