"""ML model registry, cached forecasting, and inference service."""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any, Optional

import pandas as pd

from farmprice.clean.markets import (
    build_market_registry,
    normalize_commodity_name,
    normalize_market_name,
)
from farmprice.intelligence.risk_analysis import (
    RiskAnalysisResult,
    generate_risk_aware_forecast,
)


class MLModelService:
    """Manages pre-trained model artifacts, forecast caching, and model health."""

    def __init__(
        self,
        models_dir: Path | str,
        cfg: dict[str, Any],
        dataset_version: str = "unknown",
    ) -> None:
        self.models_dir = Path(models_dir)
        self.cfg = cfg
        self.dataset_version = dataset_version
        self.strict_pretrained = os.getenv("FARMPRICE_STRICT_PRETRAINED", "false").lower() in {
            "1",
            "true",
            "yes",
        }
        self._registry = self._load_registry()

    def _load_registry(self) -> dict[str, Any]:
        reg_path = self.models_dir / "registry.json"
        if not reg_path.exists():
            return {"entries": [], "data_version": "unavailable"}
        try:
            return json.loads(reg_path.read_text(encoding="utf-8"))
        except Exception:
            return {"entries": [], "data_version": "invalid"}

    def reload_registry(self) -> dict[str, Any]:
        self._registry = self._load_registry()
        return self._registry

    def resolve_market_id(self, market: str) -> str:
        registry = build_market_registry(self.cfg)
        m_cf = market.strip().casefold()
        norm_m = normalize_market_name(market).casefold()
        if not registry.empty:
            match = registry[
                (registry["market_id"].str.casefold() == m_cf)
                | (registry["market"].str.casefold() == norm_m)
            ]
            if not match.empty:
                return str(match.iloc[0]["market_id"])
        return market.strip().lower().replace(" ", "_")

    def _expected_model_version(self, crop: str, market_id: str, horizon_days: int) -> str:
        norm_crop = normalize_commodity_name(crop)
        data_ver = str(self._registry.get("data_version", "unknown"))
        for entry in self._registry.get("entries", []):
            if (
                str(entry.get("market_id", "")).casefold() == market_id.casefold()
                and str(entry.get("commodity", "")).casefold() == norm_crop.casefold()
                and int(entry.get("horizon", 0)) == int(horizon_days)
            ):
                return f"lgbm_h{horizon_days}_artifact_{data_ver}"
        return f"lgbm_h{horizon_days}_artifact"

    def get_forecast(
        self,
        master_df: pd.DataFrame,
        crop: str,
        market: str,
        horizon_days: int = 7,
        as_of_date: Optional[str] = None,
        store: Any = None,
        allow_cache: bool = True,
    ) -> Optional[tuple[RiskAnalysisResult], dict[str, Any]]:
        """Generate or retrieve a cached forecast and uncertainty interval."""
        norm_crop = normalize_commodity_name(crop)
        norm_market = normalize_market_name(market)
        market_id = self.resolve_market_id(market)

        # Check database forecast cache when store supports it
        if allow_cache and store is not None and hasattr(store, "get_cached_forecast"):
            sub_dates = master_df[
                (
                    master_df["commodity"].map(normalize_commodity_name).str.casefold()
                    == norm_crop.casefold()
                )
                & (
                    (
                        master_df.get(
                            "market_id", pd.Series("", index=master_df.index)
                        ).str.casefold()
                        == market_id.casefold()
                    )
                    | (
                        master_df["market"].map(normalize_market_name).str.casefold()
                        == norm_market.casefold()
                    )
                )
            ]["date"]
            if not sub_dates.empty:
                dt_series = pd.to_datetime(sub_dates, errors="coerce").dropna()
                if as_of_date:
                    dt_series = dt_series[dt_series <= pd.Timestamp(as_of_date)]
                if not dt_series.empty:
                    latest_dt_str = str(dt_series.max().date())
                    for candidate_ver in (
                        f"lgbm_h{horizon_days}_artifact",
                        self._expected_model_version(norm_crop, market_id, horizon_days),
                    ):
                        cached = store.get_cached_forecast(
                            crop=norm_crop,
                            market_id=market_id,
                            horizon_days=horizon_days,
                            data_date=latest_dt_str,
                            model_version=candidate_ver,
                        )
                        if cached is not None:
                            return RiskAnalysisResult(**cached), {
                                "cached": True,
                                "market_id": market_id,
                                "model_version": cached.get("model_version"),
                            }

        risk_res, ctx = generate_risk_aware_forecast(
            master_df=master_df,
            crop=norm_crop,
            market=norm_market,
            horizon_days=horizon_days,
            as_of_date=as_of_date,
            models_dir=self.models_dir,
            cfg=self.cfg,
            allow_dynamic_fit=not self.strict_pretrained,
        )
        if risk_res is not None and store is not None and hasattr(store, "save_forecast"):
            try:
                f_id = store.save_forecast(
                    risk_res.to_dict(),
                    market_id=market_id,
                    dataset_version=self.dataset_version,
                )
                ctx["forecast_id"] = f_id
            except Exception:
                pass
        return risk_res, ctx

    def get_model_health(self) -> dict[str, Any]:
        """Return model artifact availability, registry metadata, and readiness status."""
        entries = self._registry.get("entries", [])
        existing_artifacts = 0
        for e in entries:
            art = Path(str(e.get("artifact_path", "")))
            if art.exists():
                existing_artifacts += 1
            elif (self.models_dir / f"h{e.get('horizon')}" / art.name).exists():
                existing_artifacts += 1

        # Also count joblib files directly if registry is absent
        disk_artifacts = (
            len(list(self.models_dir.glob("h*/*.joblib"))) if self.models_dir.exists() else 0
        )
        total_available = max(existing_artifacts, disk_artifacts)
        status = (
            "ok"
            if total_available > 0
            else ("unavailable" if self.strict_pretrained else "degraded")
        )

        return {
            "status": status,
            "models_dir": str(self.models_dir),
            "registry_entries": len(entries),
            "artifacts_available": total_available,
            "data_version": self._registry.get("data_version", "unknown"),
            "validation_window": self._registry.get("validation_window"),
            "holdout_window": self._registry.get("holdout_window"),
            "strict_pretrained": self.strict_pretrained,
        }
