import pandas as pd
import pytest

from farmprice.advice.messages import render_message
from farmprice.advice.rules import make_advice
from farmprice.evaluate.backtest import backtest
from farmprice.models.conformal import conformal_interval

CFG = {
    "min_rise_pct": 3.0,
    "min_fall_pct": -3.0,
    "max_interval_width_pct": 25.0,
    "storage_cost_pct_per_week": 0.5,
}


def test_advice_branches():
    # Low confidence when interval width > 25%
    low_conf = make_advice(100.0, 108.0, 85.0, 120.0, 7, CFG)
    assert low_conf.action == "low_confidence"
    assert low_conf.confidence == "low"

    # Wait with high confidence when lo > storage cost
    wait_high = make_advice(100.0, 106.0, 102.0, 110.0, 7, CFG)
    assert wait_high.action == "wait"
    assert wait_high.confidence == "high"

    # Sell soon with high confidence when hi < price_now
    sell_high = make_advice(100.0, 95.0, 91.0, 99.0, 7, CFG)
    assert sell_high.action == "sell_soon"
    assert sell_high.confidence == "high"

    # No clear gain
    hold = make_advice(100.0, 101.0, 96.0, 106.0, 7, CFG)
    assert hold.action == "no_clear_gain"
    assert hold.confidence == "medium"


def test_conformal_interval_and_backtest():
    lo, hi = conformal_interval([1.0, 2.0, 3.0, 4.0, 5.0], 100.0, alpha=0.2)
    assert lo < 100.0 < hi

    idx = pd.date_range("2026-01-01", periods=10, freq="D")
    prices = pd.Series([100.0] * 7 + [110.0, 110.0, 110.0], index=idx)
    actions = pd.Series(["wait", "sell_soon"], index=[idx[0], idx[1]])
    res, summary = backtest(prices, actions, horizon=7, storage_pct_per_week=0.5)
    assert len(res) == 2
    assert summary["mean_gain_pct"] == pytest.approx((9.5 + 0.0) / 2)


def test_render_message_includes_disclaimer():
    rendered = render_message(
        {
            "crop": "Groundnut",
            "market": "Rajkot",
            "horizon": 7,
            "action": "wait",
            "confidence": "high",
            "expected_change_pct": 5.2,
            "data_date": "2026-12-01",
        },
        lang="en",
    )
    assert "not a price guarantee" in rendered["message"]
