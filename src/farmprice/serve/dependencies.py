"""FastAPI dependency providers for FarmPrice Advisor."""

from __future__ import annotations

from typing import Any, Optional

import pandas as pd
from fastapi import Header, HTTPException, Request

from farmprice.serve.authentication import decode_access_token


def get_store(request: Request) -> Any:
    return request.app.state.store


def get_cfg(request: Request) -> dict[str, Any]:
    return request.app.state.cfg


def get_master_df(request: Request) -> pd.DataFrame:
    df: pd.DataFrame = request.app.state.master_df
    if df.empty:
        raise HTTPException(status_code=503, detail="Market price dataset is not loaded")
    return df


def get_optional_master_df(request: Request) -> pd.DataFrame:
    return request.app.state.master_df


def get_ml_service(request: Request) -> Any:
    return request.app.state.ml_service


def get_market_service(request: Request) -> Any:
    return request.app.state.market_service


def get_notification_service(request: Request) -> Any:
    return request.app.state.notification_service


def get_nationwide_engine(request: Request) -> Any:
    return request.app.state.nationwide_engine


def resolve_request_user_id(
    user_id_param: Optional[str] = None,
    authorization: Optional[str] = Header(default=None),
    x_user_id: Optional[str] = Header(default=None),
) -> str:
    """Resolve and authorize the effective user_id from Bearer token or header/query."""
    token_user_id: Optional[str] = None
    token_role: str = "farmer"
    if authorization and authorization.lower().startswith("bearer "):
        token = authorization.split(" ", 1)[1].strip()
        claims = decode_access_token(token)
        token_user_id = str(claims["sub"])
        token_role = str(claims.get("role", "farmer"))

    if token_user_id:
        if user_id_param and user_id_param != token_user_id and token_role != "admin":
            raise HTTPException(status_code=403, detail="Access denied for requested user")
        if x_user_id and x_user_id != token_user_id and token_role != "admin":
            raise HTTPException(status_code=403, detail="Access denied for requested user")
        return user_id_param or token_user_id

    if x_user_id and user_id_param and x_user_id != user_id_param:
        raise HTTPException(status_code=403, detail="Access denied for requested user")

    resolved = user_id_param or x_user_id
    if not resolved:
        raise HTTPException(status_code=401, detail="User identification or Bearer token required")
    return resolved
