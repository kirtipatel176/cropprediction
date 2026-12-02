"""Notification subscriptions, preferences, history, and messaging bot webhooks."""

from __future__ import annotations

import os
from typing import Any, Optional

from fastapi import APIRouter, Depends, Header, HTTPException, Query
from fastapi.responses import PlainTextResponse

from farmprice.intelligence.alerts import ALERT_TYPES, AlertPreferences
from farmprice.serve.authentication import verify_api_key
from farmprice.serve.bot import handle_bot_message
from farmprice.serve.dependencies import (
    get_notification_service,
    get_store,
    resolve_request_user_id,
)
from farmprice.serve.schemas.notifications import (
    AlertPreferencesUpdateRequest,
    AlertSubscribeRequest,
)

router = APIRouter(tags=["Notifications & Alerts"])


def _subscribe_impl(
    payload: AlertSubscribeRequest,
    store: Any,
    notification_service: Any,
) -> dict[str, Any]:
    if not payload.consent_given:
        raise HTTPException(
            status_code=400, detail="Explicit farmer consent is required to subscribe to alerts"
        )
    enabled_types = (
        [t for t in payload.enabled_alert_types if t in ALERT_TYPES]
        if payload.enabled_alert_types is not None
        else list(ALERT_TYPES)
    )
    prefs = AlertPreferences(
        user_id=payload.user_id,
        crop=payload.crop,
        market=payload.market,
        lang=payload.lang,
        channel=payload.channel,
        consent_given=True,
        enabled=payload.enabled,
        price_increase_pct=payload.price_increase_pct,
        price_decrease_pct=payload.price_decrease_pct,
        better_mandi_net_gain_pct=payload.better_mandi_net_gain_pct,
        high_uncertainty_width_pct=payload.high_uncertainty_width_pct,
        stale_days=payload.stale_days,
        cooldown_hours=payload.cooldown_hours,
        enabled_alert_types=enabled_types,
    )
    notification_service.subscribe(
        store=store,
        prefs=prefs,
        channel_target=payload.channel_target,
    )
    return {
        "status": "subscribed",
        "crop": prefs.crop,
        "market": prefs.market,
        "channel": prefs.channel,
        "lang": prefs.lang,
        "enabled": prefs.enabled,
        "enabled_alert_types": prefs.enabled_alert_types,
    }


def _update_preferences_impl(
    payload: AlertPreferencesUpdateRequest,
    store: Any,
    notification_service: Any,
) -> dict[str, Any]:
    if not store.get_consent(payload.user_id):
        raise HTTPException(
            status_code=403,
            detail="Explicit farmer consent is required before updating preferences",
        )
    try:
        updated = notification_service.update_preferences(
            store=store,
            user_id=payload.user_id,
            updates=payload.model_dump(exclude_none=True),
        )
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return {
        "status": "updated",
        "crop": updated["crop"],
        "market": updated["market"],
        "channel": updated["channel"],
        "lang": updated["lang"],
        "enabled": updated["enabled"],
        "enabled_alert_types": updated.get("enabled_alert_types", list(ALERT_TYPES)),
    }


# Phase 5 Notification APIs
@router.post("/api/v1/notifications/subscribe", dependencies=[Depends(verify_api_key)])
def notifications_subscribe(
    payload: AlertSubscribeRequest,
    store: Any = Depends(get_store),
    notification_service: Any = Depends(get_notification_service),
) -> dict[str, Any]:
    return _subscribe_impl(payload, store, notification_service)


@router.get("/api/v1/notifications/history", dependencies=[Depends(verify_api_key)])
def notifications_history(
    user_id: Optional[str] = Query(default=None, min_length=1),
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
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
        raise HTTPException(
            status_code=403, detail="User consent required to access notification history"
        )
    if hasattr(store, "get_notification_history"):
        items, total = store.get_notification_history(
            user_id=resolved_uid, limit=limit, offset=offset
        )
        return {"total": total, "limit": limit, "offset": offset, "items": items}
    return {"total": 0, "limit": limit, "offset": offset, "items": []}


@router.get("/api/v1/notifications/preferences", dependencies=[Depends(verify_api_key)])
def notifications_get_preferences(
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
        raise HTTPException(status_code=403, detail="User consent required")
    sub = (
        store.get_alert_subscription(resolved_uid)
        if hasattr(store, "get_alert_subscription")
        else None
    )
    if sub is None:
        raise HTTPException(status_code=404, detail="No notification preferences found")
    return {k: v for k, v in sub.items() if k != "user_id"}


@router.put("/api/v1/notifications/preferences", dependencies=[Depends(verify_api_key)])
def notifications_put_preferences(
    payload: AlertPreferencesUpdateRequest,
    store: Any = Depends(get_store),
    notification_service: Any = Depends(get_notification_service),
) -> dict[str, Any]:
    return _update_preferences_impl(payload, store, notification_service)


# Backward-compatible Phase 4 Alert APIs
@router.post("/api/v1/alerts/subscribe", dependencies=[Depends(verify_api_key)])
def alerts_subscribe_endpoint(
    payload: AlertSubscribeRequest,
    store: Any = Depends(get_store),
    notification_service: Any = Depends(get_notification_service),
) -> dict[str, Any]:
    return _subscribe_impl(payload, store, notification_service)


@router.post("/api/v1/alerts/preferences", dependencies=[Depends(verify_api_key)])
def alerts_preferences_endpoint(
    payload: AlertPreferencesUpdateRequest,
    store: Any = Depends(get_store),
    notification_service: Any = Depends(get_notification_service),
) -> dict[str, Any]:
    return _update_preferences_impl(payload, store, notification_service)


# Telegram & WhatsApp Bot Webhooks
@router.post("/api/v1/bot/telegram/webhook", tags=["Messaging Bots"])
def telegram_webhook(update: dict[str, Any], store: Any = Depends(get_store)) -> dict[str, Any]:
    msg = update.get("message") or {}
    chat = msg.get("chat") or {}
    chat_id = str(chat.get("id") or "")
    text = str(msg.get("text") or "")
    if not chat_id:
        return {"ok": False, "reply": "Missing chat id"}
    reply = handle_bot_message(user_id=f"tg_{chat_id}", text=text, store=store)
    return {"ok": True, "chat_id": chat_id, "reply": reply}


@router.get("/api/v1/bot/whatsapp/webhook", tags=["Messaging Bots"])
def whatsapp_verify(
    hub_mode: Optional[str] = Query(default=None, alias="hub.mode"),
    hub_verify_token: Optional[str] = Query(default=None, alias="hub.verify_token"),
    hub_challenge: Optional[str] = Query(default=None, alias="hub.challenge"),
) -> PlainTextResponse:
    expected = os.getenv("WHATSAPP_VERIFY_TOKEN", "").strip()
    if hub_mode == "subscribe" and expected and hub_verify_token == expected and hub_challenge:
        return PlainTextResponse(content=hub_challenge, status_code=200)
    raise HTTPException(status_code=403, detail="WhatsApp verification failed")


@router.post("/api/v1/bot/whatsapp/webhook", tags=["Messaging Bots"])
def whatsapp_webhook(payload: dict[str, Any], store: Any = Depends(get_store)) -> dict[str, Any]:
    entries = payload.get("entry") or []
    replies: list[dict[str, str]] = []
    for entry in entries:
        for change in entry.get("changes", []):
            val = change.get("value") or {}
            for msg in val.get("messages", []):
                sender = str(msg.get("from") or "")
                body = str((msg.get("text") or {}).get("body") or "")
                if sender:
                    reply = handle_bot_message(user_id=f"wa_{sender}", text=body, store=store)
                    replies.append({"to": sender, "reply": reply})
    return {"ok": True, "processed": len(replies), "replies": replies}
