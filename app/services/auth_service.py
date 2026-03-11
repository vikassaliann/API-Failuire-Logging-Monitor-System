"""
auth_service.py
---------------
AuthService router — /auth prefix.

Endpoints:
  POST /auth/login   — authenticate a user (simulates occasional failures)
  GET  /auth/verify  — verify a JWT token

Failure simulation:
  • 10% chance of 500 Internal Server Error
  •  5% chance of artificial 3-second delay (slow request)

trace_id is read from request.state (set by LoggingMiddleware) and
echoed back in the response body so callers can correlate logs.
"""

import asyncio
import random

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel

router = APIRouter(prefix="/auth", tags=["Auth"])


class LoginRequest(BaseModel):
    username: str = "demo_user"
    password: str = "secret"


@router.post("/login")
async def login(body: LoginRequest, request: Request):
    """Authenticate a user and return a mock JWT token."""
    trace_id: str = getattr(request.state, "trace_id", "unknown")

    # Simulate slow response
    if random.random() < 0.05:
        await asyncio.sleep(3.0)

    # Simulate server error
    if random.random() < 0.10:
        raise HTTPException(status_code=500, detail="Auth service internal error")

    return JSONResponse(
        status_code=200,
        content={
            "status": "success",
            "service": "auth",
            "trace_id": trace_id,
            "token": f"mock-jwt-{trace_id[:8]}",
            "user": body.username,
        },
    )


@router.get("/verify")
async def verify(request: Request):
    """Verify a mock JWT token."""
    trace_id: str = getattr(request.state, "trace_id", "unknown")

    # Simulate slow response
    if random.random() < 0.05:
        await asyncio.sleep(3.0)

    # Simulate server error
    if random.random() < 0.10:
        raise HTTPException(status_code=500, detail="Token verification failed")

    return JSONResponse(
        status_code=200,
        content={
            "status": "valid",
            "service": "auth",
            "trace_id": trace_id,
            "user_id": f"user-{random.randint(1000, 9999)}",
        },
    )
