"""Module 11: Historical Decision-Engine Backtesting (Leak-Free).

Evaluates the personalized farmer decision engine on historical market data
using strictly past-only information at every decision timestamp t, and
compares:
  1. Sell immediately
  2. Wait 7 days
  3. Wait 14 days
  4. Wait 30 days
  5. Recommended strategy (per horizon and overall)

Accounts for storage costs, spoilage, transport, market availability, and APMC
transaction costs. Simulated historical outcomes are explicitly distinguished
from real-world farmer income improvements.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from farmprice.advice.decision_engine import FarmerContext, evaluate_farmer_decision
from farmprice.clean.markets import (
    build_market_registry,
    normalize_commodity_name,
    normalize_market_name,
)
from farmprice.config import load_config, load_messages
from farmprice.evaluate.metrics import coverage as empirical_coverage
from farmprice.evaluate.metrics import mae, rmse, smape
from farmprice.features.build import build_features, get_model_feature_columns
from farmprice.intelligence.mandi_comparison import TransportCostModel, compare_nearby_mandis
from farmprice.intelligence.risk_analysis import analyze_forecast_risk
from farmprice.models.conformal import conformal_interval
from farmprice.models.gbm import make_lgbm


def _find_available_price(
    price_map: dict[pd.Timestamp, float],
    target_date: pd.Timestamp,
    max_wait_holiday_days: int = 3,
) -> tuple[pd.Timestamp | None, float | None]:
    """Return realized market price on target_date or next open market day within window."""
    for offset in range(max_wait_holiday_days + 1):
        dt = target_date + pd.Timedelta(days=offset)
        val = price_map.get(dt)
        if val is not None and np.isfinite(val) and val > 0:
            return dt, float(val)
    return None, None


def _realize_wait_net(
    realized_price: float,
    days_held: int,
    storage_cost_per_qtl_wk: float,
    spoilage_rate_per_wk: float,
    cost_model: TransportCostModel,
    quantity_quintals: float,
    local_distance_km: float = 5.0,
) -> float:
    """Compute realized net selling value (INR/quintal) after holding costs and spoilage."""
    weeks = days_held / 7.0
    storage_cost = storage_cost_per_qtl_wk * weeks
    spoilage_frac = min(0.95, max(0.0, spoilage_rate_per_wk * weeks))
    sellable_frac = 1.0 - spoilage_frac
    gross_after_spoilage = realized_price * sellable_frac
    exp_per_qtl = cost_model.estimate_expenses_per_quintal(
        distance_km=local_distance_km,
        quantity_quintals=quantity_quintals,
        modal_price_per_quintal=realized_price,
    )["total_expenses_per_quintal"]
    return gross_after_spoilage - storage_cost - exp_per_qtl * sellable_frac


def _summarize_strategy_group(df: pd.DataFrame, net_col: str, imm_col: str) -> dict[str, Any]:
    if df.empty:
        return {
            "n_decisions": 0,
            "mean_net_inr_qtl": float("nan"),
            "median_net_inr_qtl": float("nan"),
            "mean_diff_vs_sell_now_inr": float("nan"),
            "median_diff_vs_sell_now_inr": float("nan"),
            "mean_gain_pct": float("nan"),
            "median_gain_pct": float("nan"),
            "pct_worse_than_sell_now": float("nan"),
            "downside_p05_inr": float("nan"),
            "downside_p10_inr": float("nan"),
            "worst_diff_inr": float("nan"),
        }
    diffs = df[net_col] - df[imm_col]
    pcts = np.where(df[imm_col] > 0, diffs / df[imm_col] * 100.0, 0.0)
    return {
        "n_decisions": int(len(df)),
        "mean_net_inr_qtl": round(float(df[net_col].mean()), 2),
        "median_net_inr_qtl": round(float(df[net_col].median()), 2),
        "mean_diff_vs_sell_now_inr": round(float(diffs.mean()), 2),
        "median_diff_vs_sell_now_inr": round(float(diffs.median()), 2),
        "mean_gain_pct": round(float(np.mean(pcts)), 2),
        "median_gain_pct": round(float(np.median(pcts)), 2),
        "pct_worse_than_sell_now": round(float((diffs < -1e-6).mean() * 100.0), 2),
        "downside_p05_inr": round(float(np.percentile(diffs, 5)), 2),
        "downside_p10_inr": round(float(np.percentile(diffs, 10)), 2),
        "worst_diff_inr": round(float(diffs.min()), 2),
    }


def run_decision_backtest(
    master_df: pd.DataFrame | None = None,
    master_path: Path | str = Path("data/processed/master_dataset.parquet"),
    reports_dir: Path | str = Path("data/reports"),
    eval_start: str = "2025-03-01",
    eval_end: str = "2026-03-20",
    step_days: int = 7,
    refit_interval_days: int = 60,
    horizons: tuple[int, ...] = (7, 14, 30),
    quantity_quintals: float = 20.0,
    storage_available: bool = True,
    immediate_cash_required: bool = False,
    cfg: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Run leak-free expanding-window backtest of the decision engine vs fixed baselines."""
    resolved_cfg = cfg or load_config()
    msg_cfg = load_messages()
    intel_cfg = resolved_cfg.get("intelligence", {})
    alpha = float(resolved_cfg.get("conformal", {}).get("alpha", 0.2))
    cost_model = TransportCostModel.from_config(resolved_cfg)
    registry = build_market_registry(resolved_cfg)

    df = master_df.copy() if master_df is not None else pd.read_parquet(master_path)
    df["date"] = pd.to_datetime(df["date"], errors="coerce").dt.normalize()
    df["modal_price"] = pd.to_numeric(df["modal_price"], errors="coerce")
    df = df.dropna(subset=["date", "modal_price"])
    df = df[df["modal_price"] > 0].copy()
    df["commodity"] = df["commodity"].map(normalize_commodity_name)
    df["market"] = df["market"].map(normalize_market_name)

    start_ts = pd.Timestamp(eval_start).normalize()
    end_ts = pd.Timestamp(eval_end).normalize()
    block_starts = list(pd.date_range(start_ts, end_ts, freq=f"{refit_interval_days}D"))
    if not block_starts:
        block_starts = [start_ts]

    # Pre-index daily price maps for fast lookup of market availability & alt mandis
    price_lookup: dict[tuple[str, str], dict[pd.Timestamp, float]] = {}
    for (mkt, crop), grp in df.groupby(["market", "commodity"]):
        daily_med = grp.groupby("date")["modal_price"].median()
        price_lookup[(str(mkt), str(crop))] = daily_med.to_dict()

    # Pre-cache mandi comparison per (crop, date, origin_market) to avoid redundant recomputation
    eval_dates = pd.date_range(start_ts, end_ts, freq=f"{step_days}D")
    mandi_comp_cache: dict[tuple[str, str, pd.Timestamp], Any] = {}

    detail_rows: list[dict[str, Any]] = []
    pairs = sorted(df[["market", "commodity"]].drop_duplicates().values.tolist())

    for mkt_name, crop_name in pairs:
        sub = (
            df[(df["market"] == mkt_name) & (df["commodity"] == crop_name)]
            .groupby("date", as_index=False)
            .agg(
                modal_price=("modal_price", "median"),
                rain_mm=("rain_mm", "mean"),
                temperature_max=("temperature_max", "mean"),
                temperature_min=("temperature_min", "mean"),
            )
            .sort_values("date")
            .set_index("date")
        )
        if len(sub) < 120:
            continue

        crop_cfg = intel_cfg.get("crops", {}).get(crop_name, {})
        storage_cost_wk = float(crop_cfg.get("storage_cost_per_quintal_per_week", 25.0))
        spoilage_wk = float(crop_cfg.get("spoilage_rate_per_week", 0.02))
        perishability = str(crop_cfg.get("perishability", "medium"))
        p_map = price_lookup[(mkt_name, crop_name)]

        # Build features on continuous range up to end_ts + 35 days (row t uses <= t only)
        max_dt = min(sub.index.max(), end_ts + pd.Timedelta(days=max(horizons) + 5))
        full_idx = pd.date_range(sub.index.min(), max_dt, freq="D")
        cal = sub.reindex(full_idx)
        cal.index.name = "date"
        feat_all = build_features(cal, horizons=list(horizons))
        fcols = get_model_feature_columns(feat_all)

        for b_idx, b_start in enumerate(block_starts):
            b_end = (
                block_starts[b_idx + 1] - pd.Timedelta(days=1)
                if b_idx + 1 < len(block_starts)
                else end_ts
            )
            block_dates = [d for d in eval_dates if b_start <= d <= b_end and d in p_map]
            if not block_dates:
                continue

            # Fit per-horizon models strictly on data whose targets (t + h) <= b_start
            models_by_h: dict[int, dict[str, Any]] = {}
            for h in horizons:
                tcol = f"target_h{h}"
                cutoff = b_start - pd.Timedelta(days=h)
                hist_valid = feat_all[
                    (feat_all.index <= cutoff)
                    & feat_all["price_lag_0"].notna()
                    & feat_all[tcol].notna()
                ]
                if len(hist_valid) < 60:
                    continue

                cal_n = min(60, max(15, len(hist_valid) // 4))
                fit_end = max(30, len(hist_valid) - cal_n - h)
                tr_h = hist_valid.iloc[:fit_end]
                va_h = hist_valid.iloc[max(fit_end, len(hist_valid) - cal_n):]

                cal_mod = make_lgbm(n_estimators=120).fit(tr_h[fcols], tr_h[tcol])
                va_preds = np.maximum(0.0, cal_mod.predict(va_h[fcols]))
                va_true = va_h[tcol].to_numpy(dtype=float)
                resids = np.abs(va_true - va_preds)

                if len(resids) >= 16:
                    half = len(resids) // 2
                    e_lo, e_hi = conformal_interval(resids[:half], va_preds[half:], alpha=alpha)
                    emp_cov = empirical_coverage(va_true[half:], np.maximum(0.0, e_lo), e_hi)
                else:
                    emp_cov = 1.0 - alpha

                full_mod = make_lgbm(n_estimators=120).fit(hist_valid[fcols], hist_valid[tcol])
                models_by_h[h] = {
                    "model": full_mod,
                    "residuals": resids,
                    "emp_cov": emp_cov,
                    "err": {
                        "mae": mae(va_true, va_preds),
                        "rmse": rmse(va_true, va_preds),
                        "smape": smape(va_true, va_preds),
                    },
                }

            if len(models_by_h) < len(horizons):
                continue

            for t in block_dates:
                if t not in feat_all.index or pd.isna(feat_all.at[t, "price_lag_0"]):
                    continue
                price_now = float(p_map[t])
                imm_net = _realize_wait_net(
                    realized_price=price_now,
                    days_held=0,
                    storage_cost_per_qtl_wk=storage_cost_wk,
                    spoilage_rate_per_wk=spoilage_wk,
                    cost_model=cost_model,
                    quantity_quintals=quantity_quintals,
                )

                # Realized net outcomes for Wait 7d / 14d / 30d
                wait_nets: dict[int, float] = {}
                missing_future = False
                for h in horizons:
                    sell_dt, future_p = _find_available_price(p_map, t + pd.Timedelta(days=h))
                    if sell_dt is None or future_p is None:
                        missing_future = True
                        break
                    days_held = (sell_dt - t).days
                    wait_nets[h] = _realize_wait_net(
                        realized_price=future_p,
                        days_held=days_held,
                        storage_cost_per_qtl_wk=storage_cost_wk,
                        spoilage_rate_per_wk=spoilage_wk,
                        cost_model=cost_model,
                        quantity_quintals=quantity_quintals,
                    )
                if missing_future:
                    continue

                # Nearby mandi comparison using strictly <= t prices (lightweight slice)
                cache_key = (crop_name, mkt_name, t)
                if cache_key not in mandi_comp_cache:
                    snap_rows = []
                    for (pmkt, pcrop), pdict in price_lookup.items():
                        if pcrop != crop_name:
                            continue
                        avail_dts = [d for d in pdict if d <= t]
                        if avail_dts:
                            ld = max(avail_dts)
                            snap_rows.append(
                                {
                                    "date": ld,
                                    "market": pmkt,
                                    "commodity": pcrop,
                                    "modal_price": pdict[ld],
                                }
                            )
                    snap_df = pd.DataFrame(snap_rows)
                    mandi_comp_cache[cache_key] = compare_nearby_mandis(
                        prices_df=snap_df,
                        crop=crop_name,
                        origin_market=mkt_name,
                        quantity_quintals=quantity_quintals,
                        as_of_date=t,
                        cost_model=cost_model,
                        market_registry=registry,
                        cfg=resolved_cfg,
                    )
                m_comp = mandi_comp_cache[cache_key]

                row_X = feat_all.loc[[t], fcols]
                farmer = FarmerContext(
                    crop=crop_name,
                    current_market=mkt_name,
                    harvest_quantity_quintals=quantity_quintals,
                    storage_available=storage_available,
                    storage_cost_per_quintal_per_week=storage_cost_wk,
                    immediate_cash_required=immediate_cash_required,
                    crop_perishability=perishability,
                    spoilage_rate_per_week=spoilage_wk,
                )

                for h in horizons:
                    m_info = models_by_h[h]
                    pt_pred = float(np.maximum(0.0, m_info["model"].predict(row_X)[0]))
                    lo_raw, hi_raw = conformal_interval(
                        m_info["residuals"], pt_pred, alpha=alpha
                    )
                    lo_val = min(pt_pred, max(0.0, float(lo_raw)))
                    hi_val = max(pt_pred, float(hi_raw))

                    risk_res = analyze_forecast_risk(
                        crop=crop_name,
                        market=mkt_name,
                        current_price=price_now,
                        predicted_price=pt_pred,
                        lower_bound=lo_val,
                        upper_bound=hi_val,
                        forecast_horizon_days=h,
                        data_date=str(t.date()),
                        as_of_date=str(t.date()),
                        nominal_coverage=1.0 - alpha,
                        empirical_holdout_coverage=m_info["emp_cov"],
                        historical_model_error=m_info["err"],
                        cfg=resolved_cfg,
                    )
                    decision = evaluate_farmer_decision(
                        farmer=farmer,
                        risk_result=risk_res,
                        mandi_comparison=m_comp,
                        cfg=resolved_cfg,
                        messages=msg_cfg,
                    )

                    rec = decision.recommendation
                    if rec == "CONSIDER_WAITING":
                        rec_net = wait_nets[h]
                    elif rec == "CONSIDER_ANOTHER_MANDI" and decision.alternative_mandi:
                        alt_mkt = decision.alternative_mandi["market_name"]
                        alt_map = price_lookup.get((alt_mkt, crop_name), {})
                        alt_dt, alt_p = _find_available_price(alt_map, t, max_wait_holiday_days=1)
                        if alt_dt is not None and alt_p is not None:
                            dist_km = float(decision.alternative_mandi.get("distance_km") or 50.0)
                            alt_exp = cost_model.estimate_expenses_per_quintal(
                                distance_km=dist_km,
                                quantity_quintals=quantity_quintals,
                                modal_price_per_quintal=alt_p,
                            )["total_expenses_per_quintal"]
                            rec_net = alt_p - alt_exp
                        else:
                            rec_net = imm_net
                    else:
                        rec_net = imm_net

                    detail_rows.append(
                        {
                            "date": str(t.date()),
                            "crop": crop_name,
                            "market": mkt_name,
                            "horizon": h,
                            "price_now": round(price_now, 2),
                            "predicted_price": round(pt_pred, 2),
                            "recommendation": rec,
                            "reliability": risk_res.reliability,
                            "sell_immediately_net": round(imm_net, 2),
                            "wait_7d_net": round(wait_nets[7], 2),
                            "wait_14d_net": round(wait_nets[14], 2),
                            "wait_30d_net": round(wait_nets[30], 2),
                            "recommended_net": round(rec_net, 2),
                            "fixed_horizon_wait_net": round(wait_nets[h], 2),
                        }
                    )

    details_df = pd.DataFrame(detail_rows)
    rep_dir = Path(reports_dir)
    rep_dir.mkdir(parents=True, exist_ok=True)

    if details_df.empty:
        return {
            "details": details_df,
            "overall_summary": pd.DataFrame(),
            "by_crop": pd.DataFrame(),
            "by_market": pd.DataFrame(),
            "by_horizon": pd.DataFrame(),
        }

    # Overall comparison across strategies (unique (date, crop, market) for fixed baselines)
    base_unique = details_df.drop_duplicates(subset=["date", "crop", "market"])
    imm_col = "sell_immediately_net"
    overall_rows = [
        {
            "strategy": "sell_immediately",
            **_summarize_strategy_group(base_unique, imm_col, imm_col),
        },
        {
            "strategy": "wait_7d",
            **_summarize_strategy_group(base_unique, "wait_7d_net", "sell_immediately_net"),
        },
        {
            "strategy": "wait_14d",
            **_summarize_strategy_group(base_unique, "wait_14d_net", "sell_immediately_net"),
        },
        {
            "strategy": "wait_30d",
            **_summarize_strategy_group(base_unique, "wait_30d_net", "sell_immediately_net"),
        },
        {
            "strategy": "recommended_all_horizons",
            **_summarize_strategy_group(details_df, "recommended_net", "sell_immediately_net"),
        },
    ]
    for h in horizons:
        sub_h = details_df[details_df["horizon"] == h]
        overall_rows.append(
            {
                "strategy": f"recommended_h{h}",
                **_summarize_strategy_group(sub_h, "recommended_net", "sell_immediately_net"),
            }
        )
    overall_df = pd.DataFrame(overall_rows)

    by_crop_rows: list[dict[str, Any]] = []
    for crop_n, grp in details_df.groupby("crop", sort=True):
        b_grp = grp.drop_duplicates(subset=["date", "market"])
        for strat, col, src_df in (
            ("sell_immediately", "sell_immediately_net", b_grp),
            ("wait_7d", "wait_7d_net", b_grp),
            ("wait_14d", "wait_14d_net", b_grp),
            ("wait_30d", "wait_30d_net", b_grp),
            ("recommended", "recommended_net", grp),
        ):
            by_crop_rows.append(
                {
                    "crop": crop_n,
                    "strategy": strat,
                    **_summarize_strategy_group(src_df, col, "sell_immediately_net"),
                }
            )
    by_crop_df = pd.DataFrame(by_crop_rows)

    by_mkt_rows: list[dict[str, Any]] = []
    for mkt_n, grp in details_df.groupby("market", sort=True):
        b_grp = grp.drop_duplicates(subset=["date", "crop"])
        for strat, col, src_df in (
            ("sell_immediately", "sell_immediately_net", b_grp),
            ("wait_14d", "wait_14d_net", b_grp),
            ("recommended", "recommended_net", grp),
        ):
            by_mkt_rows.append(
                {
                    "market": mkt_n,
                    "strategy": strat,
                    **_summarize_strategy_group(src_df, col, "sell_immediately_net"),
                }
            )
    by_market_df = pd.DataFrame(by_mkt_rows)

    by_horizon_rows: list[dict[str, Any]] = []
    for h_val, grp in details_df.groupby("horizon", sort=True):
        by_horizon_rows.append(
            {
                "horizon": int(h_val),
                "strategy": f"wait_{int(h_val)}d",
                **_summarize_strategy_group(grp, "fixed_horizon_wait_net", "sell_immediately_net"),
            }
        )
        by_horizon_rows.append(
            {
                "horizon": int(h_val),
                "strategy": "recommended",
                **_summarize_strategy_group(grp, "recommended_net", "sell_immediately_net"),
            }
        )
    by_horizon_df = pd.DataFrame(by_horizon_rows)

    details_df.to_csv(rep_dir / "decision_backtest_details.csv", index=False)
    overall_df.to_csv(rep_dir / "decision_backtest_summary.csv", index=False)
    by_crop_df.to_csv(rep_dir / "decision_backtest_by_crop.csv", index=False)
    by_market_df.to_csv(rep_dir / "decision_backtest_by_market.csv", index=False)
    by_horizon_df.to_csv(rep_dir / "decision_backtest_by_horizon.csv", index=False)

    return {
        "details": details_df,
        "overall_summary": overall_df,
        "by_crop": by_crop_df,
        "by_market": by_market_df,
        "by_horizon": by_horizon_df,
        "note": (
            "Simulated historical backtest across 2025-2026 Gujarat mandi records using "
            "past-only information at each timestamp; not a guarantee of future farmer income."
        ),
    }


if __name__ == "__main__":
    out = run_decision_backtest()
    print("=== OVERALL DECISION BACKTEST SUMMARY ===")
    print(out["overall_summary"].to_string(index=False))
    print("\n=== BY CROP ===")
    print(out["by_crop"].to_string(index=False))
    print("\n=== BY HORIZON ===")
    print(out["by_horizon"].to_string(index=False))
