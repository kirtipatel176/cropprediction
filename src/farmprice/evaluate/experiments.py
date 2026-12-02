"""Walk-forward model comparison, untouched holdout evaluation, and MLflow tracking."""

from __future__ import annotations

import hashlib
import json
import logging
from pathlib import Path
from typing import Any

import joblib
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from farmprice.config import load_config
from farmprice.evaluate.metrics import directional_accuracy, mae, mase, rmse, smape
from farmprice.features.build import build_features, get_model_feature_columns
from farmprice.models.baselines import (
    MovingAverageBaseline,
    NaiveLastPrice,
    SeasonalNaiveBaseline,
)
from farmprice.models.deep import assess_deep_learning_justification, make_mlp_benchmark
from farmprice.models.ensemble import fit_nonnegative_weights, weighted_average
from farmprice.models.gbm import make_lgbm, tune_lgbm_optuna
from farmprice.models.stat_models import ETSForecaster, ProphetForecaster, SARIMAForecaster

logger = logging.getLogger(__name__)

VAL_START = pd.Timestamp("2025-01-01")
VAL_END = pd.Timestamp("2025-12-31")
HOLDOUT_START = pd.Timestamp("2026-01-01")
HOLDOUT_END = pd.Timestamp("2026-04-20")


def _dataset_version(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()[:12]


def _compute_metrics(
    y_true: np.ndarray,
    y_pred: np.ndarray,
    price_now: np.ndarray,
    y_train_daily: np.ndarray,
    horizon: int,
) -> dict[str, float]:
    try:
        mase_val = mase(y_true, y_pred, y_train_daily, m=horizon)
    except ValueError:
        mase_val = float("nan")
    return {
        "mae": mae(y_true, y_pred),
        "rmse": rmse(y_true, y_pred),
        "smape": smape(y_true, y_pred),
        "mase": mase_val,
        "directional_accuracy": directional_accuracy(price_now, y_true, y_pred),
        "n_obs": int(len(y_true)),
    }


def _build_series_calendar(
    master_df: pd.DataFrame, market: str, commodity: str, horizon: int
) -> tuple[pd.DataFrame, pd.Series]:
    sub = master_df[
        (master_df["market"] == market)
        & (master_df["commodity"] == commodity)
        & (master_df["date"] <= HOLDOUT_END)
    ].copy()
    sub = sub.sort_values("date").drop_duplicates("date").set_index("date")
    full_idx = pd.date_range(sub.index.min(), sub.index.max(), freq="D")
    cal = sub.reindex(full_idx)
    cal.index.name = "date"
    feat = build_features(cal, horizons=[horizon])
    raw_daily_filled = pd.to_numeric(cal["modal_price"], errors="coerce").ffill().bfill()
    valid = feat[feat["price_lag_0"].notna() & feat[f"target_h{horizon}"].notna()].copy()
    return valid, raw_daily_filled


def _make_model_factories(
    horizon: int, tuned_params: dict[str, Any]
) -> dict[str, Any]:
    return {
        "naive": NaiveLastPrice,
        "seasonal_naive": lambda: SeasonalNaiveBaseline("price_lag_7"),
        "moving_avg_7d": MovingAverageBaseline,
        "ets": lambda: ETSForecaster(horizon=horizon),
        "sarima": lambda: SARIMAForecaster(horizon=horizon),
        "prophet": lambda: ProphetForecaster(horizon=horizon),
        "lightgbm": make_lgbm,
        "lightgbm_tuned": lambda: make_lgbm(**tuned_params),
        "mlp_benchmark": make_mlp_benchmark,
    }


def _generate_charts(
    val_df: pd.DataFrame,
    holdout_df: pd.DataFrame,
    holdout_preds: pd.DataFrame,
    out_dir: Path,
) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    # 1. Holdout MAE comparison across models & horizons
    agg = (
        holdout_df.groupby(["horizon", "model"], as_index=False)["mae"]
        .mean()
        .pivot(index="model", columns="horizon", values="mae")
    )
    ax = agg.plot(kind="bar", figsize=(11, 5))
    ax.set_title("Untouched 2026 Holdout MAE by Model and Forecast Horizon")
    ax.set_ylabel("Mean Absolute Error (Rs./Quintal)")
    ax.grid(axis="y", alpha=0.3)
    plt.xticks(rotation=30, ha="right")
    plt.tight_layout()
    plt.savefig(out_dir / "model_comparison_charts.png", dpi=150)
    plt.close()

    # 2. Sample Actual vs Predicted on Holdout (Dahod Onion, 7d)
    sample = holdout_preds[
        (holdout_preds["commodity"] == "Onion")
        & (holdout_preds["horizon"] == 7)
        & (holdout_preds["model"].isin(["naive", "ets", "lightgbm", "ensemble"]))
    ]
    if not sample.empty:
        top_mkt = sample["market"].iloc[0]
        sub = sample[sample["market"] == top_mkt].sort_values("date")
        fig, ax2 = plt.subplots(figsize=(10, 4.5))
        truth = sub.drop_duplicates("date")
        ax2.plot(truth["date"], truth["y_true"], label="Actual (t+7)", linewidth=2.2, color="black")
        for mod_name, grp in sub.groupby("model"):
            ax2.plot(grp["date"], grp["y_pred"], linestyle="--", label=mod_name)
        ax2.set_title(f"2026 Holdout Actual vs Predicted ({top_mkt} - Onion, 7d Horizon)")
        ax2.set_ylabel("Modal Price (Rs./Quintal)")
        ax2.legend()
        ax2.grid(alpha=0.3)
        fig.tight_layout()
        fig.savefig(out_dir / "actual_vs_pred_sample.png", dpi=150)
        plt.close(fig)


def run_experiments(
    master_path: Path | str = Path("data/processed/master_dataset.parquet"),
    reports_dir: Path | str = Path("data/reports"),
    models_dir: Path | str = Path("models"),
    horizons: list[int] | None = None,
    optuna_trials: int = 4,
    use_mlflow: bool = True,
) -> dict[str, Any]:
    """Run full Phase 3 walk-forward validation, holdout evaluation, and tracking."""
    cfg = load_config()
    horizons = horizons or list(cfg.get("horizons", [7, 14, 30]))
    master_p = Path(master_path)
    rep_dir = Path(reports_dir)
    mod_dir = Path(models_dir)
    rep_dir.mkdir(parents=True, exist_ok=True)
    mod_dir.mkdir(parents=True, exist_ok=True)

    master_df = pd.read_parquet(master_p)
    master_df["date"] = pd.to_datetime(master_df["date"]).dt.normalize()
    data_ver = _dataset_version(master_p)

    # Assess deep learning feasibility on observed lengths up to HOLDOUT_END
    cont_df = master_df[master_df["date"] <= HOLDOUT_END]
    series_lengths = cont_df.groupby(["market", "commodity"])["date"].nunique().tolist()
    dl_assessment = assess_deep_learning_justification(series_lengths)

    fold_starts = list(pd.date_range(VAL_START, pd.Timestamp("2025-12-01"), freq="60D"))

    val_pred_rows: list[pd.DataFrame] = []
    holdout_pred_rows: list[pd.DataFrame] = []
    val_metric_rows: list[dict[str, Any]] = []
    holdout_metric_rows: list[dict[str, Any]] = []
    registry_entries: list[dict[str, Any]] = []

    pairs = sorted(cont_df[["market_id", "market", "commodity"]].drop_duplicates().values.tolist())

    for horizon in horizons:
        target_col = f"target_h{horizon}"

        # Build panel cache for all series at this horizon for global LightGBM comparison
        series_cache: dict[tuple[str, str], tuple[pd.DataFrame, pd.Series, list[str]]] = {}
        panel_parts: list[pd.DataFrame] = []
        for market_id, market, commodity in pairs:
            feat_df, raw_daily = _build_series_calendar(master_df, market, commodity, horizon)
            fcols = get_model_feature_columns(feat_df)
            series_cache[(market, commodity)] = (feat_df, raw_daily, fcols)
            tagged = feat_df.copy()
            tagged["market_id"] = market_id
            tagged["market"] = market
            tagged["commodity"] = commodity
            panel_parts.append(tagged.reset_index())

        panel_all = pd.concat(panel_parts, ignore_index=True)
        panel_all["market_code"] = panel_all["market_id"].astype("category").cat.codes
        common_fcols = list(series_cache[pairs[0][1], pairs[0][2]][2]) + ["market_code"]

        # Pooled LightGBM per crop & horizon evaluated on the exact same folds and holdout
        for commodity in sorted(cont_df["commodity"].unique()):
            crop_panel = panel_all[panel_all["commodity"] == commodity].copy()
            for fold_idx, f_start in enumerate(fold_starts):
                cutoff = f_start - pd.Timedelta(days=horizon)
                f_end = min(VAL_END, f_start + pd.Timedelta(days=29))
                tr_p = crop_panel[crop_panel["date"] <= cutoff]
                te_p = crop_panel[(crop_panel["date"] >= f_start) & (crop_panel["date"] <= f_end)]
                if len(tr_p) < 50 or te_p.empty:
                    continue
                g_mod = make_lgbm()
                g_mod.fit(tr_p[common_fcols], tr_p[target_col])
                preds = g_mod.predict(te_p[common_fcols])
                val_pred_rows.append(
                    pd.DataFrame(
                        {
                            "model": "lightgbm_global",
                            "commodity": commodity,
                            "market": te_p["market"].values,
                            "horizon": horizon,
                            "fold": fold_idx + 1,
                            "fold_start": f_start,
                            "date": te_p["date"].values,
                            "price_now": te_p["price_lag_0"].values,
                            "y_true": te_p[target_col].values,
                            "y_pred": preds,
                        }
                    )
                )

            # Global LightGBM holdout
            h_cutoff = HOLDOUT_START - pd.Timedelta(days=horizon)
            tr_h = crop_panel[crop_panel["date"] <= h_cutoff]
            te_h = crop_panel[crop_panel["date"] >= HOLDOUT_START]
            if not tr_h.empty and not te_h.empty:
                g_mod_h = make_lgbm()
                g_mod_h.fit(tr_h[common_fcols], tr_h[target_col])
                h_preds = g_mod_h.predict(te_h[common_fcols])
                holdout_pred_rows.append(
                    pd.DataFrame(
                        {
                            "model": "lightgbm_global",
                            "commodity": commodity,
                            "market": te_h["market"].values,
                            "horizon": horizon,
                            "date": te_h["date"].values,
                            "price_now": te_h["price_lag_0"].values,
                            "y_true": te_h[target_col].values,
                            "y_pred": h_preds,
                        }
                    )
                )

        # Per-(market, crop) individual models on identical walk-forward folds
        for _market_id, market, commodity in pairs:
            feat_df, raw_daily, fcols = series_cache[(market, commodity)]
            pre_val_cutoff = VAL_START - pd.Timedelta(days=horizon)
            pre_val_train = feat_df[feat_df.index <= pre_val_cutoff]

            tuned_params = (
                tune_lgbm_optuna(
                    pre_val_train[fcols],
                    pre_val_train[target_col],
                    horizon=horizon,
                    n_trials=optuna_trials,
                )
                if len(pre_val_train) >= 80
                else {}
            )
            factories = _make_model_factories(horizon, tuned_params)

            for model_name, factory in factories.items():
                for fold_idx, f_start in enumerate(fold_starts):
                    cutoff = f_start - pd.Timedelta(days=horizon)
                    f_end = min(VAL_END, f_start + pd.Timedelta(days=29))
                    tr = feat_df[feat_df.index <= cutoff]
                    te = feat_df[(feat_df.index >= f_start) & (feat_df.index <= f_end)]
                    if len(tr) < 40 or te.empty:
                        continue
                    model = factory()
                    model.fit(tr[fcols], tr[target_col])
                    preds = model.predict(te[fcols])
                    val_pred_rows.append(
                        pd.DataFrame(
                            {
                                "model": model_name,
                                "commodity": commodity,
                                "market": market,
                                "horizon": horizon,
                                "fold": fold_idx + 1,
                                "fold_start": f_start,
                                "date": te.index,
                                "price_now": te["price_lag_0"].values,
                                "y_true": te[target_col].values,
                                "y_pred": preds,
                            }
                        )
                    )

                # Holdout fit strictly before HOLDOUT_START - horizon
                h_cutoff = HOLDOUT_START - pd.Timedelta(days=horizon)
                tr_h = feat_df[feat_df.index <= h_cutoff]
                te_h = feat_df[feat_df.index >= HOLDOUT_START]
                if len(tr_h) >= 40 and not te_h.empty:
                    h_mod = factory()
                    h_mod.fit(tr_h[fcols], tr_h[target_col])
                    h_preds = h_mod.predict(te_h[fcols])
                    holdout_pred_rows.append(
                        pd.DataFrame(
                            {
                                "model": model_name,
                                "commodity": commodity,
                                "market": market,
                                "horizon": horizon,
                                "date": te_h.index,
                                "price_now": te_h["price_lag_0"].values,
                                "y_true": te_h[target_col].values,
                                "y_pred": h_preds,
                            }
                        )
                    )

    val_preds_df = pd.concat(val_pred_rows, ignore_index=True)
    holdout_preds_df = pd.concat(holdout_pred_rows, ignore_index=True)

    # Build validation-weighted Ensemble (best stat + best LightGBM learned on 2025 validation)
    ensemble_val_parts: list[pd.DataFrame] = []
    ensemble_holdout_parts: list[pd.DataFrame] = []
    stat_candidates = ["ets", "sarima", "prophet"]
    gbm_candidates = ["lightgbm", "lightgbm_tuned", "lightgbm_global"]

    for horizon in horizons:
        for market_id, market, commodity in pairs:
            vp = val_preds_df[
                (val_preds_df["horizon"] == horizon)
                & (val_preds_df["market"] == market)
                & (val_preds_df["commodity"] == commodity)
            ]
            hp = holdout_preds_df[
                (holdout_preds_df["horizon"] == horizon)
                & (holdout_preds_df["market"] == market)
                & (holdout_preds_df["commodity"] == commodity)
            ]
            if vp.empty:
                continue

            maes = {
                str(m): mae(g["y_true"], g["y_pred"])
                for m, g in vp.groupby("model")
            }
            best_stat = min(
                (m for m in stat_candidates if m in maes),
                key=lambda m: float(maes[m]),
            )
            best_gbm = min(
                (m for m in gbm_candidates if m in maes),
                key=lambda m: float(maes[m]),
            )

            piv_v = vp[vp["model"].isin([best_stat, best_gbm])].pivot(
                index=["fold", "fold_start", "date", "price_now", "y_true"],
                columns="model",
                values="y_pred",
            ).dropna()
            if piv_v.empty:
                continue

            # Expanding out-of-fold validation weights so validation MAE stays leak-free
            folds_sorted = sorted(piv_v.index.get_level_values("fold").unique())
            for f_num in folds_sorted:
                cur = piv_v.xs(f_num, level="fold", drop_level=False)
                prev = piv_v[piv_v.index.get_level_values("fold") < f_num]
                w = (
                    fit_nonnegative_weights(
                        [prev[best_stat].values, prev[best_gbm].values],
                        prev.index.get_level_values("y_true").to_numpy(),
                    )
                    if len(prev) >= 15
                    else np.array([0.5, 0.5])
                )
                ens_p = weighted_average([cur[best_stat].values, cur[best_gbm].values], w)
                ensemble_val_parts.append(
                    pd.DataFrame(
                        {
                            "model": "ensemble",
                            "commodity": commodity,
                            "market": market,
                            "horizon": horizon,
                            "fold": cur.index.get_level_values("fold"),
                            "fold_start": cur.index.get_level_values("fold_start"),
                            "date": cur.index.get_level_values("date"),
                            "price_now": cur.index.get_level_values("price_now"),
                            "y_true": cur.index.get_level_values("y_true"),
                            "y_pred": ens_p,
                        }
                    )
                )

            # Final ensemble weights learned on all 2025 validation, applied to 2026 holdout
            final_w = fit_nonnegative_weights(
                [piv_v[best_stat].values, piv_v[best_gbm].values],
                piv_v.index.get_level_values("y_true").to_numpy(),
            )
            piv_h = hp[hp["model"].isin([best_stat, best_gbm])].pivot(
                index=["date", "price_now", "y_true"], columns="model", values="y_pred"
            ).dropna()
            if not piv_h.empty:
                ens_h = weighted_average([piv_h[best_stat].values, piv_h[best_gbm].values], final_w)
                ensemble_holdout_parts.append(
                    pd.DataFrame(
                        {
                            "model": "ensemble",
                            "commodity": commodity,
                            "market": market,
                            "horizon": horizon,
                            "date": piv_h.index.get_level_values("date"),
                            "price_now": piv_h.index.get_level_values("price_now"),
                            "y_true": piv_h.index.get_level_values("y_true"),
                            "y_pred": ens_h,
                        }
                    )
                )

            # Save best LightGBM artifact + metadata per (market, crop, horizon)
            feat_df, _ = _build_series_calendar(master_df, market, commodity, horizon)
            fcols = get_model_feature_columns(feat_df)
            full_train = feat_df[feat_df.index <= HOLDOUT_END - pd.Timedelta(days=horizon)]
            art_model = make_lgbm()
            art_model.fit(full_train[fcols], full_train[f"target_h{horizon}"])
            art_dir = mod_dir / f"h{horizon}"
            art_dir.mkdir(parents=True, exist_ok=True)
            art_path = art_dir / f"{market_id}_{commodity.lower()}_lgbm.joblib"
            joblib.dump({"model": art_model, "features": fcols}, art_path)
            registry_entries.append(
                {
                    "market_id": market_id,
                    "market": market,
                    "commodity": commodity,
                    "horizon": horizon,
                    "ensemble_components": [best_stat, best_gbm],
                    "ensemble_weights": [round(float(x), 4) for x in final_w],
                    "data_version": data_ver,
                    "artifact_path": str(art_path),
                }
            )

    if ensemble_val_parts:
        val_preds_df = pd.concat([val_preds_df, *ensemble_val_parts], ignore_index=True)
    if ensemble_holdout_parts:
        holdout_preds_df = pd.concat([holdout_preds_df, *ensemble_holdout_parts], ignore_index=True)

    # Aggregate validation metrics
    daily_train_cache = {
        (mkt, crop): (
            master_df[
                (master_df["market"] == mkt)
                & (master_df["commodity"] == crop)
                & (master_df["date"] < VAL_START)
            ]
            .sort_values("date")
            .drop_duplicates("date")
            .set_index("date")["modal_price"]
            .pipe(
                lambda s: s.reindex(pd.date_range(s.index.min(), s.index.max(), freq="D"))
                .ffill()
                .bfill()
            )
            .to_numpy(dtype=float)
        )
        for _, mkt, crop in pairs
    }

    for (model_name, commodity, market, horizon), grp in val_preds_df.groupby(
        ["model", "commodity", "market", "horizon"], sort=True
    ):
        met = _compute_metrics(
            grp["y_true"].to_numpy(dtype=float),
            grp["y_pred"].to_numpy(dtype=float),
            grp["price_now"].to_numpy(dtype=float),
            daily_train_cache[(market, commodity)],
            int(horizon),
        )
        val_metric_rows.append(
            {
                "split": "validation_2025",
                "model": model_name,
                "commodity": commodity,
                "market": market,
                "horizon": int(horizon),
                "folds": int(grp["fold"].nunique()),
                **met,
            }
        )

    for (model_name, commodity, market, horizon), grp in holdout_preds_df.groupby(
        ["model", "commodity", "market", "horizon"], sort=True
    ):
        met = _compute_metrics(
            grp["y_true"].to_numpy(dtype=float),
            grp["y_pred"].to_numpy(dtype=float),
            grp["price_now"].to_numpy(dtype=float),
            daily_train_cache[(market, commodity)],
            int(horizon),
        )
        holdout_metric_rows.append(
            {
                "split": "holdout_2026",
                "model": model_name,
                "commodity": commodity,
                "market": market,
                "horizon": int(horizon),
                **met,
            }
        )

    val_comp_df = pd.DataFrame(val_metric_rows)
    holdout_comp_df = pd.DataFrame(holdout_metric_rows)

    val_comp_df.to_csv(rep_dir / "model_comparison.csv", index=False)
    holdout_comp_df.to_csv(rep_dir / "holdout_evaluation.csv", index=False)

    # Best model per (commodity, horizon) aggregated across all 8 markets
    crop_h_summary = (
        holdout_comp_df.groupby(["commodity", "horizon", "model"], as_index=False)
        .agg(
            mae=("mae", "mean"),
            rmse=("rmse", "mean"),
            smape=("smape", "mean"),
            mase=("mase", "mean"),
            directional_accuracy=("directional_accuracy", "mean"),
            total_obs=("n_obs", "sum"),
        )
        .sort_values(["commodity", "horizon", "mae"])
    )
    crop_h_summary.to_csv(rep_dir / "best_model_per_crop_horizon.csv", index=False)

    _generate_charts(val_comp_df, holdout_comp_df, holdout_preds_df, rep_dir / "eda")

    # Save registry metadata
    registry_payload = {
        "data_version": data_ver,
        "validation_window": f"{VAL_START.date()}..{VAL_END.date()}",
        "holdout_window": f"{HOLDOUT_START.date()}..{HOLDOUT_END.date()}",
        "deep_learning_assessment": dl_assessment.__dict__,
        "entries": registry_entries,
    }
    (mod_dir / "registry.json").write_text(json.dumps(registry_payload, indent=2), encoding="utf-8")

    # Log aggregated crop-horizon-model runs to MLflow
    mlflow_experiment_id = None
    if use_mlflow:
        import mlflow

        mlflow.set_tracking_uri("file:mlruns")
        mlflow.set_experiment("farmprice_phase3_gujarat")
        for _, row in crop_h_summary.iterrows():
            with mlflow.start_run(
                run_name=f"{row['model']}_{row['commodity']}_h{int(row['horizon'])}"
            ) as run:
                mlflow_experiment_id = run.info.experiment_id
                mlflow.log_params(
                    {
                        "model": row["model"],
                        "commodity": row["commodity"],
                        "horizon": int(row["horizon"]),
                        "data_version": data_ver,
                        "validation_window": f"{VAL_START.date()}..{VAL_END.date()}",
                        "holdout_window": f"{HOLDOUT_START.date()}..{HOLDOUT_END.date()}",
                    }
                )
                mlflow.log_metrics(
                    {
                        "holdout_mae": float(row["mae"]),
                        "holdout_rmse": float(row["rmse"]),
                        "holdout_smape": float(row["smape"]),
                        "holdout_mase": float(row["mase"]),
                        "holdout_directional_accuracy": float(row["directional_accuracy"]),
                    }
                )

    return {
        "validation_rows": len(val_comp_df),
        "holdout_rows": len(holdout_comp_df),
        "crop_horizon_summary": crop_h_summary,
        "dl_assessment": dl_assessment,
        "mlflow_experiment_id": mlflow_experiment_id,
    }


if __name__ == "__main__":
    res = run_experiments()
    print("MLflow Experiment ID:", res["mlflow_experiment_id"])
    print("DL Assessment:", res["dl_assessment"].reason)
    print("\nTop models per crop & horizon (Untouched 2026 Holdout):")
    top_models = res["crop_horizon_summary"].groupby(["commodity", "horizon"]).head(3)
    print(top_models.to_string(index=False))
