"""Notification service bridging AlertDispatcher, Telegram/WhatsApp, and DB persistence."""

from __future__ import annotations

import logging
from typing import Any, Optional

from farmprice.intelligence.alerts import AlertDispatcher, AlertPreferences, AlertRecord

logger = logging.getLogger(__name__)


class NotificationService:
    """Handles farmer alert subscriptions, cooldown deduplication, and channel delivery."""

    def __init__(self, dispatcher: Optional[AlertDispatcher] = None) -> None:
        self.dispatcher = dispatcher or AlertDispatcher()

    def subscribe(
        self, store: Any, prefs: AlertPreferences, channel_target: Optional[str] = None
    ) -> dict[str, Any]:
        if not prefs.consent_given:
            raise PermissionError("Explicit farmer consent is required to subscribe to alerts")
        store.save_consent(user_id=prefs.user_id, consented=True, lang=prefs.lang)
        self.dispatcher.subscribe(prefs)
        prefs_dict = prefs.to_dict()
        if channel_target is not None:
            prefs_dict["channel_target"] = channel_target
        if hasattr(store, "save_alert_subscription"):
            store.save_alert_subscription(prefs_dict)
        return prefs_dict

    def update_preferences(
        self, store: Any, user_id: str, updates: dict[str, Any]
    ) -> dict[str, Any]:
        existing = (
            store.get_alert_subscription(user_id)
            if hasattr(store, "get_alert_subscription")
            else None
        )
        if existing is None:
            raise KeyError("No active alert subscription found")

        channel_target = updates.pop("channel_target", existing.get("channel_target"))
        valid_pref_keys = set(AlertPreferences.__dataclass_fields__.keys())
        cleaned_existing = {k: v for k, v in existing.items() if k in valid_pref_keys}
        cleaned_updates = {
            k: v for k, v in updates.items() if k in valid_pref_keys and v is not None
        }
        merged = {**cleaned_existing, **cleaned_updates}
        prefs = AlertPreferences(**merged)
        self.dispatcher.subscribe(prefs)
        prefs_dict = prefs.to_dict()
        if channel_target is not None:
            prefs_dict["channel_target"] = channel_target
        if hasattr(store, "save_alert_subscription"):
            store.save_alert_subscription(prefs_dict)
        return prefs_dict

    def dispatch_and_persist(
        self,
        store: Any,
        alerts: list[AlertRecord],
        prefs: AlertPreferences,
        channel_target: Optional[str] = None,
    ) -> list[AlertRecord]:
        """Filter DB-persisted cooldown duplicates, dispatch alerts, and log history."""
        to_send: list[AlertRecord] = []
        suppressed: list[AlertRecord] = []

        for alert in alerts:
            if hasattr(
                store, "was_notification_recently_sent"
            ) and store.was_notification_recently_sent(
                user_id=prefs.user_id,
                dedup_key=alert.dedup_key,
                cooldown_hours=prefs.cooldown_hours,
            ):
                rec = AlertRecord(
                    **{
                        **alert.to_dict(),
                        "delivery_status": "suppressed_duplicate",
                        "delivery_error": "Duplicate alert suppressed within DB cooldown window",
                    }
                )
                suppressed.append(rec)
                if hasattr(store, "save_notification_history"):
                    store.save_notification_history(
                        rec.to_dict(), lang=prefs.lang, channel=prefs.channel
                    )
            else:
                to_send.append(alert)

        target_prefs = prefs
        if channel_target:
            # Pass channel target via user_id override only for transport, keeping DB user_id intact
            logger.debug("Dispatching alerts for user on channel=%s", prefs.channel)

        dispatched = self.dispatcher.dispatch(to_send, target_prefs)
        for rec in dispatched:
            if hasattr(store, "save_notification_history"):
                store.save_notification_history(
                    rec.to_dict(), lang=prefs.lang, channel=prefs.channel
                )
        return suppressed + dispatched
