"""
order_service.py
----------------
OrderService router — /order prefix.

Endpoints:
  POST /order/create          — create a new order
  GET  /order/{order_id}      — fetch order details

Failure simulation:
  • 15% chance of 500 Internal Server Error
  •  8% chance of artificial 2.5-second delay (slow request)

trace_id is read from request.state (set by LoggingMiddleware).
"""

import asyncio
import random
import uuid

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel

router = APIRouter(prefix="/order", tags=["Order"])


class CreateOrderRequest(BaseModel):
    item: str = "widget"
    quantity: int = 1


@router.post("/create")
async def create_order(body: CreateOrderRequest, request: Request):
    """Create a new order."""
    trace_id: str = getattr(request.state, "trace_id", "unknown")

    # Simulate slow response
    if random.random() < 0.08:
        await asyncio.sleep(2.5)

    # Simulate server error
    if random.random() < 0.15:
        raise HTTPException(status_code=500, detail="Order service database error")

    order_id = str(uuid.uuid4())[:8]

    return JSONResponse(
        status_code=201,
        content={
            "status": "created",
            "service": "order",
            "trace_id": trace_id,
            "order_id": order_id,
            "item": body.item,
            "quantity": body.quantity,
        },
    )


@router.get("/{order_id}")
async def get_order(order_id: str, request: Request):
    """Fetch order details by order_id."""
    trace_id: str = getattr(request.state, "trace_id", "unknown")

    # Simulate slow response
    if random.random() < 0.08:
        await asyncio.sleep(2.5)

    # Simulate server error
    if random.random() < 0.15:
        raise HTTPException(status_code=500, detail="Order not found in database")

    return JSONResponse(
        status_code=200,
        content={
            "status": "found",
            "service": "order",
            "trace_id": trace_id,
            "order_id": order_id,
            "item": "widget",
            "quantity": random.randint(1, 10),
            "total": round(random.uniform(10.0, 500.0), 2),
        },
    )
