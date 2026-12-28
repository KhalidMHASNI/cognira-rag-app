"""API key authentication middleware."""

from __future__ import annotations

import hashlib

from fastapi import Request
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse

from app.models.db import async_session


def _hash_key(key: str) -> str:
    return hashlib.sha256(key.encode()).hexdigest()


class ApiKeyMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        auth = request.headers.get("Authorization", "")
        if auth.startswith("Bearer "):
            token = auth[7:]
            if token and not token.startswith("sk-"):
                from sqlalchemy import select

                from app.models.database import ApiKey

                key_hash = _hash_key(token)
                async with async_session() as db:
                    result = await db.execute(
                        select(ApiKey).where(ApiKey.key_hash == key_hash, ApiKey.is_active == True)
                    )
                    api_key = result.scalar_one_or_none()
                    if not api_key:
                        return JSONResponse({"detail": "Invalid API key"}, status_code=401)
                    request.state.api_key = api_key
        return await call_next(request)
