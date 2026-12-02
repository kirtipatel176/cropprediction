"""Unit tests for Phase 8 schema mapping, validation, and source reconciliation."""

from __future__ import annotations

import pandas as pd

from farmprice.clean.kaggle_validation import (
    classify_statistical_outliers,
    standardize_pilot_commodity,
    validate_standardized_records,
)
from farmprice.clean.schema_mapping import (
    STANDARD_SCHEMA_COLUMNS,
    standardize_dataframe_schema,
)
from farmprice.clean.source_reconciliation import reconcile_sources


def test_schema_mapping_preserves_provenance_and_handles_variants() -> None:
    df = pd.DataFrame(
        {
            "State": ["Gujarat"],
            "District": ["Surat"],
            "Market": ["Surat APMC"],
            "Commodity": ["Onion"],
            "Variety": ["Red"],
            "Grade": ["FAQ"],
            "Arrival_Date": ["01/12/2026"],
            "Min_x0020_Price": [1200.0],
            "Max_x0020_Price": [1800.0],
            "Modal_x0020_Price": [1500.0],
        }
    )
    std = standardize_dataframe_schema(
        df,
        source_name="data_gov_snapshot",
        source_file="snapshot.csv.gz",
        source_updated_at="2026-12-01",
    )
    assert list(std.columns) == STANDARD_SCHEMA_COLUMNS
    assert std.loc[0, "market_name"] == "Surat"
    assert std.loc[0, "raw_market_name"] == "Surat APMC"
    assert std.loc[0, "arrival_date"] == "2026-12-01"
    assert std.loc[0, "modal_price"] == 1500.0
    assert std.loc[0, "source_name"] == "data_gov_snapshot"


def test_commodity_standardization_does_not_merge_distinct_crops() -> None:
    assert standardize_pilot_commodity("Onion") == ("Onion", True)
    assert standardize_pilot_commodity("Onion Green") == ("Onion Green", False)
    assert standardize_pilot_commodity("Potato") == ("Potato", True)
    assert standardize_pilot_commodity("Tomato") == ("Tomato", True)
    assert standardize_pilot_commodity("Wheat") == ("Wheat", False)


def test_validation_flags_anomalies_without_deleting() -> None:
    df = pd.DataFrame(
        {
            "state_name": ["Gujarat", "Gujarat", "Gujarat"],
            "district_name": ["Surat", "Surat", "Surat"],
            "market_name": ["Surat", "Surat", "Surat"],
            "commodity_name": ["Onion", "Onion", "Onion"],
            "variety_name": ["Red", "Red", "Red"],
            "grade_name": ["FAQ", "FAQ", "FAQ"],
            "arrival_date": ["2024-01-01", "2024-01-02", "2024-01-03"],
            "min_price": [1000.0, 2000.0, -10.0],
            "max_price": [1500.0, 1500.0, 1500.0],
            "modal_price": [1200.0, 1800.0, 1200.0],
        }
    )
    validated, summary = validate_standardized_records(df)
    assert len(validated) == 3
    assert summary["max_lt_min"] == 1
    assert summary["negative_prices"] == 1
    assert summary["valid_records"] == 1
    assert list(validated["validation_status"]) == ["valid", "invalid", "invalid"]


def test_outlier_classification_preserves_all_rows() -> None:
    dates = pd.date_range("2024-01-01", periods=15, freq="D")
    prices = [1000.0] * 14 + [2500.0]
    df = pd.DataFrame(
        {
            "market_name": ["Surat"] * 15,
            "commodity_name": ["Onion"] * 15,
            "arrival_date": dates.strftime("%Y-%m-%d"),
            "min_price": [p - 100 for p in prices],
            "max_price": [p + 100 for p in prices],
            "modal_price": prices,
        }
    )
    classes = classify_statistical_outliers(df)
    assert len(classes) == 15
    assert classes.iloc[-1] in {"genuine_market_shock", "unusual_valid_observation", "normal"}


def test_source_reconciliation_preserves_conflicts_and_applies_precedence() -> None:
    df = pd.DataFrame(
        {
            "arrival_date": ["2024-05-01", "2024-05-01", "2024-05-02", "2024-05-02"],
            "state_name": ["Gujarat", "Gujarat", "Gujarat", "Gujarat"],
            "district_name": ["Surat", "Surat", "Surat", "Surat"],
            "market_name": ["Surat", "Surat", "Surat", "Surat"],
            "commodity_name": ["Onion", "Onion", "Onion", "Onion"],
            "variety_name": ["Red", "Red", "Red", "Red"],
            "grade_name": ["FAQ", "FAQ", "FAQ", "FAQ"],
            "min_price": [1000.0, 1000.0, 1100.0, 1100.0],
            "max_price": [1400.0, 1400.0, 1500.0, 1500.0],
            "modal_price": [1200.0, 1200.0, 1300.0, 1350.0],
            "source_name": [
                "existing_hf_gujarat",
                "kaggle_mandi",
                "existing_hf_gujarat",
                "kaggle_mandi",
            ],
        }
    )
    reconciled, reports = reconcile_sources(df)
    assert reports["summary"]["exact_duplicate_rows"] == 1
    assert reports["summary"]["conflicting_identities"] == 1
    assert reports["summary"]["conflicting_rows"] == 2
    assert len(reconciled) == 2
    # On 2024-05-02 conflict, existing_hf_gujarat (rank 2) wins over kaggle_mandi (rank 3)
    row_conflict = reconciled.loc[reconciled["arrival_date"] == "2024-05-02"].iloc[0]
    assert row_conflict["modal_price"] == 1300.0
    assert bool(row_conflict["conflict_flag"]) is True
    assert row_conflict["source_name"] == "existing_hf_gujarat"
