"""Leak-free feature engineering for daily market-crop time series."""

from __future__ import annotations

from collections.abc import Sequence

import numpy as np
import pandas as pd

FEATURE_LAGS = (1, 2, 3, 7, 14, 30)


def _indian_agri_season(months: pd.Index) -> np.ndarray:
    """Map calendar month to Indian agricultural season (0=Kharif, 1=Rabi, 2=Zaid)."""
    return np.where(months.isin([6, 7, 8, 9, 10]), 0, np.where(months.isin([11, 12, 1, 2]), 1, 2))


def _days_since_last_observed(raw_series: pd.Series) -> pd.Series:
    last_obs_idx = -1
    out = np.full(len(raw_series), np.nan, dtype=float)
    is_valid = raw_series.notna().to_numpy()
    for i, ok in enumerate(is_valid):
        if last_obs_idx >= 0:
            out[i] = float(i - last_obs_idx)
        if ok:
            last_obs_idx = i
    return pd.Series(out, index=raw_series.index)


def build_features(df: pd.DataFrame, horizons: Sequence[int]) -> pd.DataFrame:
    """Build lag, rolling, momentum, calendar, weather, and horizon target columns.

    Every feature at row t uses information available up to day t only.
    Input features propagate prior observed prices across holiday gaps (past-only
    ffill) so Monday predictions are not dropped, while targets (`target_h*`) and
    `price_lag_0` strictly preserve raw un-filled observed modal prices.
    """
    out = df.copy()
    if out.empty:
        base_cols = [
            "price_lag_0",
            *(f"price_lag_{lag}" for lag in FEATURE_LAGS),
            "days_since_last_obs",
            "rolling_mean_7",
            "rolling_mean_14",
            "rolling_mean_30",
            "rolling_std_7",
            "rolling_std_14",
            "rolling_std_30",
            "rolling_min_7",
            "rolling_max_7",
            "price_roll7_mean",
            "price_roll30_std",
            "pct_change_1d",
            "pct_change_7d",
            "pct_change_14d",
            "pct_change_30d",
            "momentum_short",
            "momentum_medium",
            "price_vs_roll30",
            "trend_direction",
            "day",
            "month",
            "week_of_year",
            "dow",
            "season",
        ]
        for col in base_cols:
            out[col] = pd.Series(dtype=float, index=out.index)
        for h in horizons:
            out[f"target_h{h}"] = pd.Series(dtype=float, index=out.index)
        return out

    if not isinstance(out.index, pd.DatetimeIndex):
        raise TypeError("build_features expects a DataFrame indexed by DatetimeIndex")

    raw_price = pd.to_numeric(out["modal_price"], errors="coerce")
    # Past-only ffill for input lag/rolling features; never used for targets or price_lag_0
    obs_price = raw_price.ffill()

    out["price_lag_0"] = raw_price
    for lag in FEATURE_LAGS:
        out[f"price_lag_{lag}"] = obs_price.shift(lag)
    out["days_since_last_obs"] = _days_since_last_observed(raw_price)

    for w in (7, 14, 30):
        out[f"rolling_mean_{w}"] = obs_price.rolling(w, min_periods=1).mean()
        out[f"rolling_std_{w}"] = obs_price.rolling(w, min_periods=3).std().fillna(0.0)
    out["rolling_min_7"] = obs_price.rolling(7, min_periods=1).min()
    out["rolling_max_7"] = obs_price.rolling(7, min_periods=1).max()

    # Backward-compatible aliases used by baselines and existing tests
    out["price_roll7_mean"] = out["rolling_mean_7"]
    out["price_roll30_std"] = out["rolling_std_30"]

    for w in (1, 7, 14, 30):
        lagged = obs_price.shift(w)
        out[f"pct_change_{w}d"] = np.where(
            lagged > 0, (obs_price - lagged) / lagged * 100.0, np.nan
        )

    out["momentum_short"] = np.where(
        out["rolling_mean_14"] > 0,
        (out["rolling_mean_7"] - out["rolling_mean_14"]) / out["rolling_mean_14"] * 100.0,
        0.0,
    )
    out["momentum_medium"] = np.where(
        out["rolling_mean_30"] > 0,
        (out["rolling_mean_7"] - out["rolling_mean_30"]) / out["rolling_mean_30"] * 100.0,
        0.0,
    )
    out["price_vs_roll30"] = np.where(
        out["rolling_mean_30"] > 0,
        (obs_price - out["rolling_mean_30"]) / out["rolling_mean_30"] * 100.0,
        0.0,
    )
    out["trend_direction"] = np.sign(out["pct_change_7d"]).fillna(0.0)

    out["day"] = out.index.day
    out["month"] = out.index.month
    out["week_of_year"] = out.index.isocalendar().week.astype(int)
    out["dow"] = out.index.dayofweek
    out["season"] = _indian_agri_season(out.index.month)

    if "arrivals" in out.columns and out["arrivals"].notna().any():
        arr = pd.to_numeric(out["arrivals"], errors="coerce").ffill()
        out["arrivals_roll7"] = arr.rolling(7, min_periods=1).sum()

    if "rain_mm" in out.columns:
        rain = pd.to_numeric(out["rain_mm"], errors="coerce").fillna(0.0)
        out["rain_lag_1"] = rain.shift(1)
        out["rain_lag_7"] = rain.shift(7)
        out["rain_7d"] = rain.rolling(7, min_periods=1).sum()
        out["rain_30d"] = rain.rolling(30, min_periods=1).sum()
        # Past-only expanding seasonal mean rainfall for the same calendar month
        exp_rain = (
            rain.groupby(out.index.month)
            .apply(lambda s: s.expanding().mean().shift(1))
            .droplevel(0)
            .sort_index()
        )
        out["seasonal_rain_hist"] = exp_rain.fillna(rain.expanding().mean())

    tmax_col = next((c for c in ("temperature_max", "tmax") if c in out.columns), None)
    tmin_col = next((c for c in ("temperature_min", "tmin") if c in out.columns), None)
    if tmax_col is not None:
        tmax = pd.to_numeric(out[tmax_col], errors="coerce").ffill()
        out["tmax_lag_1"] = tmax.shift(1)
        out["tmax_roll7"] = tmax.rolling(7, min_periods=1).mean()
    if tmin_col is not None:
        tmin = pd.to_numeric(out[tmin_col], errors="coerce").ffill()
        out["tmin_lag_1"] = tmin.shift(1)
        out["tmin_roll7"] = tmin.rolling(7, min_periods=1).mean()
    if tmax_col is not None and tmin_col is not None:
        out["temp_range"] = pd.to_numeric(out[tmax_col], errors="coerce") - pd.to_numeric(
            out[tmin_col], errors="coerce"
        )

    for h in horizons:
        out[f"target_h{h}"] = raw_price.shift(-h)

    return out


def get_model_feature_columns(df: pd.DataFrame) -> list[str]:
    """Return numeric model feature columns excluding raw prices, targets, and identifiers."""
    excluded_prefixes = ("target_",)
    excluded_exact = {
        "date",
        "state",
        "district",
        "market",
        "market_id",
        "commodity",
        "variety",
        "grade",
        "min_price",
        "max_price",
        "modal_price",
        "arrivals",
        "data_quality_flag",
        "price_source",
        "weather_source",
        "unit",
    }
    cols: list[str] = []
    for col in df.columns:
        if col in excluded_exact or any(col.startswith(p) for p in excluded_prefixes):
            continue
        if pd.api.types.is_numeric_dtype(df[col]):
            cols.append(col)
    return cols


def build_features_panel(
    master_df: pd.DataFrame,
    horizons: Sequence[int],
    max_continuous_date: str | None = "2026-04-20",
) -> pd.DataFrame:
    """Build daily-indexed leak-free features independently per (market_id, commodity).

    Reindexes each series to a contiguous calendar up to `max_continuous_date` so
    horizon targets never jump across multi-month archival gaps.
    """
    if master_df.empty:
        return pd.DataFrame()

    work = master_df.copy()
    work["date"] = pd.to_datetime(work["date"]).dt.normalize()
    if max_continuous_date is not None:
        work = work[work["date"] <= pd.Timestamp(max_continuous_date)]

    parts: list[pd.DataFrame] = []
    for (market_id, commodity), grp in work.groupby(["market_id", "commodity"], sort=True):
        grp_indexed = grp.sort_values("date").drop_duplicates("date").set_index("date")
        full_idx = pd.date_range(grp_indexed.index.min(), grp_indexed.index.max(), freq="D")
        cal = grp_indexed.reindex(full_idx)
        cal.index.name = "date"
        # Restore static entity identifiers onto missing calendar rows for grouping
        cal["market_id"] = market_id
        cal["commodity"] = commodity
        cal["market"] = grp["market"].iloc[0]
        cal["district"] = grp["district"].iloc[0]
        cal["state"] = grp["state"].iloc[0]

        feat = build_features(cal, horizons=horizons)
        # Keep only rows where price_lag_0 is truly observed so targets are real
        feat = feat[feat["price_lag_0"].notna()].copy()
        feat["market_id"] = market_id
        feat["commodity"] = commodity
        parts.append(feat.reset_index())

    if not parts:
        return pd.DataFrame()
    panel = pd.concat(parts, ignore_index=True)
    panel["market_code"] = panel["market_id"].astype("category").cat.codes
    panel["crop_code"] = panel["commodity"].astype("category").cat.codes
    return panel
