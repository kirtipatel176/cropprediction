"""Module 3: Risk-Aware Price Forecasting & Uncertainty Communication.

Reuses the existing LightGBM forecasting and split conformal prediction modules
to provide transparent interval estimates, historical holdout error metrics,
empirical coverage checks, staleness flags, and reliability classifications.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd

from farmprice.clean.markets import normalize_commodity_name, normalize_market_name
from farmprice.config import load_config
from farmprice.evaluate.metrics import coverage as empirical_coverage
from farmprice.evaluate.metrics import mae, rmse, smape
from farmprice.features.build import build_features, get_model_feature_columns
from farmprice.models.conformal import conformal_interval
from farmprice.models.gbm import make_lgbm

_MODEL_ARTIFACT_CACHE: dict[str, dict[str, Any]] = {}


def _load_cached_artifact(art_path: Path) -> dict[str, Any]:
    key = str(art_path.resolve())
    if key not in _MODEL_ARTIFACT_CACHE:
        _MODEL_ARTIFACT_CACHE[key] = joblib.load(art_path)
    return _MODEL_ARTIFACT_CACHE[key]


def clear_model_cache() -> None:
    """Clear the in-memory pre-trained model artifact cache."""
    _MODEL_ARTIFACT_CACHE.clear()


@dataclass(frozen=True)
class RiskAnalysisResult:
    """Structured risk-aware forecast summary."""

    crop: str
    market: str
    forecast_horizon_days: int
    current_price: float
    predicted_price: float
    expected_change: float
    expected_change_pct: float
    lower_prediction_bound: float
    upper_prediction_bound: float
    interval_width: float
    interval_width_pct: float
    nominal_coverage: float
    empirical_coverage: float | None
    historical_model_error: dict[str, float]
    reliability: str  # high | medium | low | unreliable
    risk_level: str  # low | medium | high
    is_stale: bool
    days_since_update: int
    data_date: str
    last_updated_timestamp: str
    model_version: str
    uncertainty_disclaimer: str
    warnings: list[str]

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def _classify_reliability(
    width_pct: float,
    emp_cov: float | None,
    nominal_cov: float,
    hist_smape: float | None,
    is_stale: bool,
    max_width_pct: float,
) -> tuple[str, str, list[str]]:
    """Classify forecast reliability using interval width, coverage, error, and freshness.

    Interval width alone is never treated as a calibrated confidence probability;
    empirical holdout coverage and historical sMAPE directly govern reliability.
    """
    warnings: list[str] = []
    if is_stale:
        warnings.append(
            "Market price data is stale; forecast accuracy may be degraded "
            "until new reports arrive."
        )

    cov_gap = (nominal_cov - emp_cov) if emp_cov is not None else 0.0
    if emp_cov is not None and cov_gap > 0.12:
        warnings.append(
            f"Empirical validation coverage ({emp_cov * 100:.1f}%) is materially below "
            f"target ({nominal_cov * 100:.1f}%); actual prices may fall outside the interval."
        )

    if hist_smape is not None and hist_smape > 25.0:
        warnings.append(f"Historical forecast error is elevated (sMAPE {hist_smape:.1f}%).")

    if width_pct > max_width_pct:
        warnings.append(
            f"Prediction interval is wide ({width_pct:.1f}% of current price), "
            "indicating substantial price uncertainty."
        )

    if is_stale and width_pct > max_width_pct:
        return "unreliable", "high", warnings
    if is_stale or width_pct > max_width_pct or (emp_cov is not None and cov_gap > 0.15):
        return "low", "high", warnings
    if (
        width_pct > max_width_pct * 0.65
        or (emp_cov is not None and cov_gap > 0.07)
        or (hist_smape is not None and hist_smape > 18.0)
    ):
        return "medium", "medium", warnings
    return "high", "low", warnings


def analyze_forecast_risk(
    crop: str,
    market: str,
    current_price: float,
    predicted_price: float,
    lower_bound: float,
    upper_bound: float,
    forecast_horizon_days: int,
    data_date: str,
    as_of_date: str | None = None,
    nominal_coverage: float = 0.80,
    empirical_holdout_coverage: float | None = None,
    historical_model_error: dict[str, float] | None = None,
    last_updated_timestamp: str | None = None,
    model_version: str = "lgbm_v1",
    cfg: dict[str, Any] | None = None,
) -> RiskAnalysisResult:
    """Evaluate forecast uncertainty, reliability, and staleness from interval bounds."""
    if current_price <= 0:
        raise ValueError("current_price must be positive")
    if predicted_price < 0:
        raise ValueError("predicted_price must be non-negative")
    if forecast_horizon_days <= 0:
        raise ValueError("forecast_horizon_days must be positive")
    if lower_bound < 0 or upper_bound < 0:
        raise ValueError("prediction bounds must be non-negative")
    if lower_bound > upper_bound:
        raise ValueError(
            f"Invalid prediction interval: lower ({lower_bound}) > upper ({upper_bound})"
        )
    if not (lower_bound <= predicted_price <= upper_bound):
        raise ValueError(
            f"Invalid prediction interval: predicted_price ({predicted_price}) "
            f"must lie within [{lower_bound}, {upper_bound}]"
        )
    if not (0.0 < nominal_coverage < 1.0):
        raise ValueError("nominal_coverage must be in (0, 1)")

    resolved_cfg = cfg or load_config()
    intel_cfg = resolved_cfg.get("intelligence", {})
    stale_thresh = int(intel_cfg.get("stale_days_threshold", 3))
    max_width_pct = float(resolved_cfg.get("advice", {}).get("max_interval_width_pct", 25.0))

    data_ts = pd.Timestamp(data_date).normalize()
    ref_ts = (
        pd.Timestamp(as_of_date).normalize() if as_of_date else pd.Timestamp.today().normalize()
    )
    days_old = max(0, int((ref_ts - data_ts).days))
    is_stale = days_old > stale_thresh

    expected_change = predicted_price - current_price
    expected_change_pct = expected_change / current_price * 100.0
    width = upper_bound - lower_bound
    width_pct = width / current_price * 100.0

    err_dict = {k: round(float(v), 4) for k, v in (historical_model_error or {}).items()}
    hist_smape = err_dict.get("smape")

    reliability, risk_level, warnings = _classify_reliability(
        width_pct=width_pct,
        emp_cov=empirical_holdout_coverage,
        nominal_cov=nominal_coverage,
        hist_smape=hist_smape,
        is_stale=is_stale,
        max_width_pct=max_width_pct,
    )

    cov_note = (
        f"Recent holdout empirical coverage is {empirical_holdout_coverage * 100:.1f}% "
        f"(target {nominal_coverage * 100:.0f}%)."
        if empirical_holdout_coverage is not None
        else f"Interval targets {nominal_coverage * 100:.0f}% coverage from past residuals."
    )
    disclaimer = (
        f"Point forecast (Rs.{predicted_price:.0f}/qtl) is uncertain; the estimated range "
        f"(Rs.{lower_bound:.0f} to Rs.{upper_bound:.0f}/qtl) is not a price guarantee. {cov_note}"
    )

    ts = last_updated_timestamp or datetime.now(timezone.utc).isoformat()
    return RiskAnalysisResult(
        crop=normalize_commodity_name(crop),
        market=normalize_market_name(market),
        forecast_horizon_days=int(forecast_horizon_days),
        current_price=round(float(current_price), 2),
        predicted_price=round(float(predicted_price), 2),
        expected_change=round(float(expected_change), 2),
        expected_change_pct=round(float(expected_change_pct), 2),
        lower_prediction_bound=round(float(lower_bound), 2),
        upper_prediction_bound=round(float(upper_bound), 2),
        interval_width=round(float(width), 2),
        interval_width_pct=round(float(width_pct), 2),
        nominal_coverage=round(float(nominal_coverage), 4),
        empirical_coverage=(
            round(float(empirical_holdout_coverage), 4)
            if empirical_holdout_coverage is not None
            else None
        ),
        historical_model_error=err_dict,
        reliability=reliability,
        risk_level=risk_level,
        is_stale=is_stale,
        days_since_update=days_old,
        data_date=str(data_ts.date()),
        last_updated_timestamp=ts,
        model_version=model_version,
        uncertainty_disclaimer=disclaimer,
        warnings=warnings,
    )


def generate_risk_aware_forecast(
    master_df: pd.DataFrame,
    crop: str,
    market: str,
    horizon_days: int = 7,
    as_of_date: str | pd.Timestamp | None = None,
    alpha: float | None = None,
    models_dir: Path | str | None = None,
    cfg: dict[str, Any] | None = None,
    allow_dynamic_fit: bool = True,
) -> tuple[RiskAnalysisResult | None, dict[str, Any]]:
    """Load pre-trained LightGBM and calibrate conformal intervals strictly up to as_of_date.

    Returns (RiskAnalysisResult | None, context_dict) where context_dict holds
    the model and feature row for downstream Explainable AI (Module 5).
    When a pre-trained artifact exists in `models_dir`, zero model training is
    performed at request time.
    """
    resolved_cfg = cfg or load_config()
    alpha_val = (
        alpha if alpha is not None else float(resolved_cfg.get("conformal", {}).get("alpha", 0.2))
    )
    norm_crop = normalize_commodity_name(crop)
    norm_market = normalize_market_name(market)

    work = master_df.copy()
    work["date"] = pd.to_datetime(work["date"], errors="coerce").dt.normalize()
    work["commodity"] = work["commodity"].map(normalize_commodity_name)
    work["market"] = work["market"].map(normalize_market_name)
    sub = work[
        (work["commodity"].str.casefold() == norm_crop.casefold())
        & (work["market"].str.casefold() == norm_market.casefold())
    ].copy()
    if sub.empty:
        return None, {"reason": f"No historical records for {norm_crop} at {norm_market}"}

    if as_of_date is not None:
        ref_ts = pd.Timestamp(as_of_date).normalize()
        sub = sub[sub["date"] <= ref_ts]
    else:
        ref_ts = sub["date"].max().normalize()

    sub = sub.dropna(subset=["date", "modal_price"]).sort_values("date").drop_duplicates("date")
    if len(sub) < 40:
        return None, {"reason": f"Insufficient observations ({len(sub)} < 40) for forecasting"}

    data_ts = sub["date"].max().normalize()
    current_price = float(sub.loc[sub["date"] == data_ts, "modal_price"].iloc[-1])

    # Build contiguous daily calendar up to data_ts only (avoid jumping multi-month gaps if any)
    sub_idx = sub.set_index("date")
    full_idx = pd.date_range(sub_idx.index.min(), data_ts, freq="D")
    cal = sub_idx.reindex(full_idx)
    cal.index.name = "date"
    feat_df = build_features(cal, horizons=[horizon_days])
    fcols = get_model_feature_columns(feat_df)

    target_col = f"target_h{horizon_days}"
    train_valid = feat_df[feat_df["price_lag_0"].notna() & feat_df[target_col].notna()].copy()
    if len(train_valid) < 35:
        return None, {"reason": "Insufficient valid training targets for horizon"}

    # Latest feature row at data_ts (observed price_lag_0)
    latest_row = feat_df.loc[[data_ts], fcols]

    # Calibration split: hold out recent observations strictly before data_ts - horizon_days
    cal_size = min(60, max(15, len(train_valid) // 4))
    cal_end_pos = len(train_valid)
    fit_end_pos = cal_end_pos - cal_size - horizon_days
    if fit_end_pos < 25:
        fit_end_pos = max(20, len(train_valid) - cal_size)

    tr_df = train_valid.iloc[:fit_end_pos]
    cal_df = train_valid.iloc[max(fit_end_pos, len(train_valid) - cal_size) :]

    # 1. Attempt to load pre-trained model artifact first (zero request-time training)
    final_model = None
    model_version = f"lgbm_h{horizon_days}_dynamic"
    stored_residuals = None
    if models_dir is not None:
        mkt_id = str(sub["market_id"].iloc[-1]) if "market_id" in sub.columns else ""
        fname = f"{mkt_id}_{norm_crop.lower()}_lgbm.joblib"
        art_path = Path(models_dir) / f"h{horizon_days}" / fname
        if art_path.exists():
            bundle = _load_cached_artifact(art_path)
            if list(bundle.get("features", [])) == fcols:
                final_model = bundle["model"]
                model_version = str(bundle.get("model_version") or f"lgbm_h{horizon_days}_artifact")
                stored_residuals = bundle.get("calibration_residuals")

    if final_model is None and not allow_dynamic_fit:
        return None, {
            "status": "model_unavailable",
            "reason": (
                f"Pre-trained model artifact unavailable for {norm_crop} at "
                f"{norm_market} ({horizon_days}d)"
            ),
        }

    if final_model is not None:
        cal_preds = np.maximum(0.0, final_model.predict(cal_df[fcols]))
        cal_y = cal_df[target_col].to_numpy(dtype=float)
        if stored_residuals is not None and len(stored_residuals) >= 10:
            cal_residuals = np.asarray(stored_residuals, dtype=float)
        else:
            cal_residuals = np.abs(cal_y - cal_preds)
    else:
        cal_model = make_lgbm()
        cal_model.fit(tr_df[fcols], tr_df[target_col])
        cal_preds = np.maximum(0.0, cal_model.predict(cal_df[fcols]))
        cal_y = cal_df[target_col].to_numpy(dtype=float)
        cal_residuals = np.abs(cal_y - cal_preds)

        final_model = make_lgbm()
        final_model.fit(train_valid[fcols], train_valid[target_col])

    # Compute out-of-sample split-conformal coverage on second half of calibration block
    if len(cal_residuals) >= 16:
        half = len(cal_residuals) // 2
        emp_lo, emp_hi = conformal_interval(cal_residuals[:half], cal_preds[half:], alpha=alpha_val)
        emp_cov = empirical_coverage(cal_y[half:], np.maximum(0.0, emp_lo), emp_hi)
    else:
        emp_lo, emp_hi = conformal_interval(cal_residuals, cal_preds, alpha=alpha_val)
        emp_cov = empirical_coverage(cal_y, np.maximum(0.0, emp_lo), emp_hi)

    hist_err = {
        "mae": mae(cal_y, cal_preds),
        "rmse": rmse(cal_y, cal_preds),
        "smape": smape(cal_y, cal_preds),
        "n_calibration": float(len(cal_y)),
    }

    point_pred = float(np.maximum(0.0, final_model.predict(latest_row)[0]))
    lo_raw, hi_raw = conformal_interval(cal_residuals, point_pred, alpha=alpha_val)
    lo_val = max(0.0, float(lo_raw))
    hi_val = max(point_pred, float(hi_raw))
    lo_val = min(lo_val, point_pred)

    risk_res = analyze_forecast_risk(
        crop=norm_crop,
        market=norm_market,
        current_price=current_price,
        predicted_price=point_pred,
        lower_bound=lo_val,
        upper_bound=hi_val,
        forecast_horizon_days=horizon_days,
        data_date=str(data_ts.date()),
        as_of_date=str(ref_ts.date()),
        nominal_coverage=1.0 - alpha_val,
        empirical_holdout_coverage=emp_cov,
        historical_model_error=hist_err,
        model_version=model_version,
        cfg=resolved_cfg,
    )
    context = {
        "model": final_model,
        "feature_row": latest_row,
        "feature_cols": fcols,
        "model_version": model_version,
        "calibration_residuals": cal_residuals,
    }
    return risk_res, context
