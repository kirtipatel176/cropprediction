"""Forecasting and interval calibration metrics."""

from __future__ import annotations

import numpy as np
from numpy.typing import ArrayLike


def mae(y: ArrayLike, p: ArrayLike) -> float:
    """Mean Absolute Error."""
    y_arr, p_arr = np.asarray(y, dtype=float), np.asarray(p, dtype=float)
    return float(np.mean(np.abs(y_arr - p_arr)))


def rmse(y: ArrayLike, p: ArrayLike) -> float:
    """Root Mean Squared Error."""
    y_arr, p_arr = np.asarray(y, dtype=float), np.asarray(p, dtype=float)
    return float(np.sqrt(np.mean((y_arr - p_arr) ** 2)))


def smape(y: ArrayLike, p: ArrayLike) -> float:
    """Symmetric Mean Absolute Percentage Error (0-200 scale)."""
    y_arr, p_arr = np.asarray(y, dtype=float), np.asarray(p, dtype=float)
    denom = np.abs(y_arr) + np.abs(p_arr)
    ratio = np.where(denom == 0, 0.0, 2.0 * np.abs(y_arr - p_arr) / denom)
    return float(np.mean(ratio) * 100.0)


def mase(y: ArrayLike, p: ArrayLike, y_train: ArrayLike, m: int) -> float:
    """Mean Absolute Scaled Error scaled by m-step naive error on training data."""
    if m <= 0:
        raise ValueError("m must be a positive integer")
    y_arr, p_arr = np.asarray(y, dtype=float), np.asarray(p, dtype=float)
    train_arr = np.asarray(y_train, dtype=float)
    if len(train_arr) <= m:
        raise ValueError("y_train length must be greater than horizon m")
    scale = float(np.mean(np.abs(train_arr[m:] - train_arr[:-m])))
    if scale == 0.0:
        raise ValueError("MASE scale is zero; training series is constant at lag m")
    return float(np.mean(np.abs(y_arr - p_arr)) / scale)


def directional_accuracy(price_now: ArrayLike, y_true: ArrayLike, y_pred: ArrayLike) -> float:
    """Fraction of samples where predicted direction matches actual direction."""
    now_arr = np.asarray(price_now, dtype=float)
    true_arr = np.asarray(y_true, dtype=float)
    pred_arr = np.asarray(y_pred, dtype=float)
    return float(np.mean(np.sign(true_arr - now_arr) == np.sign(pred_arr - now_arr)))


def pinball(y: ArrayLike, q: ArrayLike, tau: float) -> float:
    """Pinball (quantile) loss at quantile level tau in (0, 1)."""
    y_arr, q_arr = np.asarray(y, dtype=float), np.asarray(q, dtype=float)
    diff = y_arr - q_arr
    return float(np.mean(np.maximum(tau * diff, (tau - 1.0) * diff)))


def coverage(y: ArrayLike, lo: ArrayLike, hi: ArrayLike) -> float:
    """Empirical coverage of prediction intervals [lo, hi]."""
    y_arr = np.asarray(y, dtype=float)
    lo_arr = np.asarray(lo, dtype=float)
    hi_arr = np.asarray(hi, dtype=float)
    return float(np.mean((y_arr >= lo_arr) & (y_arr <= hi_arr)))
