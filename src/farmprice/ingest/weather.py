"""Historical weather reanalysis ingestion and quality checks from Open-Meteo APIs.

Distinguishes:
- Historical weather reanalysis (`archive-api.open-meteo.com/v1/archive`)
- Archived historical forecast runs (`historical-forecast-api.open-meteo.com/v1/forecast`,
  `previous-runs-api.open-meteo.com/v1/forecast`)
- Operational weather forecasts (`api.open-meteo.com/v1/forecast`)
"""

from __future__ import annotations

import logging
import time
from datetime import date
from pathlib import Path
from typing import Any

import pandas as pd
import requests

logger = logging.getLogger(__name__)

ARCHIVE_URL = "https://archive-api.open-meteo.com/v1/archive"
HISTORICAL_FORECAST_URL = "https://historical-forecast-api.open-meteo.com/v1/forecast"
PREVIOUS_RUNS_URL = "https://previous-runs-api.open-meteo.com/v1/forecast"
FORECAST_URL = "https://api.open-meteo.com/v1/forecast"
ATTRIBUTION = "Weather data by Open-Meteo.com"
WEATHER_SOURCE_ID = "open_meteo_archive"
WEATHER_DATA_TYPE = "historical_reanalysis"


def fetch_weather(
    lat: float,
    lon: float,
    start: str | date,
    end: str | date,
    timezone: str = "Asia/Kolkata",
    retries: int = 3,
    backoff_seconds: float = 1.0,
) -> pd.DataFrame:
    """Fetch daily historical weather reanalysis (rain, temp) from Open-Meteo Archive API."""
    params = {
        "latitude": lat,
        "longitude": lon,
        "start_date": str(start),
        "end_date": str(end),
        "daily": "precipitation_sum,temperature_2m_max,temperature_2m_min,temperature_2m_mean",
        "timezone": timezone,
    }

    last_exc: Exception | None = None
    for attempt in range(max(1, retries)):
        try:
            logger.info(
                "Fetching Open-Meteo archive lat=%.4f lon=%.4f start=%s end=%s (attempt %d/%d)",
                lat,
                lon,
                start,
                end,
                attempt + 1,
                retries,
            )
            resp = requests.get(ARCHIVE_URL, params=params, timeout=60)
            resp.raise_for_status()
            payload = resp.json()
            df = pd.DataFrame(payload.get("daily", {}))
            if df.empty:
                return pd.DataFrame(
                    columns=["date", "rain_mm", "tmax", "tmin", "tmean"]
                )
            return df.rename(
                columns={
                    "time": "date",
                    "precipitation_sum": "rain_mm",
                    "temperature_2m_max": "tmax",
                    "temperature_2m_min": "tmin",
                    "temperature_2m_mean": "tmean",
                }
            )
        except requests.RequestException as exc:
            last_exc = exc
            logger.warning("Open-Meteo request failed (attempt %d): %s", attempt + 1, exc)
            if attempt < retries - 1:
                time.sleep(backoff_seconds * (2**attempt))

    raise RuntimeError(f"Failed to fetch weather after {retries} attempts") from last_exc


def clean_weather(
    df: pd.DataFrame,
    market_id: str,
    market: str = "",
    weather_type: str = "observed",
) -> pd.DataFrame:
    """Normalize weather dates, numeric fields, and deduplicate by (date, market_id)."""
    cols = [
        "date",
        "market_id",
        "market",
        "rain_mm",
        "temperature_max",
        "temperature_min",
        "temperature_mean",
        "weather_type",
        "weather_source",
    ]
    if df.empty:
        return pd.DataFrame(columns=cols)

    out = df.copy()
    out = out.rename(
        columns={
            "tmax": "temperature_max",
            "tmin": "temperature_min",
            "tmean": "temperature_mean",
        }
    )
    out["date"] = pd.to_datetime(out["date"], errors="coerce").dt.normalize()
    out = out.dropna(subset=["date"])

    for col in ("rain_mm", "temperature_max", "temperature_min", "temperature_mean"):
        if col not in out.columns:
            out[col] = pd.Series(pd.NA, index=out.index, dtype="Float64")
        else:
            out[col] = pd.to_numeric(out[col], errors="coerce")

    if out["temperature_mean"].isna().all() and not out.empty:
        out["temperature_mean"] = (out["temperature_max"] + out["temperature_min"]) / 2.0

    out["market_id"] = market_id
    out["market"] = market
    out["weather_type"] = weather_type
    out["weather_source"] = f"{WEATHER_SOURCE_ID} ({ATTRIBUTION})"

    out = out.sort_values("date").drop_duplicates(subset=["date", "market_id"], keep="last")
    return out[cols].reset_index(drop=True)


def fetch_weather_for_markets(
    market_registry: pd.DataFrame,
    start: str | date,
    end: str | date,
    raw_dir: Path | str = Path("data/raw"),
    interim_dir: Path | str = Path("data/interim"),
    timezone: str = "Asia/Kolkata",
    retries: int = 3,
    backoff_seconds: float = 1.0,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Ingest and validate observed historical weather for all verified markets."""
    raw_weather_dir = Path(raw_dir) / "weather"
    raw_weather_dir.mkdir(parents=True, exist_ok=True)
    interim_weather_dir = Path(interim_dir) / "weather_clean"
    interim_weather_dir.mkdir(parents=True, exist_ok=True)

    expected_days = len(pd.date_range(pd.Timestamp(start), pd.Timestamp(end), freq="D"))
    cleaned_frames: list[pd.DataFrame] = []
    quality_rows: list[dict[str, Any]] = []

    for _, mkt in market_registry.iterrows():
        market_id = str(mkt["market_id"])
        market_name = str(mkt["market"])
        status_ver = str(mkt.get("verification_status", "unresolved"))

        missing_coords = pd.isna(mkt.get("latitude")) or pd.isna(mkt.get("longitude"))
        if status_ver != "verified" or missing_coords:
            logger.warning("Skipping weather fetch for unresolved market: %s", market_name)
            quality_rows.append(
                {
                    "market_id": market_id,
                    "market": market_name,
                    "status": "unresolved_coordinates",
                    "expected_days": expected_days,
                    "observed_days": 0,
                    "missing_rain_days": expected_days,
                    "missing_tmax_days": expected_days,
                    "missing_tmin_days": expected_days,
                    "coverage_pct": 0.0,
                    "weather_source": WEATHER_SOURCE_ID,
                }
            )
            continue

        try:
            raw_df = fetch_weather(
                lat=float(mkt["latitude"]),
                lon=float(mkt["longitude"]),
                start=start,
                end=end,
                timezone=timezone,
                retries=retries,
                backoff_seconds=backoff_seconds,
            )
            raw_path = raw_weather_dir / f"weather_{market_id}_{start}_{end}.parquet"
            raw_df.to_parquet(raw_path, index=False)

            clean_df = clean_weather(
                raw_df,
                market_id=market_id,
                market=market_name,
                weather_type="observed",
            )
            cleaned_frames.append(clean_df)

            obs_days = int(clean_df["date"].nunique()) if not clean_df.empty else 0
            cov_pct = round(obs_days / expected_days * 100.0, 2) if expected_days else 0.0
            quality_rows.append(
                {
                    "market_id": market_id,
                    "market": market_name,
                    "status": "ok" if obs_days > 0 else "empty_response",
                    "expected_days": expected_days,
                    "observed_days": obs_days,
                    "missing_rain_days": int(clean_df["rain_mm"].isna().sum())
                    if not clean_df.empty
                    else expected_days,
                    "missing_tmax_days": int(clean_df["temperature_max"].isna().sum())
                    if not clean_df.empty
                    else expected_days,
                    "missing_tmin_days": int(clean_df["temperature_min"].isna().sum())
                    if not clean_df.empty
                    else expected_days,
                    "coverage_pct": cov_pct,
                    "weather_source": WEATHER_SOURCE_ID,
                }
            )
        except Exception as exc:
            logger.error("Weather fetch failed for %s: %s", market_name, exc)
            quality_rows.append(
                {
                    "market_id": market_id,
                    "market": market_name,
                    "status": "api_failure",
                    "expected_days": expected_days,
                    "observed_days": 0,
                    "missing_rain_days": expected_days,
                    "missing_tmax_days": expected_days,
                    "missing_tmin_days": expected_days,
                    "coverage_pct": 0.0,
                    "weather_source": WEATHER_SOURCE_ID,
                }
            )

    weather_clean = (
        pd.concat(cleaned_frames, ignore_index=True)
        if cleaned_frames
        else clean_weather(pd.DataFrame(), market_id="")
    )
    weather_clean.to_parquet(interim_weather_dir / "weather_clean.parquet", index=False)
    quality_df = pd.DataFrame(quality_rows)
    return weather_clean, quality_df
