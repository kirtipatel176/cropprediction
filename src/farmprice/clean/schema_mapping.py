"""Schema inspection and standardized mapping with full source provenance."""

from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Any

import pandas as pd
import pyarrow.parquet as pq

from farmprice.clean.markets import (
    make_market_id,
    normalize_commodity_name,
    normalize_district_name,
    normalize_market_name,
    normalize_state_name,
    normalize_text,
    normalize_variety_name,
)

# Standardized Phase 8 target schema (preserving provenance + normalized identifiers)
STANDARD_SCHEMA_COLUMNS: list[str] = [
    "state_name",
    "district_name",
    "market_name",
    "market_id",
    "commodity_name",
    "commodity_id",
    "variety_name",
    "grade_name",
    "arrival_date",
    "min_price",
    "max_price",
    "modal_price",
    "price_unit",
    "source_name",
    "source_record_id",
    "source_file",
    "source_updated_at",
    "raw_state_name",
    "raw_district_name",
    "raw_market_name",
    "raw_commodity_name",
    "raw_variety_name",
    "raw_grade_name",
]

# Explicit source-to-target column mapping supporting Kaggle, Hugging Face, Agmarknet, data.gov.in
DEFAULT_SCHEMA_MAPPING: dict[str, str] = {
    "State": "state_name",
    "state": "state_name",
    "state_name": "state_name",
    "District": "district_name",
    "district": "district_name",
    "district_name": "district_name",
    "Market": "market_name",
    "market": "market_name",
    "market_name": "market_name",
    "Commodity": "commodity_name",
    "commodity": "commodity_name",
    "cmdt_name": "commodity_name",
    "Commodity_Code": "commodity_id",
    "commodity_code": "commodity_id",
    "commodity_id": "commodity_id",
    "Variety": "variety_name",
    "variety": "variety_name",
    "variety_name": "variety_name",
    "Grade": "grade_name",
    "grade": "grade_name",
    "grade_name": "grade_name",
    "Arrival_Date": "arrival_date",
    "arrival_date": "arrival_date",
    "date": "arrival_date",
    "Min_Price": "min_price",
    "Min_x0020_Price": "min_price",
    "min_price": "min_price",
    "Max_Price": "max_price",
    "Max_x0020_Price": "max_price",
    "max_price": "max_price",
    "Modal_Price": "modal_price",
    "Modal_x0020_Price": "modal_price",
    "model_price": "modal_price",
    "modal_price": "modal_price",
    "Unit": "price_unit",
    "unit": "price_unit",
    "unit_name_price": "price_unit",
}


def inspect_parquet_schemas(parquet_dir: Path | str) -> list[dict[str, Any]]:
    """Inspect Arrow schemas and row counts across all Parquet files without loading data."""
    root = Path(parquet_dir)
    results: list[dict[str, Any]] = []
    for path in sorted(root.rglob("*.parquet")):
        pf = pq.ParquetFile(path)
        schema = pf.schema_arrow
        results.append(
            {
                "file": str(path),
                "num_rows": int(pf.metadata.num_rows),
                "num_row_groups": int(pf.metadata.num_row_groups),
                "columns": [{"name": f.name, "type": str(f.type)} for f in schema],
            }
        )
    return results


def _make_commodity_id(name: str, code: Any = None) -> str:
    if code is not None and pd.notna(code) and str(code).strip() not in ("", "None", "nan"):
        try:
            return f"agmarknet_{int(float(str(code).strip()))}"
        except (TypeError, ValueError):
            pass
    slug = normalize_commodity_name(name).lower().replace(" ", "_")
    return f"cmdt_{slug}" if slug else "cmdt_unknown"


def _make_source_record_id(row_tuple: tuple[Any, ...]) -> str:
    payload = "|".join("" if v is None or pd.isna(v) else str(v) for v in row_tuple)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()[:16]


def standardize_dataframe_schema(
    df: pd.DataFrame,
    source_name: str,
    source_file: str = "",
    source_updated_at: str = "",
    default_price_unit: str = "Rs./Quintal",
    column_mapping: dict[str, str] | None = None,
) -> pd.DataFrame:
    """Standardize a source DataFrame to Phase 8 schema while preserving raw provenance."""
    if df.empty:
        return pd.DataFrame(columns=STANDARD_SCHEMA_COLUMNS)

    mapping = column_mapping or DEFAULT_SCHEMA_MAPPING
    rename_map = {col: mapping[col] for col in df.columns if col in mapping}
    work = df.rename(columns=rename_map).copy()

    if work.columns.duplicated().any():
        deduped: dict[str, pd.Series] = {}
        for col_name in dict.fromkeys(work.columns):
            col_slice = work.loc[:, work.columns == col_name]
            if col_slice.shape[1] == 1:
                deduped[col_name] = col_slice.iloc[:, 0]
            else:
                deduped[col_name] = col_slice.bfill(axis=1).iloc[:, 0]
        work = pd.DataFrame(deduped, index=work.index)

    for raw_col, std_col in [
        ("raw_state_name", "state_name"),
        ("raw_district_name", "district_name"),
        ("raw_market_name", "market_name"),
        ("raw_commodity_name", "commodity_name"),
        ("raw_variety_name", "variety_name"),
        ("raw_grade_name", "grade_name"),
    ]:
        if std_col in work.columns:
            work[raw_col] = work[std_col].astype("string")
        else:
            work[raw_col] = pd.Series(pd.NA, index=work.index, dtype="string")
            work[std_col] = pd.Series("", index=work.index, dtype="string")

    work["state_name"] = work["state_name"].map(normalize_state_name)
    work["district_name"] = work["district_name"].map(normalize_district_name)
    work["market_name"] = work["market_name"].map(normalize_market_name)
    work["commodity_name"] = work["commodity_name"].map(normalize_commodity_name)
    work["variety_name"] = work["variety_name"].map(normalize_variety_name)
    work["grade_name"] = work["grade_name"].map(normalize_text)

    work["market_id"] = [
        make_market_id(s, m) for s, m in zip(work["state_name"], work["market_name"])
    ]

    if "commodity_id" in work.columns:
        work["commodity_id"] = [
            _make_commodity_id(c, code)
            for c, code in zip(work["commodity_name"], work["commodity_id"])
        ]
    else:
        work["commodity_id"] = [_make_commodity_id(c) for c in work["commodity_name"]]

    work["arrival_date"] = pd.to_datetime(
        work["arrival_date"], dayfirst=True, format="mixed", errors="coerce"
    ).dt.strftime("%Y-%m-%d")

    for pcol in ("min_price", "max_price", "modal_price"):
        if pcol in work.columns:
            work[pcol] = pd.to_numeric(work[pcol], errors="coerce").astype("float64")
        else:
            work[pcol] = pd.Series(float("nan"), index=work.index, dtype="float64")

    if "price_unit" in work.columns:
        work["price_unit"] = (
            work["price_unit"].map(normalize_text).replace("", default_price_unit)
        )
    else:
        work["price_unit"] = default_price_unit

    work["source_name"] = source_name
    work["source_file"] = source_file
    work["source_updated_at"] = source_updated_at
    work["source_record_id"] = [
        _make_source_record_id(row)
        for row in work[
            [
                "source_name",
                "arrival_date",
                "state_name",
                "district_name",
                "market_name",
                "commodity_name",
                "variety_name",
                "grade_name",
                "modal_price",
            ]
        ].itertuples(index=False, name=None)
    ]

    return work[STANDARD_SCHEMA_COLUMNS].reset_index(drop=True)
