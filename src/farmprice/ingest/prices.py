"""Price ingestion from Agmarknet, data.gov.in OGD API, and local raw archives."""

from __future__ import annotations

import logging
import os
import re
import time
from collections.abc import Sequence
from datetime import date, timedelta
from pathlib import Path
from typing import Any

import pandas as pd
import requests

logger = logging.getLogger(__name__)

DATA_GOV_BASE_URL = "https://api.data.gov.in/resource"
DEFAULT_DATA_GOV_RESOURCE = "35985678-0d79-46b4-9ed6-6f13308a1d24"


def _slugify(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", value.strip().lower()).strip("_") or "unknown"


def _find_date_column(df: pd.DataFrame) -> str | None:
    return next((c for c in ("Arrival_Date", "arrival_date", "date") if c in df.columns), None)


class DataGovInClient:
    """Paginated client for data.gov.in OGD agricultural mandi price resources."""

    def __init__(
        self,
        api_key: str | None = None,
        resource_id: str = DEFAULT_DATA_GOV_RESOURCE,
        page_size: int = 1000,
        timeout: int = 30,
        retries: int = 3,
        backoff_seconds: float = 1.0,
    ) -> None:
        self.api_key = api_key or os.getenv("DATA_GOV_API_KEY", "")
        if not self.api_key:
            raise ValueError(
                "DATA_GOV_API_KEY environment variable is required for DataGovInClient"
            )
        self.resource_id = resource_id
        self.page_size = page_size
        self.timeout = timeout
        self.retries = max(1, retries)
        self.backoff_seconds = backoff_seconds

    def _get_page(self, params: dict[str, Any]) -> dict[str, Any]:
        url = f"{DATA_GOV_BASE_URL}/{self.resource_id}"
        last_exc: Exception | None = None
        for attempt in range(self.retries):
            try:
                logger.info(
                    "Requesting data.gov.in resource=%s offset=%s attempt=%d/%d",
                    self.resource_id,
                    params.get("offset", 0),
                    attempt + 1,
                    self.retries,
                )
                resp = requests.get(url, params=params, timeout=self.timeout)
                resp.raise_for_status()
                return dict(resp.json())
            except requests.RequestException as exc:
                last_exc = exc
                logger.warning("data.gov.in request failed (attempt %d): %s", attempt + 1, exc)
                if attempt < self.retries - 1:
                    time.sleep(self.backoff_seconds * (2**attempt))
        raise RuntimeError(
            f"data.gov.in request failed after {self.retries} attempts"
        ) from last_exc

    def report(
        self,
        start: str | date,
        end: str | date,
        commodity: str,
        state: str,
        district: str | None = None,
        market: str | None = None,
        progress: bool = False,
    ) -> pd.DataFrame:
        """Fetch records filtered by state/commodity/district/market and date window."""
        del progress  # unused; kept for interface parity with Agmarknet client
        records: list[dict[str, Any]] = []
        offset = 0

        while True:
            params: dict[str, Any] = {
                "api-key": self.api_key,
                "format": "json",
                "limit": self.page_size,
                "offset": offset,
                "filters[State]": state,
                "filters[Commodity]": commodity,
            }
            if district:
                params["filters[District]"] = district
            if market:
                params["filters[Market]"] = market

            payload = self._get_page(params)
            batch = payload.get("records", [])
            if not batch:
                break
            records.extend(batch)
            total = int(payload.get("total", len(records)))
            offset += len(batch)
            if offset >= total or len(batch) < self.page_size:
                break

        if not records:
            return pd.DataFrame()

        df = pd.DataFrame(records)
        # Filter by [start, end] locally without mutating source column values
        date_col = _find_date_column(df)
        if date_col is not None:
            parsed = pd.to_datetime(df[date_col], dayfirst=True, format="mixed", errors="coerce")
            start_ts = pd.Timestamp(start)
            end_ts = pd.Timestamp(end)
            mask = (parsed >= start_ts) & (parsed <= end_ts)
            df = df.loc[mask].reset_index(drop=True)
        return df


def fetch_prices(
    commodity: str,
    state: str,
    start: str | date,
    end: str | date,
    district: str | None = None,
    market: str | None = None,
    client: Any | None = None,
    retries: int = 3,
    backoff_seconds: float = 1.0,
) -> pd.DataFrame:
    """Fetch raw mandi price reports with retries while keeping source columns unchanged."""
    if client is None:
        from agmarknet import Agmarknet  # type: ignore[import-untyped]

        client = Agmarknet()

    last_exc: Exception | None = None
    for attempt in range(max(1, retries)):
        try:
            logger.info(
                "Fetching prices commodity=%s state=%s district=%s market=%s start=%s end=%s",
                commodity,
                state,
                district,
                market,
                start,
                end,
            )
            result = client.report(
                start=start,
                end=end,
                commodity=commodity,
                state=state,
                district=district,
                market=market,
                progress=True,
            )
            return result if isinstance(result, pd.DataFrame) else pd.DataFrame(result)
        except Exception as exc:
            last_exc = exc
            logger.warning("Price fetch attempt %d/%d failed: %s", attempt + 1, retries, exc)
            if attempt < retries - 1:
                time.sleep(backoff_seconds * (2**attempt))

    raise RuntimeError(f"Failed to fetch prices after {retries} attempts") from last_exc


def save_raw(df: pd.DataFrame, name: str, raw_dir: Path | str = Path("data/raw")) -> Path:
    """Persist raw price DataFrame unchanged as a date-stamped parquet file."""
    out_dir = Path(raw_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / f"{name}_{date.today():%Y%m%d}.parquet"
    df.to_parquet(path, index=False)
    return path


def save_raw_partitioned(
    df: pd.DataFrame,
    commodity: str,
    raw_dir: Path | str = Path("data/raw"),
    tag: str | None = None,
) -> Path:
    """Persist raw price data unchanged under data/raw/prices/<commodity>/."""
    crop_dir = Path(raw_dir) / "prices" / _slugify(commodity)
    crop_dir.mkdir(parents=True, exist_ok=True)
    suffix = tag or f"{date.today():%Y%m%d}"
    path = crop_dir / f"prices_{_slugify(commodity)}_{suffix}.parquet"
    df.to_parquet(path, index=False)
    return path


def load_raw_prices(path: Path | str) -> pd.DataFrame:
    """Load raw price files from a single file or directory (.parquet, .csv, .csv.gz)."""
    target = Path(path)
    if not target.exists():
        raise FileNotFoundError(f"Raw price path not found: {target}")

    files = (
        [target]
        if target.is_file()
        else sorted(
            p
            for p in target.rglob("*")
            if p.is_file()
            and "weather" not in p.relative_to(target).parts
            and "kaggle_mandi" not in p.relative_to(target).parts
            and (p.suffix == ".parquet" or p.name.endswith(".csv") or p.name.endswith(".csv.gz"))
        )
    )
    if not files:
        return pd.DataFrame()

    frames: list[pd.DataFrame] = []
    for file_path in files:
        if file_path.suffix == ".parquet":
            frames.append(pd.read_parquet(file_path))
        elif file_path.name.endswith(".csv.gz"):
            frames.append(pd.read_csv(file_path, compression="gzip", low_memory=False))
        else:
            frames.append(pd.read_csv(file_path, low_memory=False))

    return pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()


def _extract_existing_dates(crop_dir: Path) -> pd.Series:
    if not crop_dir.exists():
        return pd.Series(dtype="datetime64[ns]")
    existing = load_raw_prices(crop_dir)
    if existing.empty:
        return pd.Series(dtype="datetime64[ns]")
    date_col = _find_date_column(existing)
    if date_col is None:
        return pd.Series(dtype="datetime64[ns]")
    return pd.to_datetime(
        existing[date_col], dayfirst=True, format="mixed", errors="coerce"
    ).dropna()


def _dedup_raw_preserve_order(df: pd.DataFrame) -> pd.DataFrame:
    if df.empty:
        return df
    return df.drop_duplicates().reset_index(drop=True)


def ingest_historical(
    cfg: dict[str, Any],
    client: Any | None = None,
    incremental: bool = True,
) -> dict[str, Any]:
    """Ingest historical or incremental mandi prices across configured crops and markets.

    Never mutates raw source values. Stores partitioned Parquet files under
    `<raw_dir>/prices/<crop>/` and prevents exact duplicate persistence.
    """
    ing_cfg = cfg.get("ingestion", {})
    raw_dir = Path(cfg["project"]["paths"]["raw_dir"])
    state = cfg["region"]["state"]
    markets: Sequence[dict[str, Any]] = cfg["region"].get("markets", [])
    crops: Sequence[dict[str, Any]] = cfg.get("crops", [])

    start_date = pd.Timestamp(ing_cfg.get("historical_start_date", "2023-12-01")).date()
    end_date = pd.Timestamp(ing_cfg.get("historical_end_date", date.today().isoformat())).date()
    retries = int(ing_cfg.get("retries", 3))
    backoff = float(ing_cfg.get("backoff_seconds", 1.0))

    if client is None and ing_cfg.get("source") == "data_gov_in":
        client = DataGovInClient(
            resource_id=str(ing_cfg.get("data_gov_resource_id", DEFAULT_DATA_GOV_RESOURCE)),
            page_size=int(ing_cfg.get("page_size", 1000)),
            retries=retries,
            backoff_seconds=backoff,
        )

    summary: dict[str, Any] = {"crops": {}, "saved_files": [], "total_rows": 0}

    for crop in crops:
        commodity = str(crop["name"])
        crop_dir = raw_dir / "prices" / _slugify(commodity)
        effective_start = start_date

        existing_df = (
            load_raw_prices(crop_dir) if (incremental and crop_dir.exists()) else pd.DataFrame()
        )
        if incremental and not existing_df.empty:
            existing_dates = _extract_existing_dates(crop_dir)
            if not existing_dates.empty:
                effective_start = max(start_date, existing_dates.max().date() + timedelta(days=1))

        if effective_start > end_date:
            logger.info("Commodity %s already up to date through %s", commodity, end_date)
            summary["crops"][commodity] = {"rows_fetched": 0, "skipped_up_to_date": True}
            continue

        market_frames: list[pd.DataFrame] = []
        target_markets = markets or [{"name": None, "district": None}]
        for mkt in target_markets:
            df_mkt = fetch_prices(
                commodity=commodity,
                state=state,
                start=effective_start,
                end=end_date,
                district=mkt.get("district"),
                market=mkt.get("name"),
                client=client,
                retries=retries,
                backoff_seconds=backoff,
            )
            if not df_mkt.empty:
                market_frames.append(df_mkt)

        new_df = pd.concat(market_frames, ignore_index=True) if market_frames else pd.DataFrame()
        new_deduped = _dedup_raw_preserve_order(new_df)
        if not existing_df.empty and not new_deduped.empty:
            # Keep only rows not already stored verbatim in earlier partitions
            existing_set = set(existing_df.itertuples(index=False, name=None))
            if list(new_deduped.columns) == list(existing_df.columns):
                mask = [
                    row not in existing_set
                    for row in new_deduped[existing_df.columns].itertuples(index=False, name=None)
                ]
            else:
                mask = [True] * len(new_deduped)
            to_save = new_deduped.loc[mask].reset_index(drop=True)
        else:
            to_save = new_deduped

        if not to_save.empty:
            tag = f"{effective_start:%Y%m%d}_{end_date:%Y%m%d}"
            out_path = save_raw_partitioned(to_save, commodity=commodity, raw_dir=raw_dir, tag=tag)
            summary["saved_files"].append(str(out_path))
        else:
            logger.info(
                "No new unique price rows to persist for commodity=%s state=%s (%s to %s)",
                commodity,
                state,
                effective_start,
                end_date,
            )

        summary["crops"][commodity] = {
            "rows_fetched": len(new_df),
            "new_unique_rows": len(to_save),
            "start": str(effective_start),
            "end": str(end_date),
        }
        summary["total_rows"] += len(new_df)

    return summary
