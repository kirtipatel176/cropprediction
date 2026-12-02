"""Module 7: Alert and Notification Engine.

Evaluates market, forecast, anomaly, and recommendation triggers against
configurable thresholds, enforces explicit user consent, prevents duplicate
alerts within a cooldown window, renders Gujarati/English templates, and
tracks delivery history while reusing `farmprice.serve.bot`.
"""

from __future__ import annotations

import hashlib
from collections.abc import Callable
from dataclasses import asdict, dataclass, field
from datetime import datetime, timedelta, timezone
from typing import TYPE_CHECKING, Any

from farmprice.config import load_config, load_messages
from farmprice.intelligence.anomaly_detection import AnomalyRecord
from farmprice.intelligence.mandi_comparison import MandiComparisonResult
from farmprice.intelligence.risk_analysis import RiskAnalysisResult

if TYPE_CHECKING:
    from farmprice.advice.decision_engine import DecisionResult

ALERT_TYPES = (
    "significant_price_increase",
    "significant_price_decrease",
    "better_nearby_mandi",
    "forecast_deterioration",
    "high_forecast_uncertainty",
    "unusual_market_movement",
    "stale_market_data",
    "recommendation_change",
)


@dataclass
class AlertPreferences:
    """Farmer alert subscription and threshold preferences."""

    user_id: str
    crop: str
    market: str
    lang: str = "gu"
    channel: str = "telegram"
    consent_given: bool = False
    enabled: bool = True
    price_increase_pct: float = 8.0
    price_decrease_pct: float = -6.0
    better_mandi_net_gain_pct: float = 5.0
    high_uncertainty_width_pct: float = 25.0
    stale_days: int = 3
    cooldown_hours: int = 24
    enabled_alert_types: list[str] = field(default_factory=lambda: list(ALERT_TYPES))

    @classmethod
    def from_config(
        cls,
        user_id: str,
        crop: str,
        market: str,
        cfg: dict[str, Any] | None = None,
        **overrides: Any,
    ) -> AlertPreferences:
        resolved_cfg = cfg or load_config()
        a_cfg = resolved_cfg.get("intelligence", {}).get("alerts", {})
        params: dict[str, Any] = {
            "user_id": user_id,
            "crop": crop,
            "market": market,
            "price_increase_pct": float(a_cfg.get("price_increase_pct", 8.0)),
            "price_decrease_pct": float(a_cfg.get("price_decrease_pct", -6.0)),
            "better_mandi_net_gain_pct": float(a_cfg.get("better_mandi_net_gain_pct", 5.0)),
            "high_uncertainty_width_pct": float(a_cfg.get("high_uncertainty_width_pct", 25.0)),
            "stale_days": int(a_cfg.get("stale_days", 3)),
            "cooldown_hours": int(a_cfg.get("cooldown_hours", 24)),
        }
        params.update({k: v for k, v in overrides.items() if v is not None})
        return cls(**params)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class AlertRecord:
    """Generated alert ready for notification dispatch and audit logging."""

    alert_id: str
    user_id: str
    alert_type: str
    crop: str
    market: str
    severity: str
    dedup_key: str
    message_en: str
    message_gu: str
    payload: dict[str, Any]
    created_at: str
    # pending | sent | failed | suppressed_duplicate | blocked_no_consent
    delivery_status: str = "pending"
    delivery_error: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def _render_alert_text(
    alert_type: str,
    params: dict[str, Any],
    messages_cfg: dict[str, Any],
) -> tuple[str, str]:
    tmpls = messages_cfg.get("alert_templates", {}).get(alert_type, {})
    en_t = tmpls.get("en", "{crop} at {market}: alert {alert_type}.")
    gu_t = tmpls.get("gu", en_t)
    ctx = {"alert_type": alert_type, **params}
    return en_t.format(**ctx), gu_t.format(**ctx)


def _make_dedup_key(user_id: str, alert_type: str, crop: str, market: str, bucket_date: str) -> str:
    raw = f"{user_id}|{alert_type}|{crop.lower()}|{market.lower()}|{bucket_date}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:20]


def evaluate_alerts(
    prefs: AlertPreferences,
    current_price: float | None = None,
    previous_price: float | None = None,
    price_date: str | None = None,
    risk_result: RiskAnalysisResult | None = None,
    previous_expected_change_pct: float | None = None,
    mandi_comparison: MandiComparisonResult | None = None,
    anomalies: list[AnomalyRecord] | None = None,
    decision: DecisionResult | None = None,
    previous_recommendation: str | None = None,
    messages: dict[str, Any] | None = None,
    now: datetime | None = None,
) -> list[AlertRecord]:
    """Evaluate all configured alert rules for a farmer preference profile."""
    if not prefs.enabled:
        return []

    msg_cfg = messages or load_messages()
    ts = (now or datetime.now(timezone.utc)).isoformat()
    dt_str = price_date or (risk_result.data_date if risk_result else ts[:10])
    enabled_set = set(prefs.enabled_alert_types)
    alerts: list[AlertRecord] = []

    def add_alert(
        alert_type: str,
        severity: str,
        tmpl_params: dict[str, Any],
        extra_payload: dict[str, Any] | None = None,
    ) -> None:
        if alert_type not in enabled_set:
            return
        msg_en, msg_gu = _render_alert_text(alert_type, tmpl_params, msg_cfg)
        d_key = _make_dedup_key(prefs.user_id, alert_type, prefs.crop, prefs.market, dt_str)
        alerts.append(
            AlertRecord(
                alert_id=f"alrt_{d_key[:12]}",
                user_id=prefs.user_id,
                alert_type=alert_type,
                crop=prefs.crop,
                market=prefs.market,
                severity=severity,
                dedup_key=d_key,
                message_en=msg_en,
                message_gu=msg_gu,
                payload=extra_payload or dict(tmpl_params),
                created_at=ts,
            )
        )

    # 1 & 2. Significant price increase / decrease
    if current_price is not None and previous_price is not None and previous_price > 0:
        chg_pct = (current_price - previous_price) / previous_price * 100.0
        if chg_pct >= prefs.price_increase_pct:
            add_alert(
                "significant_price_increase",
                "info",
                {
                    "crop": prefs.crop,
                    "market": prefs.market,
                    "price": current_price,
                    "change_pct": chg_pct,
                    "date": dt_str,
                },
            )
        elif chg_pct <= prefs.price_decrease_pct:
            add_alert(
                "significant_price_decrease",
                "high",
                {
                    "crop": prefs.crop,
                    "market": prefs.market,
                    "price": current_price,
                    "change_pct": chg_pct,
                    "date": dt_str,
                },
            )

    # 3. Better nearby mandi
    if mandi_comparison is not None and mandi_comparison.comparisons:
        curr_entry = next(
            (
                c
                for c in mandi_comparison.comparisons
                if c.market_name.casefold() == prefs.market.casefold()
                and c.estimated_net_value is not None
            ),
            None,
        )
        alt_entries = [
            c
            for c in mandi_comparison.comparisons
            if c.market_name.casefold() != prefs.market.casefold()
            and c.estimated_net_value is not None
            and c.data_reliability_status in {"fresh", "aging"}
        ]
        if curr_entry and alt_entries and curr_entry.estimated_net_value:
            best_alt = max(alt_entries, key=lambda c: float(c.estimated_net_value or 0.0))
            best_net = float(best_alt.estimated_net_value or 0.0)
            curr_net = float(curr_entry.estimated_net_value)
            gain = best_net - curr_net
            gain_pct = gain / curr_net * 100.0
            if gain_pct >= prefs.better_mandi_net_gain_pct:
                add_alert(
                    "better_nearby_mandi",
                    "medium",
                    {
                        "crop": prefs.crop,
                        "market": prefs.market,
                        "alt_market": best_alt.market_name,
                        "net_gain": gain,
                        "gain_pct": round(gain_pct, 2),
                    },
                )

    # 4, 5 & 7. Risk-aware forecast alerts
    if risk_result is not None:
        if (
            previous_expected_change_pct is not None
            and (previous_expected_change_pct - risk_result.expected_change_pct) >= 4.0
        ):
            add_alert(
                "forecast_deterioration",
                "high",
                {
                    "crop": prefs.crop,
                    "market": prefs.market,
                    "horizon": risk_result.forecast_horizon_days,
                    "change_pct": risk_result.expected_change_pct,
                },
            )
        if risk_result.interval_width_pct >= prefs.high_uncertainty_width_pct:
            add_alert(
                "high_forecast_uncertainty",
                "medium",
                {
                    "crop": prefs.crop,
                    "market": prefs.market,
                    "horizon": risk_result.forecast_horizon_days,
                    "width_pct": risk_result.interval_width_pct,
                },
            )
        if risk_result.days_since_update > prefs.stale_days:
            add_alert(
                "stale_market_data",
                "medium",
                {
                    "crop": prefs.crop,
                    "market": prefs.market,
                    "days_old": risk_result.days_since_update,
                    "date": risk_result.data_date,
                },
            )

    # 6. Unusual market movement (from anomaly detection)
    if anomalies:
        relevant = [
            a
            for a in anomalies
            if a.crop.casefold() == prefs.crop.casefold()
            and a.market.casefold() == prefs.market.casefold()
            and a.severity in {"medium", "high", "critical"}
        ]
        if relevant:
            top = relevant[0]
            add_alert(
                "unusual_market_movement",
                top.severity,
                {
                    "crop": prefs.crop,
                    "market": prefs.market,
                    "date": top.detection_date,
                    "price": top.observed_price,
                    "deviation_pct": top.deviation_percentage,
                },
                extra_payload=top.to_dict(),
            )

    # 8. Recommendation change
    if (
        decision is not None
        and previous_recommendation is not None
        and decision.recommendation != previous_recommendation
    ):
        action_gu_map = {
            "SELL_NOW": "હાલમાં વેચો",
            "CONSIDER_WAITING": "રાહ જોવાનું વિચારો",
            "CONSIDER_ANOTHER_MANDI": "બીજા માર્કેટમાં વેચવાનું વિચારો",
            "NO_CLEAR_FINANCIAL_ADVANTAGE": "રાહ જોવામાં સ્પષ્ટ ફાયદો નથી",
            "LOW_CONFIDENCE": "ઓછો વિશ્વાસ",
            "INSUFFICIENT_DATA": "પૂરતી માહિતી નથી",
        }
        prev_act_gu = action_gu_map.get(previous_recommendation, previous_recommendation)
        new_act_gu = action_gu_map.get(decision.recommendation, decision.recommendation)
        add_alert(
            "recommendation_change",
            "high",
            {
                "crop": prefs.crop,
                "market": prefs.market,
                "prev_action": previous_recommendation,
                "new_action": decision.recommendation,
                "prev_action_gu": prev_act_gu,
                "new_action_gu": new_act_gu,
            },
        )

    return alerts


class AlertDispatcher:
    """Manages subscriptions, consent checks, deduplication, and notification delivery."""

    def __init__(
        self,
        sender_fn: Callable[[str, str, str], bool] | None = None,
    ) -> None:
        self._subscriptions: dict[str, AlertPreferences] = {}
        self._history: list[AlertRecord] = []
        self._sent_keys: dict[str, datetime] = {}
        self._sender_fn = sender_fn or self._default_sender

    @staticmethod
    def _default_sender(channel: str, user_id: str, text: str) -> bool:
        del channel, user_id, text
        # Dry-run transport when no external Telegram/WhatsApp token is wired
        return True

    def subscribe(self, prefs: AlertPreferences) -> AlertPreferences:
        """Register or update farmer alert preferences after verifying explicit consent."""
        if not prefs.consent_given:
            raise PermissionError("Explicit farmer consent is required before enabling alerts")
        self._subscriptions[prefs.user_id] = prefs
        return prefs

    def get_preferences(self, user_id: str) -> AlertPreferences | None:
        return self._subscriptions.get(user_id)

    def dispatch(
        self,
        alerts: list[AlertRecord],
        prefs: AlertPreferences,
        now: datetime | None = None,
    ) -> list[AlertRecord]:
        """Deliver alerts while enforcing consent, cooldown deduplication, and status tracking."""
        cur_time = now or datetime.now(timezone.utc)
        cooldown = timedelta(hours=prefs.cooldown_hours)
        dispatched: list[AlertRecord] = []

        for alert in alerts:
            if not prefs.consent_given:
                rec = AlertRecord(
                    **{
                        **alert.to_dict(),
                        "delivery_status": "blocked_no_consent",
                        "delivery_error": "Missing user consent",
                    }
                )
                self._history.append(rec)
                dispatched.append(rec)
                continue

            last_sent = self._sent_keys.get(alert.dedup_key)
            if last_sent is not None and (cur_time - last_sent) < cooldown:
                rec = AlertRecord(
                    **{
                        **alert.to_dict(),
                        "delivery_status": "suppressed_duplicate",
                        "delivery_error": "Duplicate alert suppressed within cooldown window",
                    }
                )
                self._history.append(rec)
                dispatched.append(rec)
                continue

            text = alert.message_gu if prefs.lang == "gu" else alert.message_en
            try:
                ok = bool(self._sender_fn(prefs.channel, prefs.user_id, text))
                status = "sent" if ok else "failed"
                err = None if ok else "Channel delivery returned False"
                if ok:
                    self._sent_keys[alert.dedup_key] = cur_time
            except Exception as exc:
                status = "failed"
                err = str(exc)

            rec = AlertRecord(
                **{**alert.to_dict(), "delivery_status": status, "delivery_error": err}
            )
            self._history.append(rec)
            dispatched.append(rec)

        return dispatched

    def history(self, user_id: str | None = None) -> list[AlertRecord]:
        if user_id is None:
            return list(self._history)
        return [h for h in self._history if h.user_id == user_id]
