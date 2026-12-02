import pytest

from farmprice.advice.decision_engine import FarmerContext, evaluate_farmer_decision
from farmprice.intelligence.mandi_comparison import MandiComparisonEntry, MandiComparisonResult
from farmprice.intelligence.risk_analysis import analyze_forecast_risk


def _make_risk(
    crop: str = "Onion",
    market: str = "Surat",
    current: float = 2000.0,
    pred: float = 2250.0,
    lo: float = 2120.0,
    hi: float = 2380.0,
    horizon: int = 7,
    data_date: str = "2026-12-01",
    as_of_date: str = "2026-12-01",
    emp_cov: float = 0.82,
):
    return analyze_forecast_risk(
        crop=crop,
        market=market,
        current_price=current,
        predicted_price=pred,
        lower_bound=lo,
        upper_bound=hi,
        forecast_horizon_days=horizon,
        data_date=data_date,
        as_of_date=as_of_date,
        nominal_coverage=0.80,
        empirical_holdout_coverage=emp_cov,
        historical_model_error={"mae": 90.0, "smape": 8.0},
    )


def test_decision_wait_when_financially_justified():
    risk = _make_risk(current=2000.0, pred=2280.0, lo=2140.0, hi=2400.0)
    farmer = FarmerContext(
        crop="Onion",
        current_market="Surat",
        harvest_quantity_quintals=20.0,
        storage_available=True,
        storage_capacity_quintals=30.0,
        storage_cost_per_quintal_per_week=25.0,
        expected_selling_expenses_per_quintal=80.0,
        immediate_cash_required=False,
        crop_perishability="medium",
        spoilage_rate_per_week=0.015,
        max_waiting_days=14,
    )
    res = evaluate_farmer_decision(farmer, risk)
    assert res.recommendation == "CONSIDER_WAITING"
    assert res.estimated_incremental_value > 100.0
    assert res.downside_scenario["incremental_value_per_quintal"] > 0


def test_decision_sell_immediately_on_price_drop():
    risk = _make_risk(current=2000.0, pred=1850.0, lo=1780.0, hi=1950.0)
    farmer = FarmerContext(
        crop="Onion",
        current_market="Surat",
        harvest_quantity_quintals=20.0,
        storage_available=True,
        expected_selling_expenses_per_quintal=80.0,
    )
    res = evaluate_farmer_decision(farmer, risk)
    assert res.recommendation == "SELL_NOW"
    assert res.estimated_incremental_value < 0


def test_decision_rejects_waiting_when_costs_exceed_benefits():
    # Gross predicted price rises slightly (+60/qtl), but storage + spoilage eat it
    risk = _make_risk(current=2000.0, pred=2060.0, lo=1960.0, hi=2160.0, horizon=14)
    farmer = FarmerContext(
        crop="Onion",
        current_market="Surat",
        harvest_quantity_quintals=20.0,
        storage_available=True,
        storage_cost_per_quintal_per_week=50.0,
        expected_selling_expenses_per_quintal=80.0,
        spoilage_rate_per_week=0.03,
    )
    res = evaluate_farmer_decision(farmer, risk)
    assert res.recommendation == "SELL_NOW"
    assert res.estimated_incremental_value < 0


def test_decision_alternative_mandi_recommendation():
    risk = _make_risk(current=2000.0, pred=2010.0, lo=1950.0, hi=2070.0)
    comp = MandiComparisonResult(
        crop="Onion",
        variety=None,
        as_of_date="2026-12-01",
        quantity_quintals=20.0,
        vehicle_type="pickup_mini_truck",
        farmer_location={"lat": 21.19, "lon": 72.83},
        best_market="Padra",
        best_net_value=2150.0,
        comparisons=[
            MandiComparisonEntry(
                market_id="gj_padra_apmc",
                market_name="Padra",
                district="Vadodara",
                crop="Onion",
                variety="Desi",
                unit="Rs./Quintal",
                distance_km=95.0,
                road_distance_km=118.0,
                current_price=2300.0,
                estimated_expenses=150.0,
                estimated_net_value=2150.0,
                estimated_net_lot_value=43000.0,
                expense_breakdown={},
                price_update_date="2026-12-01",
                days_since_update=0,
                ranking=1,
                data_reliability_status="fresh",
            ),
            MandiComparisonEntry(
                market_id="gj_surat_apmc",
                market_name="Surat",
                district="Surat",
                crop="Onion",
                variety="Desi",
                unit="Rs./Quintal",
                distance_km=0.0,
                road_distance_km=0.0,
                current_price=2000.0,
                estimated_expenses=70.0,
                estimated_net_value=1930.0,
                estimated_net_lot_value=38600.0,
                expense_breakdown={},
                price_update_date="2026-12-01",
                days_since_update=0,
                ranking=2,
                data_reliability_status="fresh",
            ),
        ],
        limitations=[],
    )
    farmer = FarmerContext(
        crop="Onion",
        current_market="Surat",
        harvest_quantity_quintals=20.0,
        storage_available=True,
    )
    res = evaluate_farmer_decision(farmer, risk, mandi_comparison=comp)
    assert res.recommendation == "CONSIDER_ANOTHER_MANDI"
    assert res.alternative_mandi["market_name"] == "Padra"
    assert res.alternative_mandi["net_gain_per_quintal"] == pytest.approx(220.0)


def test_decision_no_clear_financial_advantage():
    # +30/qtl net gain (~1.56%) is positive but below min_net_gain_pct (3%)
    risk = _make_risk(current=2000.0, pred=2080.0, lo=2020.0, hi=2140.0, horizon=7)
    farmer = FarmerContext(
        crop="Potato",
        current_market="Surat",
        harvest_quantity_quintals=20.0,
        storage_available=True,
        storage_cost_per_quintal_per_week=30.0,
        expected_selling_expenses_per_quintal=80.0,
        spoilage_rate_per_week=0.01,
    )
    res = evaluate_farmer_decision(farmer, risk)
    assert res.recommendation == "NO_CLEAR_FINANCIAL_ADVANTAGE"


def test_decision_low_confidence_perishable_storage_and_insufficient():
    # Low confidence (wide interval)
    wide_risk = _make_risk(current=2000.0, pred=2300.0, lo=1600.0, hi=2700.0)
    farmer_ok = FarmerContext(
        crop="Onion",
        current_market="Surat",
        harvest_quantity_quintals=20.0,
        storage_available=True,
    )
    assert evaluate_farmer_decision(farmer_ok, wide_risk).recommendation == "LOW_CONFIDENCE"

    # Perishable crop (Tomato over 14 days)
    good_risk = _make_risk(
        crop="Tomato", current=2000.0, pred=2400.0, lo=2250.0, hi=2550.0, horizon=14
    )
    farmer_tom = FarmerContext(
        crop="Tomato",
        current_market="Surat",
        harvest_quantity_quintals=20.0,
        storage_available=True,
        crop_perishability="high",
    )
    assert evaluate_farmer_decision(farmer_tom, good_risk).recommendation == "SELL_NOW"

    # Storage unavailable
    farmer_no_stor = FarmerContext(
        crop="Onion",
        current_market="Surat",
        harvest_quantity_quintals=20.0,
        storage_available=False,
    )
    assert evaluate_farmer_decision(farmer_no_stor, good_risk).recommendation == "SELL_NOW"

    # Insufficient farmer info
    farmer_missing = FarmerContext(crop="Onion", current_market="Surat")
    assert evaluate_farmer_decision(farmer_missing, good_risk).recommendation == "INSUFFICIENT_DATA"
