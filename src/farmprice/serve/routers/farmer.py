"""Farmer onboarding, authentication, and profile endpoints."""

from __future__ import annotations

from typing import Any, Optional

from fastapi import APIRouter, Depends, Header, HTTPException, Query

from farmprice.intelligence.alerts import AlertPreferences
from farmprice.serve.authentication import (
    create_access_token,
    hash_password,
    verify_api_key,
    verify_password,
)
from farmprice.serve.dependencies import (
    get_cfg,
    get_notification_service,
    get_store,
    resolve_request_user_id,
)
from farmprice.serve.schemas.farmer import (
    AuthTokenResponse,
    FarmerLoginRequest,
    FarmerProfileUpdateRequest,
    FarmerRegisterRequest,
)

router = APIRouter(prefix="/api/v1/farmer", tags=["Farmer Onboarding & Profile"])


@router.post("/register", dependencies=[Depends(verify_api_key)])
def register_farmer(
    payload: FarmerRegisterRequest,
    store: Any = Depends(get_store),
    cfg: dict[str, Any] = Depends(get_cfg),
    notification_service: Any = Depends(get_notification_service),
) -> dict[str, Any]:
    if not payload.consent_given:
        raise HTTPException(
            status_code=400,
            detail="Explicit farmer consent is required before storing personal data",
        )
    if not hasattr(store, "save_farmer_profile"):
        raise HTTPException(
            status_code=501, detail="Farmer profile persistence requires DatabaseStore"
        )

    pw_hash = hash_password(payload.password) if payload.password else None
    store.save_consent(
        user_id=payload.user_id,
        consented=True,
        lang=payload.preferred_language,
        consent_type="onboarding_and_data",
    )
    user_info = store.create_or_update_user(
        user_id=payload.user_id,
        display_name=payload.display_name,
        phone_or_email=payload.phone_or_email,
        password_hash=pw_hash,
        role="farmer",
    )
    profile = store.save_farmer_profile(
        user_id=payload.user_id,
        preferred_language=payload.preferred_language,
        district=payload.district,
        preferred_markets=payload.preferred_markets,
        crops_grown=payload.crops_grown,
        onboarding_completed=True,
    )

    if payload.enable_notifications and payload.crops_grown and payload.preferred_markets:
        prefs = AlertPreferences.from_config(
            user_id=payload.user_id,
            crop=payload.crops_grown[0],
            market=payload.preferred_markets[0],
            cfg=cfg,
            lang=payload.preferred_language,
            channel=payload.notification_channel,
            consent_given=True,
            enabled=True,
        )
        notification_service.subscribe(
            store=store,
            prefs=prefs,
            channel_target=payload.channel_target,
        )

    token = create_access_token(user_id=payload.user_id, role=user_info["role"])
    return {
        "status": "registered",
        "access_token": token,
        "token_type": "bearer",
        "profile": {**profile, "display_name": user_info.get("display_name"), "consented": True},
    }


@router.post("/login", response_model=AuthTokenResponse)
def login_farmer(
    payload: FarmerLoginRequest,
    store: Any = Depends(get_store),
) -> AuthTokenResponse:
    if not hasattr(store, "get_user_by_identifier"):
        raise HTTPException(status_code=501, detail="Authentication requires DatabaseStore")
    user = store.get_user_by_identifier(payload.identifier)
    if not user or not user.get("password_hash"):
        raise HTTPException(status_code=401, detail="Invalid credentials")
    if not verify_password(payload.password, user["password_hash"]):
        raise HTTPException(status_code=401, detail="Invalid credentials")
    if not user.get("is_active", True):
        raise HTTPException(status_code=403, detail="User account is inactive")

    token = create_access_token(user_id=user["user_id"], role=user.get("role", "farmer"))
    return AuthTokenResponse(
        access_token=token,
        user_id=user["user_id"],
        role=user.get("role", "farmer"),
    )


@router.get("/profile", dependencies=[Depends(verify_api_key)])
def get_farmer_profile(
    user_id: Optional[str] = Query(default=None, min_length=1),
    authorization: Optional[str] = Header(default=None),
    x_user_id: Optional[str] = Header(default=None),
    store: Any = Depends(get_store),
) -> dict[str, Any]:
    resolved_uid = resolve_request_user_id(
        user_id_param=user_id,
        authorization=authorization,
        x_user_id=x_user_id,
    )
    if not store.get_consent(resolved_uid):
        raise HTTPException(status_code=403, detail="User consent required to access profile")
    if not hasattr(store, "get_farmer_profile"):
        raise HTTPException(status_code=501, detail="Profile storage requires DatabaseStore")
    profile = store.get_farmer_profile(resolved_uid)
    if profile is None:
        raise HTTPException(status_code=404, detail="Farmer profile not found")
    return profile


@router.put("/profile", dependencies=[Depends(verify_api_key)])
def update_farmer_profile(
    payload: FarmerProfileUpdateRequest,
    user_id: Optional[str] = Query(default=None, min_length=1),
    authorization: Optional[str] = Header(default=None),
    x_user_id: Optional[str] = Header(default=None),
    store: Any = Depends(get_store),
) -> dict[str, Any]:
    resolved_uid = resolve_request_user_id(
        user_id_param=user_id or payload.user_id,
        authorization=authorization,
        x_user_id=x_user_id,
    )
    if not store.get_consent(resolved_uid):
        raise HTTPException(status_code=403, detail="Explicit consent required to update profile")
    if not hasattr(store, "save_farmer_profile"):
        raise HTTPException(status_code=501, detail="Profile storage requires DatabaseStore")

    existing = store.get_farmer_profile(resolved_uid) or {}
    if payload.display_name is not None:
        store.create_or_update_user(user_id=resolved_uid, display_name=payload.display_name)

    updated = store.save_farmer_profile(
        user_id=resolved_uid,
        preferred_language=payload.preferred_language or existing.get("preferred_language", "gu"),
        district=payload.district if payload.district is not None else existing.get("district"),
        preferred_markets=(
            payload.preferred_markets
            if payload.preferred_markets is not None
            else existing.get("preferred_markets", [])
        ),
        crops_grown=(
            payload.crops_grown
            if payload.crops_grown is not None
            else existing.get("crops_grown", [])
        ),
        onboarding_completed=(
            payload.onboarding_completed
            if payload.onboarding_completed is not None
            else existing.get("onboarding_completed", True)
        ),
        vehicle_type=payload.vehicle_type,
        storage_available=payload.storage_available,
        storage_capacity_quintals=payload.storage_capacity_quintals,
        storage_cost_per_quintal_per_week=payload.storage_cost_per_quintal_per_week,
    )
    return {"status": "updated", "profile": store.get_farmer_profile(resolved_uid) or updated}
