"""Shared API schemas."""

from __future__ import annotations

from pydantic import BaseModel, Field


class ConsentRequest(BaseModel):
    """Payload for recording explicit user consent before storing user preferences."""

    user_id: str = Field(..., min_length=1, max_length=128)
    consented: bool
    lang: str = Field("gu", min_length=2, max_length=5)


class PaginationMeta(BaseModel):
    """Pagination metadata for list endpoints."""

    total: int
    limit: int
    offset: int
    has_more: bool
