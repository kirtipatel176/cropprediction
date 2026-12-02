import pytest

from farmprice.evaluate.metrics import (
    coverage,
    directional_accuracy,
    mae,
    mase,
    pinball,
    rmse,
    smape,
)


def test_point_metrics_match_hand_calculations():
    y = [100.0, 200.0]
    p = [110.0, 180.0]
    assert mae(y, p) == pytest.approx(15.0)
    assert rmse(y, p) == pytest.approx(((10.0**2 + 20.0**2) / 2) ** 0.5)
    expected_smape = (2 * 10 / 210 + 2 * 20 / 380) / 2 * 100
    assert smape(y, p) == pytest.approx(expected_smape)


def test_mase_and_directional_accuracy():
    y_train = [10.0, 12.0, 15.0, 19.0]  # 1-step diffs: 2, 3, 4 -> mean 3.0
    assert mase([20.0], [23.0], y_train, m=1) == pytest.approx(1.0)
    assert directional_accuracy([100.0, 100.0], [105.0, 95.0], [102.0, 101.0]) == pytest.approx(0.5)


def test_pinball_and_coverage():
    assert pinball([10.0, 10.0], [8.0, 12.0], tau=0.5) == pytest.approx(1.0)
    cov = coverage([10.0, 20.0, 30.0], [9.0, 21.0, 25.0], [11.0, 25.0, 35.0])
    assert cov == pytest.approx(2 / 3)
