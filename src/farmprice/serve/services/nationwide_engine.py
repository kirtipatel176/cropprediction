"""DuckDB-backed nationwide historical price query, coverage, and analytics engine.

Queries the Hive-partitioned Parquet archive (data/processed/nationwide_mandi)
with partition pruning and parameterized SQL so all 75.98M+ records across
2001-2026 are searchable, filterable, and analyzable without loading into Pandas.
"""

from __future__ import annotations

import csv
import io
import json
import re
from pathlib import Path
from typing import Any, Optional

import duckdb
import pandas as pd

from farmprice.clean.geography import KAGGLE_STATE_TO_LGD, resolve_lgd_state
from farmprice.serve.units import convert_price_record, normalize_display_unit

_NATIONWIDE_GLOB = "data/processed/nationwide_mandi/**/*.parquet"


def _state_slug_variants(state: str) -> list[str]:
    """Return all raw state_slug partitions corresponding to an LGD or raw state name."""
    lgd = resolve_lgd_state(state)
    target = lgd["name"].casefold()
    variants: set[str] = set()
    for raw_k, canonical in KAGGLE_STATE_TO_LGD.items():
        if canonical.casefold() == target:
            slug = re.sub(r"[^a-z0-9]+", "_", raw_k.strip().lower()).strip("_")
            if slug:
                variants.add(slug)
    slug_main = re.sub(r"[^a-z0-9]+", "_", state.strip().lower()).strip("_")
    if slug_main:
        variants.add(slug_main)
    return sorted(variants)


def _year_range(start_date: Optional[str], end_date: Optional[str]) -> tuple[Optional[int], Optional[int]]:
    y_min = int(start_date[:4]) if start_date and len(start_date) >= 4 and start_date[:4].isdigit() else None
    y_max = int(end_date[:4]) if end_date and len(end_date) >= 4 and end_date[:4].isdigit() else None
    return y_min, y_max


class NationwidePriceEngine:
    """High-speed analytical and paginated query engine over the complete Kaggle archive."""

    def __init__(
        self,
        archive_dir: str | Path = "data/processed/nationwide_mandi",
        reports_dir: str | Path = "data/reports",
        manifest_path: str | Path = "data/raw/kaggle_mandi/download_manifest.json",
    ) -> None:
        self.archive_dir = Path(archive_dir)
        self.reports_dir = Path(reports_dir)
        self.manifest_path = Path(manifest_path)

    def _glob(self) -> str:
        return str(self.archive_dir / "**" / "*.parquet")

    def _has_archive(self) -> bool:
        return self.archive_dir.exists() and any(self.archive_dir.rglob("*.parquet"))

    def _connect(self) -> duckdb.DuckDBPyConnection:
        con = duckdb.connect()
        con.execute("SET memory_limit='2GB'")
        return con

    def _build_where(
        self,
        state: Optional[str] = None,
        district: Optional[str] = None,
        market: Optional[str] = None,
        commodity: Optional[str] = None,
        variety: Optional[str] = None,
        grade: Optional[str] = None,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
        valid_only: bool = False,
    ) -> tuple[str, list[Any]]:
        clauses: list[str] = []
        params: list[Any] = []

        if state:
            slugs = _state_slug_variants(state)
            if slugs:
                placeholders = ", ".join(["?"] * len(slugs))
                clauses.append(f"state_slug IN ({placeholders})")
                params.extend(slugs)
        if district:
            clauses.append("LOWER(district_name) LIKE ?")
            params.append(f"%{district.strip().lower()}%")
        if market:
            clauses.append("LOWER(market_name) LIKE ?")
            params.append(f"%{market.strip().lower()}%")
        if commodity:
            clauses.append("LOWER(commodity_name) = ?")
            params.append(commodity.strip().lower())
        if variety:
            clauses.append("LOWER(variety_name) LIKE ?")
            params.append(f"%{variety.strip().lower()}%")
        if grade:
            clauses.append("LOWER(grade_name) = ?")
            params.append(grade.strip().lower())

        y_min, y_max = _year_range(start_date, end_date)
        if y_min is not None:
            clauses.append("year >= ?")
            params.append(y_min)
        if y_max is not None:
            clauses.append("year <= ?")
            params.append(y_max)
        if start_date:
            clauses.append("arrival_date >= CAST(? AS DATE)")
            params.append(start_date)
        if end_date:
            clauses.append("arrival_date <= CAST(? AS DATE)")
            params.append(end_date)
        if valid_only:
            clauses.append("validation_status IN ('valid', 'suspicious_bounds')")

        where_sql = ("WHERE " + " AND ".join(clauses)) if clauses else ""
        return where_sql, params

    def get_price_history(
        self,
        state: Optional[str] = None,
        district: Optional[str] = None,
        market: Optional[str] = None,
        commodity: Optional[str] = None,
        variety: Optional[str] = None,
        grade: Optional[str] = None,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
        recent_days: Optional[int] = None,
        unit: str = "quintal",
        sort_by: str = "arrival_date",
        sort_dir: str = "desc",
        page: int = 1,
        page_size: int = 100,
    ) -> dict[str, Any]:
        norm_unit = normalize_display_unit(unit)
        if not self._has_archive():
            return {
                "total": 0,
                "page": page,
                "page_size": page_size,
                "unit": norm_unit,
                "items": [],
                "summary": {},
            }

        glob = self._glob()
        con = self._connect()
        try:
            eff_start = start_date
            eff_end = end_date
            if recent_days is not None and recent_days > 0 and not eff_start and not eff_end:
                base_where, base_params = self._build_where(
                    state=state,
                    district=district,
                    market=market,
                    commodity=commodity,
                    variety=variety,
                    grade=grade,
                )
                max_row = con.execute(
                    f"SELECT MAX(arrival_date) FROM read_parquet('{glob}', hive_partitioning=true) {base_where}",
                    base_params,
                ).fetchone()
                if not max_row or max_row[0] is None:
                    return {
                        "total": 0,
                        "page": page,
                        "page_size": page_size,
                        "unit": norm_unit,
                        "items": [],
                        "summary": {},
                    }
                latest_dt = pd.Timestamp(max_row[0])
                eff_end = latest_dt.strftime("%Y-%m-%d")
                eff_start = (latest_dt - pd.Timedelta(days=recent_days)).strftime("%Y-%m-%d")

            where_sql, params = self._build_where(
                state=state,
                district=district,
                market=market,
                commodity=commodity,
                variety=variety,
                grade=grade,
                start_date=eff_start,
                end_date=eff_end,
            )
            sort_map = {
                "arrival_date": "arrival_date",
                "date": "arrival_date",
                "modal_price": "modal_price",
                "min_price": "min_price",
                "max_price": "max_price",
                "market": "market_name",
                "commodity": "commodity_name",
                "state": "state_name",
            }
            order_col = sort_map.get(sort_by, "arrival_date")
            order_dir = "ASC" if sort_dir.lower() == "asc" else "DESC"
            offset = (max(page, 1) - 1) * page_size

            agg_sql = f"""
                SELECT
                    COUNT(*) AS total,
                    MIN(modal_price) AS min_modal,
                    MAX(modal_price) AS max_modal,
                    AVG(modal_price) AS avg_modal,
                    MIN(arrival_date) AS first_date,
                    MAX(arrival_date) AS last_date,
                    ARG_MAX(modal_price, arrival_date) AS latest_modal
                FROM read_parquet('{glob}', hive_partitioning=true)
                {where_sql}
            """
            agg = con.execute(agg_sql, params).fetchone()
            total = int(agg[0]) if agg else 0

            data_sql = f"""
                SELECT
                    CAST(arrival_date AS VARCHAR) AS date,
                    state_name AS state,
                    district_name AS district,
                    market_name AS market,
                    commodity_name AS commodity,
                    variety_name AS variety,
                    grade_name AS grade,
                    min_price,
                    max_price,
                    modal_price,
                    commodity_code,
                    price_unit,
                    source_name,
                    validation_status
                FROM read_parquet('{glob}', hive_partitioning=true)
                {where_sql}
                ORDER BY {order_col} {order_dir}, market_name ASC
                LIMIT ? OFFSET ?
            """
            rows = con.execute(data_sql, [*params, page_size, offset]).df()
            raw_items = rows.where(pd.notna(rows), None).to_dict(orient="records")
            items = [convert_price_record(item, target_unit=norm_unit) for item in raw_items]
            first_unit = raw_items[0].get("price_unit") if raw_items else "Rs./Quintal"
            summary = convert_price_record(
                {
                    "min_modal_price": round(float(agg[1]), 2) if agg and agg[1] is not None else None,
                    "max_modal_price": round(float(agg[2]), 2) if agg and agg[2] is not None else None,
                    "avg_modal_price": round(float(agg[3]), 2) if agg and agg[3] is not None else None,
                    "latest_modal_price": round(float(agg[6]), 2) if agg and agg[6] is not None else None,
                    "first_date": str(agg[4])[:10] if agg and agg[4] is not None else None,
                    "last_date": str(agg[5])[:10] if agg and agg[5] is not None else None,
                    "price_unit": first_unit or "Rs./Quintal",
                },
                target_unit=norm_unit,
                price_fields=(
                    "min_modal_price",
                    "max_modal_price",
                    "avg_modal_price",
                    "latest_modal_price",
                ),
            )
            return {
                "total": total,
                "page": page,
                "page_size": page_size,
                "unit": norm_unit,
                "items": items,
                "summary": summary,
            }
        finally:
            con.close()

    def get_latest_prices(
        self,
        state: Optional[str] = None,
        district: Optional[str] = None,
        market: Optional[str] = None,
        commodity: Optional[str] = None,
        variety: Optional[str] = None,
        unit: str = "quintal",
        page: int = 1,
        page_size: int = 50,
    ) -> dict[str, Any]:
        norm_unit = normalize_display_unit(unit)
        if not self._has_archive():
            return {"total": 0, "page": page, "page_size": page_size, "unit": norm_unit, "items": []}

        # Keep recent window when completely unfiltered for fast national updates
        eff_start = "2026-01-01" if not (state or district or market or commodity) else None
        where_sql, params = self._build_where(
            state=state,
            district=district,
            market=market,
            commodity=commodity,
            variety=variety,
            start_date=eff_start,
        )
        offset = (max(page, 1) - 1) * page_size
        glob = self._glob()

        con = self._connect()
        try:
            count_sql = f"""
                SELECT COUNT(*) FROM (
                    SELECT 1
                    FROM read_parquet('{glob}', hive_partitioning=true)
                    {where_sql}
                    GROUP BY state_name, district_name, market_name, commodity_name, variety_name, grade_name
                ) t
            """
            total_row = con.execute(count_sql, params).fetchone()
            total = int(total_row[0]) if total_row else 0

            data_sql = f"""
                WITH ranked AS (
                    SELECT
                        arrival_date,
                        state_name AS state,
                        district_name AS district,
                        market_name AS market,
                        commodity_name AS commodity,
                        variety_name AS variety,
                        grade_name AS grade,
                        min_price,
                        max_price,
                        modal_price,
                        LAG(modal_price) OVER (
                            PARTITION BY state_name, district_name, market_name, commodity_name, variety_name, grade_name
                            ORDER BY arrival_date ASC
                        ) AS previous_modal_price,
                        commodity_code,
                        price_unit,
                        source_name,
                        validation_status,
                        ROW_NUMBER() OVER (
                            PARTITION BY state_name, district_name, market_name, commodity_name, variety_name, grade_name
                            ORDER BY arrival_date DESC
                        ) AS rn
                    FROM read_parquet('{glob}', hive_partitioning=true)
                    {where_sql}
                )
                SELECT
                    CAST(arrival_date AS VARCHAR) AS date,
                    state,
                    district,
                    market,
                    commodity,
                    variety,
                    grade,
                    min_price,
                    max_price,
                    modal_price,
                    previous_modal_price,
                    commodity_code,
                    price_unit,
                    source_name,
                    validation_status
                FROM ranked
                WHERE rn = 1
                ORDER BY arrival_date DESC, market ASC, commodity ASC
                LIMIT ? OFFSET ?
            """
            rows = con.execute(data_sql, [*params, page_size, offset]).df()
            raw_items = rows.where(pd.notna(rows), None).to_dict(orient="records")
            today_ts = pd.Timestamp.today().normalize()
            items = []
            for item in raw_items:
                obs_ts = pd.to_datetime(item.get("date"), errors="coerce")
                days_old = (
                    max(0, int((today_ts - obs_ts.normalize()).days)) if pd.notna(obs_ts) else 999
                )
                item["days_since_update"] = days_old
                item["freshness_status"] = (
                    "fresh" if days_old <= 3 else ("aging" if days_old <= 14 else "stale")
                )
                curr_p = item.get("modal_price")
                prev_p = item.get("previous_modal_price")
                item["price_change_pct"] = (
                    round(((float(curr_p) - float(prev_p)) / float(prev_p)) * 100.0, 2)
                    if curr_p is not None and prev_p is not None and float(prev_p) > 0
                    else None
                )
                items.append(
                    convert_price_record(
                        item,
                        target_unit=norm_unit,
                        price_fields=("min_price", "max_price", "modal_price", "previous_modal_price"),
                    )
                )
            return {
                "total": total,
                "page": page,
                "page_size": page_size,
                "unit": norm_unit,
                "items": items,
            }
        finally:
            con.close()

    def search_prices(
        self,
        q: str,
        state: Optional[str] = None,
        page: int = 1,
        page_size: int = 50,
    ) -> dict[str, Any]:
        if not self._has_archive():
            return {"total": 0, "page": page, "page_size": page_size, "items": []}

        like = f"%{q.strip().lower()}%"
        clauses = [
            "(LOWER(commodity_name) LIKE ? OR LOWER(market_name) LIKE ? OR LOWER(district_name) LIKE ?)"
        ]
        params: list[Any] = [like, like, like]
        if state:
            slugs = _state_slug_variants(state)
            if slugs:
                placeholders = ", ".join(["?"] * len(slugs))
                clauses.append(f"state_slug IN ({placeholders})")
                params.extend(slugs)
        where_sql = "WHERE " + " AND ".join(clauses)
        offset = (max(page, 1) - 1) * page_size
        glob = self._glob()

        con = self._connect()
        try:
            total = int(
                con.execute(
                    f"SELECT COUNT(*) FROM read_parquet('{glob}', hive_partitioning=true) {where_sql}",
                    params,
                ).fetchone()[0]
            )
            rows = con.execute(
                f"""
                SELECT
                    CAST(arrival_date AS VARCHAR) AS date,
                    state_name AS state,
                    district_name AS district,
                    market_name AS market,
                    commodity_name AS commodity,
                    variety_name AS variety,
                    grade_name AS grade,
                    min_price, max_price, modal_price, source_name, validation_status
                FROM read_parquet('{glob}', hive_partitioning=true)
                {where_sql}
                ORDER BY arrival_date DESC
                LIMIT ? OFFSET ?
                """,
                [*params, page_size, offset],
            ).df()
            return {
                "total": total,
                "page": page,
                "page_size": page_size,
                "items": rows.where(pd.notna(rows), None).to_dict(orient="records"),
            }
        finally:
            con.close()

    def export_prices_csv(
        self,
        state: Optional[str] = None,
        district: Optional[str] = None,
        market: Optional[str] = None,
        commodity: Optional[str] = None,
        variety: Optional[str] = None,
        grade: Optional[str] = None,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
        max_rows: int = 50000,
    ) -> str:
        res = self.get_price_history(
            state=state,
            district=district,
            market=market,
            commodity=commodity,
            variety=variety,
            grade=grade,
            start_date=start_date,
            end_date=end_date,
            page=1,
            page_size=min(max_rows, 50000),
        )
        buf = io.StringIO()
        items = res["items"]
        if not items:
            return "date,state,district,market,commodity,variety,grade,min_price,max_price,modal_price,source_name,validation_status\n"
        writer = csv.DictWriter(buf, fieldnames=list(items[0].keys()))
        writer.writeheader()
        writer.writerows(items)
        return buf.getvalue()

    def get_coverage_india(self, store: Any) -> dict[str, Any]:
        """Return complete dataset inventory, quality counts, and source provenance."""
        states = store.list_geo_states() if hasattr(store, "list_geo_states") else []
        commodities = (
            store.query_commodities(page=1, page_size=1)
            if hasattr(store, "query_commodities")
            else {"total": 0}
        )
        markets = (
            store.query_markets(page=1, page_size=1)
            if hasattr(store, "query_markets")
            else {"total": 0}
        )
        districts = (
            store.query_geo_districts(page=1, page_size=1)
            if hasattr(store, "query_geo_districts")
            else {"total": 0}
        )
        source_files = store.list_source_files() if hasattr(store, "list_source_files") else []

        manifest_info: dict[str, Any] = {}
        if self.manifest_path.exists():
            m = json.loads(self.manifest_path.read_text(encoding="utf-8"))
            manifest_info = {
                "dataset_id": m.get("dataset_id"),
                "dataset_version": m.get("dataset_version"),
                "downloaded_at_utc": m.get("downloaded_at_utc"),
                "total_files": m.get("total_files"),
                "parquet_files": m.get("parquet_files"),
                "total_size_bytes": m.get("total_size_bytes"),
                "total_rows": m.get("total_rows"),
                "license_note": "Kaggle Agmarknet daily commodity prices compilation; verify reuse terms before commercial redistribution.",
            }

        # Read phase8 reconciliation counts if present
        dup_count = 0
        conflict_count = 0
        p8_dir = self.reports_dir / "phase8"
        if (p8_dir / "exact_duplicates.csv").exists():
            with open(p8_dir / "exact_duplicates.csv", encoding="utf-8") as fh:
                dup_count = max(sum(1 for _ in fh) - 1, 0)
        if (p8_dir / "conflicts.csv").exists():
            with open(p8_dir / "conflicts.csv", encoding="utf-8") as fh:
                conflict_count = max(sum(1 for _ in fh) - 1, 0)

        total_records = sum(s["record_count"] for s in states)
        states_with_data = sum(1 for s in states if s["has_price_data"])
        min_dates = [s["first_date"] for s in states if s.get("first_date")]
        max_dates = [s["last_date"] for s in states if s.get("last_date")]

        return {
            "total_source_records": manifest_info.get("total_rows", total_records),
            "total_imported_records": total_records,
            "unique_commodities": commodities.get("total", 0),
            "total_lgd_states_and_uts": len(states),
            "states_with_price_data": states_with_data,
            "states_without_price_data": len(states) - states_with_data,
            "unique_districts": districts.get("total", 0),
            "unique_markets": markets.get("total", 0),
            "duplicate_candidates_detected": dup_count,
            "conflicting_records_detected": conflict_count,
            "first_available_date": min(min_dates) if min_dates else None,
            "latest_available_date": max(max_dates) if max_dates else None,
            "source_files_count": len(source_files),
            "manifest": manifest_info,
        }

    def get_analytics_trends(
        self,
        commodity: str,
        state: Optional[str] = None,
        district: Optional[str] = None,
        market: Optional[str] = None,
        granularity: str = "monthly",
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
    ) -> dict[str, Any]:
        if not self._has_archive():
            return {"commodity": commodity, "granularity": granularity, "points": []}

        where_sql, params = self._build_where(
            state=state,
            district=district,
            market=market,
            commodity=commodity,
            start_date=start_date,
            end_date=end_date,
            valid_only=True,
        )
        bucket_expr = {
            "daily": "CAST(arrival_date AS VARCHAR)",
            "monthly": "STRFTIME(arrival_date, '%Y-%m')",
            "yearly": "CAST(EXTRACT(YEAR FROM arrival_date)::INT AS VARCHAR)",
        }.get(granularity, "STRFTIME(arrival_date, '%Y-%m')")

        glob = self._glob()
        con = self._connect()
        try:
            df = con.execute(
                f"""
                SELECT
                    {bucket_expr} AS period,
                    COUNT(*) AS observations,
                    ROUND(AVG(modal_price), 2) AS avg_modal_price,
                    ROUND(MIN(min_price), 2) AS min_price,
                    ROUND(MAX(max_price), 2) AS max_price,
                    ROUND(STDDEV_SAMP(modal_price), 2) AS volatility_std
                FROM read_parquet('{glob}', hive_partitioning=true)
                {where_sql}
                GROUP BY period
                ORDER BY period ASC
                """,
                params,
            ).df()
            return {
                "commodity": commodity,
                "state": state,
                "market": market,
                "granularity": granularity,
                "points": df.where(pd.notna(df), None).to_dict(orient="records"),
            }
        finally:
            con.close()

    def get_analytics_seasonal(
        self,
        commodity: str,
        state: Optional[str] = None,
        market: Optional[str] = None,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
    ) -> dict[str, Any]:
        if not self._has_archive():
            return {"commodity": commodity, "months": []}

        where_sql, params = self._build_where(
            state=state,
            market=market,
            commodity=commodity,
            start_date=start_date,
            end_date=end_date,
            valid_only=True,
        )
        glob = self._glob()
        con = self._connect()
        try:
            df = con.execute(
                f"""
                SELECT
                    EXTRACT(MONTH FROM arrival_date)::INT AS month,
                    COUNT(*) AS observations,
                    ROUND(AVG(modal_price), 2) AS avg_modal_price,
                    ROUND(MEDIAN(modal_price), 2) AS median_modal_price,
                    ROUND(STDDEV_SAMP(modal_price), 2) AS std_modal_price,
                    ROUND(MIN(modal_price), 2) AS min_modal_price,
                    ROUND(MAX(modal_price), 2) AS max_modal_price
                FROM read_parquet('{glob}', hive_partitioning=true)
                {where_sql}
                GROUP BY month
                ORDER BY month ASC
                """,
                params,
            ).df()
            return {
                "commodity": commodity,
                "state": state,
                "market": market,
                "months": df.where(pd.notna(df), None).to_dict(orient="records"),
            }
        finally:
            con.close()

    def get_analytics_market_comparison(
        self,
        commodity: str,
        state: Optional[str] = None,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
        limit: int = 25,
    ) -> dict[str, Any]:
        if not self._has_archive():
            return {"commodity": commodity, "markets": []}

        where_sql, params = self._build_where(
            state=state,
            commodity=commodity,
            start_date=start_date,
            end_date=end_date,
            valid_only=True,
        )
        glob = self._glob()
        con = self._connect()
        try:
            df = con.execute(
                f"""
                SELECT
                    state_name AS state,
                    district_name AS district,
                    market_name AS market,
                    COUNT(*) AS observations,
                    ROUND(AVG(modal_price), 2) AS avg_modal_price,
                    ROUND(MIN(modal_price), 2) AS min_modal_price,
                    ROUND(MAX(modal_price), 2) AS max_modal_price,
                    ROUND(STDDEV_SAMP(modal_price), 2) AS std_modal_price,
                    CAST(MAX(arrival_date) AS VARCHAR) AS latest_date
                FROM read_parquet('{glob}', hive_partitioning=true)
                {where_sql}
                GROUP BY state_name, district_name, market_name
                ORDER BY observations DESC
                LIMIT ?
                """,
                [*params, limit],
            ).df()
            return {
                "commodity": commodity,
                "state": state,
                "markets": df.where(pd.notna(df), None).to_dict(orient="records"),
            }
        finally:
            con.close()

    def get_analytics_volatility(
        self,
        commodity: str,
        state: Optional[str] = None,
        market: Optional[str] = None,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
    ) -> dict[str, Any]:
        if not self._has_archive():
            return {"commodity": commodity, "monthly_changes": [], "yearly_changes": []}

        where_sql, params = self._build_where(
            state=state,
            market=market,
            commodity=commodity,
            start_date=start_date,
            end_date=end_date,
            valid_only=True,
        )
        glob = self._glob()
        con = self._connect()
        try:
            monthly_df = con.execute(
                f"""
                WITH m AS (
                    SELECT
                        STRFTIME(arrival_date, '%Y-%m') AS period,
                        AVG(modal_price) AS avg_price,
                        STDDEV_SAMP(modal_price) AS std_price,
                        COUNT(*) AS observations
                    FROM read_parquet('{glob}', hive_partitioning=true)
                    {where_sql}
                    GROUP BY period
                )
                SELECT
                    period,
                    ROUND(avg_price, 2) AS avg_modal_price,
                    ROUND(std_price, 2) AS std_modal_price,
                    ROUND(CASE WHEN avg_price > 0 THEN (std_price / avg_price) * 100 ELSE NULL END, 2) AS cv_pct,
                    ROUND(
                        CASE WHEN LAG(avg_price) OVER (ORDER BY period) > 0
                        THEN ((avg_price - LAG(avg_price) OVER (ORDER BY period)) / LAG(avg_price) OVER (ORDER BY period)) * 100
                        ELSE NULL END, 2
                    ) AS mom_change_pct,
                    observations
                FROM m
                ORDER BY period DESC
                LIMIT 120
                """,
                params,
            ).df()

            yearly_df = con.execute(
                f"""
                WITH y AS (
                    SELECT
                        EXTRACT(YEAR FROM arrival_date)::INT AS year,
                        AVG(modal_price) AS avg_price,
                        STDDEV_SAMP(modal_price) AS std_price,
                        COUNT(*) AS observations
                    FROM read_parquet('{glob}', hive_partitioning=true)
                    {where_sql}
                    GROUP BY year
                )
                SELECT
                    year,
                    ROUND(avg_price, 2) AS avg_modal_price,
                    ROUND(std_price, 2) AS std_modal_price,
                    ROUND(
                        CASE WHEN LAG(avg_price) OVER (ORDER BY year) > 0
                        THEN ((avg_price - LAG(avg_price) OVER (ORDER BY year)) / LAG(avg_price) OVER (ORDER BY year)) * 100
                        ELSE NULL END, 2
                    ) AS yoy_change_pct,
                    observations
                FROM y
                ORDER BY year DESC
                """,
                params,
            ).df()

            return {
                "commodity": commodity,
                "state": state,
                "market": market,
                "monthly_changes": monthly_df.where(pd.notna(monthly_df), None).to_dict(orient="records"),
                "yearly_changes": yearly_df.where(pd.notna(yearly_df), None).to_dict(orient="records"),
            }
        finally:
            con.close()

    def get_forecast_eligibility(
        self,
        commodity: Optional[str] = None,
        state: Optional[str] = None,
        eligible_only: Optional[bool] = None,
        page: int = 1,
        page_size: int = 50,
    ) -> dict[str, Any]:
        """Evaluate commodity-market forecast readiness across the dataset."""
        if not self._has_archive():
            return {"total": 0, "page": page, "page_size": page_size, "items": []}

        # Load trained model metrics if present
        trained_metrics: dict[tuple[str, str], dict[str, Any]] = {}
        mc_path = self.reports_dir / "model_comparison.csv"
        if mc_path.exists():
            mc_df = pd.read_csv(mc_path)
            sub = mc_df[mc_df["horizon"] == 7] if "horizon" in mc_df.columns else mc_df
            for _, r in sub.iterrows():
                key = (str(r["commodity"]).strip().casefold(), str(r["market"]).strip().casefold())
                if key not in trained_metrics:
                    trained_metrics[key] = {
                        "model_name": str(r.get("model", "ensemble")),
                        "mae": round(float(r["mae"]), 2) if pd.notna(r.get("mae")) else None,
                        "rmse": round(float(r["rmse"]), 2) if pd.notna(r.get("rmse")) else None,
                        "mase_vs_naive": round(float(r["mase"]), 3) if pd.notna(r.get("mase")) else None,
                        "directional_accuracy": (
                            round(float(r["directional_accuracy"]), 3)
                            if pd.notna(r.get("directional_accuracy"))
                            else None
                        ),
                    }

        where_sql, params = self._build_where(
            state=state,
            commodity=commodity,
            valid_only=True,
        )
        having_sql = ""
        if eligible_only is True:
            having_sql = "HAVING COUNT(*) >= 500 AND COUNT(DISTINCT arrival_date) >= 180"
        elif eligible_only is False:
            having_sql = "HAVING COUNT(*) < 500 OR COUNT(DISTINCT arrival_date) < 180"

        offset = (max(page, 1) - 1) * page_size
        glob = self._glob()
        con = self._connect()
        try:
            total = int(
                con.execute(
                    f"""
                    SELECT COUNT(*) FROM (
                        SELECT 1
                        FROM read_parquet('{glob}', hive_partitioning=true)
                        {where_sql}
                        GROUP BY commodity_name, state_name, district_name, market_name
                        {having_sql}
                    )
                    """,
                    params,
                ).fetchone()[0]
            )
            df = con.execute(
                f"""
                SELECT
                    commodity_name AS commodity,
                    state_name AS state,
                    district_name AS district,
                    market_name AS market,
                    COUNT(*) AS record_count,
                    COUNT(DISTINCT arrival_date) AS distinct_dates,
                    CAST(MIN(arrival_date) AS VARCHAR) AS first_date,
                    CAST(MAX(arrival_date) AS VARCHAR) AS last_date
                FROM read_parquet('{glob}', hive_partitioning=true)
                {where_sql}
                GROUP BY commodity_name, state_name, district_name, market_name
                {having_sql}
                ORDER BY distinct_dates DESC, record_count DESC
                LIMIT ? OFFSET ?
                """,
                [*params, page_size, offset],
            ).df()

            items: list[dict[str, Any]] = []
            for _, r in df.iterrows():
                rec_cnt = int(r["record_count"])
                dist_d = int(r["distinct_dates"])
                eligible = rec_cnt >= 500 and dist_d >= 180
                cmdt_str = str(r["commodity"])
                mkt_str = str(r["market"])
                # Match against trained pilot models (strip APMC suffix if needed)
                mkt_norm = re.sub(r"\s+APMC$", "", mkt_str, flags=re.IGNORECASE).strip()
                t_meta = trained_metrics.get((cmdt_str.casefold(), mkt_norm.casefold())) or trained_metrics.get(
                    (cmdt_str.casefold(), mkt_str.casefold())
                )
                if t_meta:
                    status = "trained"
                    reason = "Chronologically validated model deployed (7/14/30d horizons)"
                elif eligible:
                    status = "eligible_untrained"
                    reason = f"Sufficient history ({dist_d} dates, {rec_cnt:,} records); ready for model training"
                else:
                    status = "insufficient_data"
                    reason = f"Insufficient history ({dist_d} dates, {rec_cnt:,} records; min 180 dates & 500 records)"

                items.append(
                    {
                        "commodity": cmdt_str,
                        "state": str(r["state"]),
                        "district": str(r["district"]),
                        "market": mkt_str,
                        "record_count": rec_cnt,
                        "distinct_dates": dist_d,
                        "first_date": r["first_date"],
                        "last_date": r["last_date"],
                        "eligible": eligible,
                        "status": status,
                        "reason": reason,
                        "metrics": t_meta,
                    }
                )
            return {"total": total, "page": page, "page_size": page_size, "items": items}
        finally:
            con.close()
