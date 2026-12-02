"""Daily ingestion, cleaning, feature, forecast, intelligence, and alert pipeline."""

from __future__ import annotations

import argparse
import hashlib
import logging
import os
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import pandas as pd

from farmprice.advice.decision_engine import FarmerContext, evaluate_farmer_decision
from farmprice.clean.markets import normalize_commodity_name, normalize_market_name
from farmprice.clean.master import build_master_dataset
from farmprice.config import load_config
from farmprice.ingest.prices import ingest_historical, save_raw
from farmprice.ingest.weather import fetch_weather
from farmprice.intelligence.alerts import AlertPreferences, evaluate_alerts
from farmprice.intelligence.anomaly_detection import detect_market_anomalies
from farmprice.intelligence.mandi_comparison import compare_nearby_mandis
from farmprice.intelligence.market_trends import analyze_market_trends
from farmprice.intelligence.risk_analysis import generate_risk_aware_forecast
from farmprice.serve.bot import make_channel_sender
from farmprice.serve.database import DatabaseStore
from farmprice.serve.services.notification_service import NotificationService

logger = logging.getLogger(__name__)


def _dataset_version(df: pd.DataFrame) -> str:
    if df.empty:
        return "empty"
    sig = f"{len(df)}|{df['date'].min()}|{df['date'].max()}"
    return hashlib.sha256(sig.encode("utf-8")).hexdigest()[:12]


def run_data_stage(cfg: dict[str, Any]) -> list[Path]:
    """Run raw price and weather ingestion for configured crops and markets."""
    raw_dir = Path(cfg["project"]["paths"]["raw_dir"])
    tz = cfg["project"]["timezone"]
    end_dt = date.today()
    start_dt = end_dt - timedelta(days=7)

    saved: list[Path] = []
    try:
        ing_summary = ingest_historical(cfg, incremental=True)
        saved.extend(Path(p) for p in ing_summary.get("saved_files", []))
    except Exception as exc:
        logger.warning("Price ingestion skipped or partial: %s", exc)

    for mkt in cfg["region"]["markets"]:
        try:
            w_df = fetch_weather(
                lat=float(mkt["lat"]),
                lon=float(mkt["lon"]),
                start=start_dt,
                end=end_dt,
                timezone=tz,
            )
            saved.append(save_raw(w_df, f"weather_{mkt['name']}", raw_dir=raw_dir))
        except Exception as exc:
            logger.warning("Weather ingestion failed for %s: %s", mkt["name"], exc)

    return saved


def run_forecast_and_intelligence_stage(
    cfg: dict[str, Any],
    store: DatabaseStore,
    master_df: pd.DataFrame,
) -> dict[str, Any]:
    """Generate cached forecasts, detect anomalies, evaluate alerts, and check freshness."""
    if master_df.empty:
        return {"forecasts_generated": 0, "anomalies_saved": 0, "alerts_dispatched": 0}

    models_dir = Path(cfg["project"]["paths"].get("models_dir", "models"))
    horizons = list(cfg.get("horizons", [7, 14, 30]))
    ds_ver = _dataset_version(master_df)
    forecasts_generated = 0

    store.sync_reference_data(cfg)
    store.sync_master_dataframe(master_df, limit_if_populated=True)

    # 1. Generate and cache forecasts for all configured (market, crop, horizon)
    latest_forecasts: dict[tuple[str, str, int], Any] = {}
    for mkt in cfg.get("region", {}).get("markets", []):
        mkt_id = str(mkt["id"])
        mkt_name = normalize_market_name(mkt["name"])
        for crop_cfg in cfg.get("crops", []):
            crop_name = normalize_commodity_name(crop_cfg["name"])
            for h in horizons:
                res, _ = generate_risk_aware_forecast(
                    master_df=master_df,
                    crop=crop_name,
                    market=mkt_name,
                    horizon_days=int(h),
                    models_dir=models_dir,
                    cfg=cfg,
                )
                if res is not None:
                    store.save_forecast(res.to_dict(), market_id=mkt_id, dataset_version=ds_ver)
                    store.put_advice(
                        {
                            "crop": res.crop,
                            "market": res.market,
                            "horizon": res.forecast_horizon_days,
                            "action": "wait" if res.expected_change_pct >= 3.0 else "sell_soon",
                            "confidence": res.reliability,
                            "expected_change_pct": res.expected_change_pct,
                            "data_date": res.data_date,
                        }
                    )
                    latest_forecasts[(crop_name.lower(), mkt_name.lower(), int(h))] = res
                    forecasts_generated += 1

    # 2. Update market intelligence (anomalies & trends)
    anomalies = detect_market_anomalies(master_df, lookback_days=30)
    anomalies_saved = store.save_anomalies([a.to_dict() for a in anomalies[:200]])
    _ = analyze_market_trends(master_df, anomaly_lookback_days=30)

    # 3. Trigger eligible alerts for consented subscribers
    notif_svc = NotificationService()
    notif_svc.dispatcher._sender_fn = make_channel_sender(store)
    alerts_dispatched = 0

    for sub in store.list_enabled_alert_subscriptions():
        valid_keys = set(AlertPreferences.__dataclass_fields__.keys())
        prefs = AlertPreferences(**{k: v for k, v in sub.items() if k in valid_keys})
        sub_crop = normalize_commodity_name(prefs.crop)
        sub_mkt = normalize_market_name(prefs.market)
        risk_res = latest_forecasts.get((sub_crop.lower(), sub_mkt.lower(), 7))

        # Latest and previous observed modal price
        sub_df = master_df[
            (
                master_df["commodity"].map(normalize_commodity_name).str.casefold()
                == sub_crop.casefold()
            )
            & (master_df["market"].map(normalize_market_name).str.casefold() == sub_mkt.casefold())
        ].sort_values("date")
        curr_p = float(sub_df["modal_price"].iloc[-1]) if len(sub_df) >= 1 else None
        prev_p = float(sub_df["modal_price"].iloc[-2]) if len(sub_df) >= 2 else None
        p_date = str(pd.to_datetime(sub_df["date"].iloc[-1]).date()) if len(sub_df) >= 1 else None

        try:
            mandi_comp = compare_nearby_mandis(
                prices_df=master_df,
                crop=sub_crop,
                origin_market=sub_mkt,
                quantity_quintals=20.0,
                cfg=cfg,
            )
        except Exception:
            mandi_comp = None

        decision = (
            evaluate_farmer_decision(
                farmer=FarmerContext(
                    crop=sub_crop,
                    current_market=sub_mkt,
                    harvest_quantity_quintals=20.0,
                    storage_available=True,
                ),
                risk_result=risk_res,
                mandi_comparison=mandi_comp,
                cfg=cfg,
                dataset_version=ds_ver,
            )
            if risk_res is not None
            else None
        )

        triggered = evaluate_alerts(
            prefs=prefs,
            current_price=curr_p,
            previous_price=prev_p,
            price_date=p_date,
            risk_result=risk_res,
            mandi_comparison=mandi_comp,
            anomalies=anomalies,
            decision=decision,
        )
        if triggered:
            res_list = notif_svc.dispatch_and_persist(
                store=store,
                alerts=triggered,
                prefs=prefs,
                channel_target=sub.get("channel_target"),
            )
            alerts_dispatched += sum(1 for r in res_list if r.delivery_status == "sent")

    # 4. Data freshness check
    max_dt = pd.to_datetime(master_df["date"], errors="coerce").max()
    days_old = (
        max(0, int((pd.Timestamp.today().normalize() - max_dt.normalize()).days))
        if pd.notna(max_dt)
        else 999
    )
    stale_thresh = int(cfg.get("intelligence", {}).get("stale_days_threshold", 3))

    return {
        "forecasts_generated": forecasts_generated,
        "anomalies_detected": len(anomalies),
        "anomalies_saved": anomalies_saved,
        "alerts_dispatched": alerts_dispatched,
        "latest_price_date": str(max_dt.date()) if pd.notna(max_dt) else None,
        "days_since_update": days_old,
        "freshness_status": "fresh" if days_old <= stale_thresh else "stale",
        "dataset_version": ds_ver,
    }


def run_daily(
    stage: str = "all",
    database_url: str | None = None,
    skip_ingest: bool = False,
) -> dict[str, Any]:
    """Execute the daily FarmPrice Advisor pipeline with execution logging."""
    cfg = load_config()
    db_url = database_url or os.getenv("DATABASE_URL", "").strip() or "sqlite:///data/farmprice.db"
    store = DatabaseStore(db_url)
    started_at = datetime.now(timezone.utc)
    summary: dict[str, Any] = {"stage": stage, "status": "ok"}

    try:
        if stage in ("all", "data") and not skip_ingest:
            saved_files = run_data_stage(cfg)
            summary["raw_files_saved"] = len(saved_files)

        if stage in ("all", "clean", "features") and not skip_ingest:
            master_res = build_master_dataset(cfg, fetch_weather_live=True)
            summary["master_rows"] = master_res.get("master_rows", 0)

        master_path = (
            Path(cfg["project"]["paths"].get("processed_dir", "data/processed"))
            / "master_dataset.parquet"
        )
        master_df = pd.read_parquet(master_path) if master_path.exists() else pd.DataFrame()
        if not master_df.empty:
            max_dt = pd.to_datetime(master_df["date"], errors="coerce").max()
            if pd.notna(max_dt):
                store.set_latest_price_date(str(max_dt.date()))

        if stage in ("all", "forecast", "intelligence"):
            intel_summary = run_forecast_and_intelligence_stage(cfg, store, master_df)
            summary.update(intel_summary)

        store.record_pipeline_run(
            pipeline_name="daily",
            stage=stage,
            status="success",
            records_processed=int(len(master_df)),
            dataset_version=summary.get("dataset_version"),
            details=summary,
            started_at=started_at,
            finished_at=datetime.now(timezone.utc),
        )
        return summary
    except Exception as exc:
        store.record_pipeline_run(
            pipeline_name="daily",
            stage=stage,
            status="failed",
            records_processed=0,
            details={"error": str(exc)},
            started_at=started_at,
            finished_at=datetime.now(timezone.utc),
        )
        raise


def main() -> None:
    parser = argparse.ArgumentParser(description="Run FarmPrice daily pipeline")
    parser.add_argument(
        "--stage",
        default="all",
        choices=["all", "data", "clean", "features", "forecast", "intelligence"],
    )
    parser.add_argument(
        "--skip-ingest",
        action="store_true",
        help=(
            "Skip live network ingestion and run forecast/intelligence "
            "from local processed dataset"
        ),
    )
    args = parser.parse_args()
    res = run_daily(stage=args.stage, skip_ingest=args.skip_ingest)
    print("Daily pipeline finished:", res)


if __name__ == "__main__":
    main()
