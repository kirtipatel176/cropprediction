"""Uncertainty-aware selling advice rules."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class Advice:
    """Structured selling advice produced from point and interval forecasts."""

    action: str  # wait | no_clear_gain | sell_soon | low_confidence
    expected_change_pct: float
    confidence: str  # high | medium | low


def make_advice(
    price_now: float,
    pred: float,
    lo: float,
    hi: float,
    horizon_days: int,
    cfg: dict[str, Any],
) -> Advice:
    """Apply threshold and interval-width rules to produce farmer advice."""
    if price_now <= 0:
        raise ValueError("price_now must be positive")
    if horizon_days <= 0:
        raise ValueError("horizon_days must be positive")

    width_pct = (hi - lo) / price_now * 100.0
    change_pct = (pred - price_now) / price_now * 100.0
    storage_pct = float(cfg["storage_cost_pct_per_week"]) * horizon_days / 7.0
    lo_pct = (lo - price_now) / price_now * 100.0

    if width_pct > float(cfg["max_interval_width_pct"]):
        return Advice("low_confidence", change_pct, "low")
    if change_pct - storage_pct >= float(cfg["min_rise_pct"]):
        confidence = "high" if lo_pct > storage_pct else "medium"
        return Advice("wait", change_pct, confidence)
    if change_pct <= float(cfg["min_fall_pct"]):
        confidence = "high" if hi < price_now else "medium"
        return Advice("sell_soon", change_pct, confidence)
    return Advice("no_clear_gain", change_pct, "medium")
