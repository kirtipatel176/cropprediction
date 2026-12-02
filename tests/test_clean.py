import pandas as pd

from farmprice.clean.checks import basic_checks, flag_outliers, validate_prices
from farmprice.clean.coverage import build_coverage_report, build_quality_report, generate_reports
from farmprice.clean.prices_clean import build_daily_calendar, clean_prices, normalize_units


def test_basic_checks_detects_anomalies():
    df = pd.DataFrame(
        {
            "date": ["2026-01-01", "2026-01-01", "2026-01-02", "2026-01-03"],
            "market": ["M1", "M1", "M1", "M1"],
            "commodity": ["C1", "C1", "C1", "C1"],
            "variety": ["V1", "V1", "V1", "V1"],
            "min_price": [100.0, 100.0, 200.0, 100.0],
            "modal_price": [150.0, 150.0, 150.0, 0.0],
            "max_price": [200.0, 200.0, 140.0, 120.0],
        }
    )
    checks = basic_checks(df)
    assert checks["duplicates"] == 1
    assert checks["min_gt_modal"] == 2
    assert checks["modal_gt_max"] == 1
    assert checks["non_positive"] == 1
    assert checks["missing_modal"] == 0


def test_validate_prices_flags_without_deleting():
    df = pd.DataFrame(
        {
            "date": ["2026-01-01", "2026-01-01", "not-a-date", "2026-01-04", "2026-01-05"],
            "state": ["Gujarat"] * 5,
            "district": ["Surat"] * 5,
            "market": ["Surat APMC", "Surat APMC", "Unknown APMC", "Surat APMC", "Surat APMC"],
            "commodity": ["Onion", "Onion", "Onion", "FakeCrop", "Onion"],
            "variety": ["Other"] * 5,
            "grade": ["FAQ"] * 5,
            "min_price": [100.0, 100.0, -5.0, 200.0, 100.0],
            "modal_price": [150.0, 150.0, 0.0, 150.0, None],
            "max_price": [200.0, 200.0, 100.0, 140.0, 200.0],
            "unit": ["Rs./Quintal", "Rs./Quintal", "Rs./Quintal", "Rs./Kg", "Rs./Quintal"],
        }
    )
    summary, flagged = validate_prices(
        df,
        expected_markets={"Surat APMC"},
        expected_commodities={"Onion"},
        expected_unit="Rs./Quintal",
    )
    assert len(flagged) == 5  # abnormal rows preserved, never silently deleted
    assert summary["duplicates"] == 1
    assert summary["invalid_dates"] == 1
    assert summary["invalid_markets"] == 1
    assert summary["invalid_commodities"] == 1
    assert summary["negative_prices"] == 1
    assert summary["zero_prices"] == 1
    assert summary["min_gt_modal"] == 1
    assert summary["modal_gt_max"] == 1
    assert summary["inconsistent_units"] == 1
    assert summary["missing_modal"] == 1


def test_clean_prices_deduplicates_and_handles_empty():
    empty_clean = clean_prices(pd.DataFrame())
    assert empty_clean.empty
    assert "is_outlier" in empty_clean.columns

    raw = pd.DataFrame(
        {
            "Arrival_Date": ["2026-01-01", "2026-01-01", "2026-01-02"],
            "Market": ["M1", "M1", "M1"],
            "Commodity": ["C1", "C1", "C1"],
            "Variety": ["V1", "V1", "V1"],
            "Min_Price": [100, 100, 105],
            "Max_Price": [150, 150, 155],
            "Modal_Price": [120, 125, 130],
            "Arrivals": [10, 12, 15],
        }
    )
    cleaned = clean_prices(raw)
    assert len(cleaned) == 2
    assert cleaned.iloc[0]["modal_price"] == 125.0


def test_clean_prices_handles_xml_columns_grade_and_dayfirst():
    raw = pd.DataFrame(
        {
            "State": ["Gujarat", "Gujarat"],
            "District": ["Rajkot", "Rajkot"],
            "Market": ["Rajkot APMC", "Rajkot APMC"],
            "Commodity": ["Groundnut", "Groundnut"],
            "Variety": ["Bold", "Bold"],
            "Grade": ["FAQ", "Large"],
            "Arrival_Date": ["01/12/2026", "01/12/2026"],
            "Min_x0020_Price": [5000.0, 5200.0],
            "Max_x0020_Price": [5600.0, 5800.0],
            "Modal_x0020_Price": [5400.0, 5500.0],
        }
    )
    cleaned = clean_prices(raw)
    assert len(cleaned) == 2
    assert cleaned["date"].iloc[0] == pd.Timestamp("2026-12-01")
    assert basic_checks(cleaned)["duplicates"] == 0


def test_flag_outliers_only_flags_extreme_spike():
    values = [100.0 + (i % 3) for i in range(40)]
    values[35] = 500.0
    s = pd.Series(values)
    flags = flag_outliers(s, window=30, k=6.0)
    assert bool(flags.iloc[35]) is True
    assert flags.iloc[:30].sum() == 0


def test_build_daily_calendar_marks_gaps_and_holidays():
    # 2026-11-28 (Sat), 2026-11-29 (Sun=holiday), 2026-11-30 (Mon=missing report), 2026-12-01 (Tue)
    df = pd.DataFrame(
        {
            "date": ["2026-11-28", "2026-12-01"],
            "modal_price": [100.0, 110.0],
        }
    )
    cal = build_daily_calendar(df)
    assert len(cal) == 4
    assert list(cal["is_gap"]) == [False, True, True, False]
    assert list(cal["missing_reason"]) == [
        "observed",
        "market_holiday",
        "missing_mandi_report",
        "observed",
    ]
    # Target price is never forward-filled
    assert pd.isna(cal.loc["2026-11-29", "modal_price"])


def test_normalize_units_converts_kg_and_tonne_to_quintal():
    df = pd.DataFrame(
        {
            "min_price": [10.0, 10000.0, 1000.0],
            "max_price": [15.0, 15000.0, 1500.0],
            "modal_price": [12.0, 12000.0, 1200.0],
            "unit": ["Rs./Kg", "Rs./Tonne", "Rs./Quintal"],
        }
    )
    norm, converted = normalize_units(df)
    assert converted == 2
    assert list(norm["modal_price"]) == [1200.0, 1200.0, 1200.0]
    assert list(norm["unit"]) == ["Rs./Quintal", "Rs./Quintal", "Rs./Quintal"]


def test_coverage_and_quality_reports_with_sunday_separation(tmp_path):
    # 2026-11-28 (Sat) to 2026-12-01 (Tue): 4 days; 2026-11-29 is Sunday
    raw_df = pd.DataFrame(
        {
            "State": ["Gujarat", "Gujarat", "Gujarat"],
            "District": ["Surat", "Surat", "Rajkot"],
            "Market": ["Surat APMC", "Surat APMC", "Rajkot APMC"],
            "Commodity": ["Onion", "Onion", "Potato"],
            "Variety": ["Other", "Other", "Local"],
            "Grade": ["FAQ", "FAQ", "FAQ"],
            "Arrival_Date": ["28/11/2026", "01/12/2026", "01/12/2026"],
            "Min_x0020_Price": [2000.0, 2100.0, 1000.0],
            "Max_x0020_Price": [2500.0, 2600.0, 1400.0],
            "Modal_x0020_Price": [2200.0, 2300.0, 1200.0],
        }
    )
    raw_file = tmp_path / "sample.csv"
    raw_df.to_csv(raw_file, index=False)

    cov_df, qual_df, paths = generate_reports(
        raw_path=raw_file,
        reports_dir=tmp_path / "reports",
        start_date="2026-11-28",
        end_date="2026-12-01",
    )
    assert paths["coverage_report"].exists()
    assert paths["data_quality_report"].exists()
    surat_row = cov_df[cov_df["market"] == "Surat"].iloc[0]
    assert surat_row["expected_calendar_days"] == 4
    assert surat_row["observed_dates"] == 2
    assert surat_row["sunday_missing_dates"] == 1
    assert surat_row["non_sunday_missing_dates"] == 1
    assert surat_row["data_coverage_pct"] == 50.0
    assert len(qual_df) == 2

    # Direct builder sanity check on empty input
    assert build_coverage_report(pd.DataFrame()).empty
    assert build_quality_report(pd.DataFrame()).empty
