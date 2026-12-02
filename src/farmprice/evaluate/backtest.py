"""Backtest historical advice actions against realized mandi prices."""

from __future__ import annotations

from typing import Any

import pandas as pd


def backtest(
    prices: pd.Series,
    advice_by_date: pd.Series,
    horizon: int,
    storage_pct_per_week: float,
) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Simulate holding vs selling at harvest based on historical advice actions."""
    rows: list[dict[str, Any]] = []
    for t, action in advice_by_date.items():
        if t not in prices.index or pd.isna(prices[t]) or prices[t] <= 0:
            continue
        sell_t = t + pd.Timedelta(days=horizon) if action == "wait" else t
        if sell_t not in prices.index or pd.isna(prices[sell_t]):
            continue
        days_held = (sell_t - t).days
        cost = storage_pct_per_week * days_held / 7.0 / 100.0 * prices[t]
        gain_pct = (prices[sell_t] - cost - prices[t]) / prices[t] * 100.0
        rows.append({"date": t, "action": action, "gain_pct": float(gain_pct)})

    res = pd.DataFrame(rows)
    if res.empty:
        return res, {"mean_gain_pct": 0.0, "median_gain_pct": 0.0, "share_worse": 0.0}

    summary = {
        "mean_gain_pct": float(res["gain_pct"].mean()),
        "median_gain_pct": float(res["gain_pct"].median()),
        "share_worse": float((res["gain_pct"] < 0).mean()),
    }
    return res, summary
