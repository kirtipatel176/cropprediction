"""Monthly model training, walk-forward evaluation, promotion gate, and registry sync."""

from __future__ import annotations

import json
import os
import shutil
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pandas as pd

from farmprice.config import load_config
from farmprice.evaluate.experiments import run_experiments
from farmprice.serve.database import DatabaseStore


def evaluate_promotion_gate(
    candidate_summary: pd.DataFrame,
    baseline_report_path: Path,
    max_mae_regression_pct: float = 2.0,
) -> tuple[bool, dict[str, Any]]:
    """Compare candidate holdout MAE against previous production evaluation.

    Never automatically replace a better production model with a weaker one.
    """
    if candidate_summary.empty:
        return False, {"reason": "Candidate summary is empty"}

    best_cand = (
        candidate_summary.sort_values(["commodity", "horizon", "mae"])
        .groupby(["commodity", "horizon"], as_index=False)
        .first()
    )
    cand_mean_mae = float(best_cand["mae"].mean())

    if not baseline_report_path.exists():
        return True, {
            "reason": "No prior baseline report; promoting initial candidate",
            "candidate_mean_mae": round(cand_mean_mae, 3),
        }

    prev_df = pd.read_csv(baseline_report_path)
    if prev_df.empty or "mae" not in prev_df.columns:
        return True, {
            "reason": "Prior baseline report empty; promoting candidate",
            "candidate_mean_mae": round(cand_mean_mae, 3),
        }

    best_prev = (
        prev_df.sort_values(["commodity", "horizon", "mae"])
        .groupby(["commodity", "horizon"], as_index=False)
        .first()
    )
    prev_mean_mae = float(best_prev["mae"].mean())
    allowed_mae = prev_mean_mae * (1.0 + max_mae_regression_pct / 100.0)
    promoted = cand_mean_mae <= allowed_mae

    return promoted, {
        "promoted": promoted,
        "candidate_mean_mae": round(cand_mean_mae, 3),
        "previous_mean_mae": round(prev_mean_mae, 3),
        "max_allowed_mae": round(allowed_mae, 3),
        "reason": (
            "Candidate meets or improves production holdout MAE"
            if promoted
            else "Candidate rejected: worse holdout MAE than existing production models"
        ),
    }


def run_training(
    database_url: str | None = None,
    use_mlflow: bool = True,
) -> dict[str, Any]:
    """Run walk-forward training, promotion comparison, artifact registration, and DB logging."""
    cfg = load_config()
    paths = cfg["project"]["paths"]
    reports_dir = Path(paths.get("reports_dir", "data/reports"))
    models_dir = Path(paths.get("models_dir", "models"))
    staging_models_dir = models_dir.parent / f"{models_dir.name}_staging"
    staging_reports_dir = reports_dir / "_staging"

    started_at = datetime.now(timezone.utc)
    db_url = database_url or os.getenv("DATABASE_URL", "").strip() or "sqlite:///data/farmprice.db"
    store = DatabaseStore(db_url)

    try:
        res = run_experiments(
            master_path=f"{paths['processed_dir']}/master_dataset.parquet",
            reports_dir=staging_reports_dir,
            models_dir=staging_models_dir,
            horizons=list(cfg.get("horizons", [7, 14, 30])),
            use_mlflow=use_mlflow,
        )

        baseline_best = reports_dir / "best_model_per_crop_horizon.csv"
        promoted, gate_info = evaluate_promotion_gate(
            candidate_summary=res["crop_horizon_summary"],
            baseline_report_path=baseline_best,
        )

        if promoted:
            models_dir.mkdir(parents=True, exist_ok=True)
            for item in staging_models_dir.iterdir():
                dest = models_dir / item.name
                if item.is_dir():
                    if dest.exists():
                        shutil.rmtree(dest)
                    shutil.copytree(item, dest)
                else:
                    shutil.copy2(item, dest)

            reports_dir.mkdir(parents=True, exist_ok=True)
            for rep_file in staging_reports_dir.glob("*"):
                if rep_file.is_file():
                    shutil.copy2(rep_file, reports_dir / rep_file.name)

            reg_path = models_dir / "registry.json"
            if reg_path.exists():
                reg_payload = json.loads(reg_path.read_text(encoding="utf-8"))
                store.sync_model_registry(reg_payload)

        if staging_models_dir.exists():
            shutil.rmtree(staging_models_dir)
        if staging_reports_dir.exists():
            shutil.rmtree(staging_reports_dir)

        store.record_pipeline_run(
            pipeline_name="monthly_training",
            stage="train_and_promote",
            status="success" if promoted else "rejected_promotion",
            records_processed=int(res.get("holdout_rows", 0)),
            details=gate_info,
            started_at=started_at,
            finished_at=datetime.now(timezone.utc),
        )
        return {"promoted": promoted, "gate": gate_info}
    except Exception as exc:
        store.record_pipeline_run(
            pipeline_name="monthly_training",
            stage="train_and_promote",
            status="failed",
            records_processed=0,
            details={"error": str(exc)},
            started_at=started_at,
            finished_at=datetime.now(timezone.utc),
        )
        raise


if __name__ == "__main__":
    out = run_training()
    print("Monthly training finished:", out)
