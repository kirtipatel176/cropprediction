"""Messaging bot handler (Telegram & WhatsApp Business Cloud API)."""

from __future__ import annotations

import logging
import os
from typing import Any, Optional, Protocol

import requests

from farmprice.advice.messages import render_message
from farmprice.intelligence.alerts import AlertRecord

logger = logging.getLogger(__name__)


class BotStore(Protocol):
    def get_advice(self, crop: str, market: str, horizon: int) -> Optional[dict[str, Any]]: ...

    def save_consent(self, user_id: str, consented: bool, lang: str) -> None: ...

    def get_consent(self, user_id: str) -> bool: ...


def handle_bot_message(
    user_id: str,
    text: str,
    store: BotStore,
    crop: Optional[str] = None,
    market: Optional[str] = None,
    lang: str = "gu",
    horizon: int = 7,
) -> str:
    """Process an incoming bot message, enforcing consent and supporting opt-out."""
    normalized = text.strip().lower()

    if normalized in {"/start", "start", "hi", "hello", "નમસ્તે"}:
        if lang == "gu":
            return (
                "FarmPrice Advisor માં આપનું સ્વાગત છે. પાકના ભાવ અને સલાહ મેળવવા માટે "
                "'AGREE' લખીને સંમતિ આપો, અથવા 'STOP' લખીને સૂચનાઓ બંધ કરી શકો છો."
            )
        return (
            "Welcome to FarmPrice Advisor. Reply 'AGREE' to consent to receiving crop price "
            "guidance, then select your crop and market."
        )

    if normalized in {"stop", "unsubscribe", "/stop", "optout"}:
        store.save_consent(user_id=user_id, consented=False, lang=lang)
        if hasattr(store, "get_alert_subscription") and hasattr(store, "save_alert_subscription"):
            existing = store.get_alert_subscription(user_id)
            if existing:
                existing["enabled"] = False
                existing["consent_given"] = False
                store.save_alert_subscription(existing)
        return (
            "તમારી સૂચનાઓ બંધ કરવામાં આવી છે."
            if lang == "gu"
            else "You have been unsubscribed from notifications."
        )

    if normalized in {"agree", "yes", "consent", "સંમત"}:
        store.save_consent(user_id=user_id, consented=True, lang=lang)
        return "Consent recorded. Send crop and market to get price guidance."

    if not store.get_consent(user_id):
        return "Please reply 'AGREE' to give consent before we process your request."

    if not crop or not market:
        tokens = text.strip().split()
        if len(tokens) >= 2:
            crop = crop or tokens[0]
            market = market or " ".join(tokens[1:])
        else:
            return "Please specify both crop and market."

    row: Optional[dict[str, Any]] = store.get_advice(crop=crop, market=market, horizon=horizon)
    if row is None:
        return f"No advice available yet for {crop} at {market} ({horizon}d)."

    return str(render_message(row, lang=lang)["message"])


def send_telegram_alert(
    chat_id: str,
    alert: AlertRecord,
    lang: str = "gu",
    bot_token: Optional[str] = None,
) -> bool:
    """Deliver an AlertRecord via Telegram Bot API when TELEGRAM_BOT_TOKEN is configured."""
    token = bot_token or os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
    message_text = alert.message_gu if lang == "gu" else alert.message_en
    if not token:
        logger.info("TELEGRAM_BOT_TOKEN unset; skipping live send for alert %s", alert.alert_id)
        return False
    url = f"https://api.telegram.org/bot{token}/sendMessage"
    resp = requests.post(
        url,
        json={"chat_id": chat_id, "text": message_text},
        timeout=10,
    )
    return resp.status_code == 200


def send_whatsapp_alert(
    phone_number: str,
    alert: AlertRecord,
    lang: str = "gu",
    token: Optional[str] = None,
    phone_number_id: Optional[str] = None,
) -> bool:
    """Deliver an AlertRecord via WhatsApp Business Cloud API when credentials are configured."""
    wa_token = token or os.getenv("WHATSAPP_TOKEN", "").strip()
    wa_phone_id = phone_number_id or os.getenv("WHATSAPP_PHONE_NUMBER_ID", "").strip()
    message_text = alert.message_gu if lang == "gu" else alert.message_en
    if not wa_token or not wa_phone_id:
        logger.info(
            "WHATSAPP_TOKEN or WHATSAPP_PHONE_NUMBER_ID unset; skipping WhatsApp send for %s",
            alert.alert_id,
        )
        return False
    url = f"https://graph.facebook.com/v19.0/{wa_phone_id}/messages"
    resp = requests.post(
        url,
        headers={
            "Authorization": f"Bearer {wa_token}",
            "Content-Type": "application/json",
        },
        json={
            "messaging_product": "whatsapp",
            "to": phone_number,
            "type": "text",
            "text": {"body": message_text},
        },
        timeout=10,
    )
    return resp.status_code in {200, 201}


def make_channel_sender(store: Optional[Any] = None, lang: str = "gu"):
    """Create a channel sender callback compatible with AlertDispatcher."""

    def _sender(channel: str, user_id: str, text: str) -> bool:
        target = user_id
        if store is not None and hasattr(store, "get_alert_subscription"):
            sub = store.get_alert_subscription(user_id)
            if sub and sub.get("channel_target"):
                target = str(sub["channel_target"])

        dummy_alert = AlertRecord(
            alert_id="dispatch",
            user_id=user_id,
            alert_type="notification",
            crop="",
            market="",
            severity="info",
            dedup_key="",
            message_en=text,
            message_gu=text,
            payload={},
            created_at="",
        )
        if channel == "telegram":
            if not os.getenv("TELEGRAM_BOT_TOKEN", "").strip():
                return True
            return send_telegram_alert(chat_id=target, alert=dummy_alert, lang=lang)
        if channel == "whatsapp":
            if not (
                os.getenv("WHATSAPP_TOKEN", "").strip()
                and os.getenv("WHATSAPP_PHONE_NUMBER_ID", "").strip()
            ):
                return True
            return send_whatsapp_alert(phone_number=target, alert=dummy_alert, lang=lang)
        return True

    return _sender
