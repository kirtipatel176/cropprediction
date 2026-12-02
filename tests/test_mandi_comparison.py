import pandas as pd
import pytest

from farmprice.intelligence.mandi_comparison import (
    TransportCostModel,
    compare_nearby_mandis,
    haversine_km,
)


def _sample_registry() -> pd.DataFrame:
    return pd.DataFrame(
        [
            {
                "market_id": "gj_anand",
                "market": "Anand",
                "district": "Anand",
                "state": "Gujarat",
                "latitude": 22.5645,
                "longitude": 72.9289,
                "coordinate_source": "verified",
                "verification_status": "verified",
            },
            {
                "market_id": "gj_nadiad",
                "market": "Nadiad",
                "district": "Kheda",
                "state": "Gujarat",
                "latitude": 22.6916,
                "longitude": 72.8634,
                "coordinate_source": "verified",
                "verification_status": "verified",
            },
            {
                "market_id": "gj_ahmedabad",
                "market": "Ahmedabad",
                "district": "Ahmedabad",
                "state": "Gujarat",
                "latitude": 23.0225,
                "longitude": 72.5714,
                "coordinate_source": "verified",
                "verification_status": "verified",
            },
            {
                "market_id": "gj_missing",
                "market": "MissingPriceMandi",
                "district": "Kheda",
                "state": "Gujarat",
                "latitude": 22.75,
                "longitude": 72.95,
                "coordinate_source": "verified",
                "verification_status": "verified",
            },
            {
                "market_id": "gj_unverified",
                "market": "UnverifiedMandi",
                "district": "Unknown",
                "state": "Gujarat",
                "latitude": None,
                "longitude": None,
                "coordinate_source": "missing_or_invalid",
                "verification_status": "unresolved",
            },
        ]
    )


def test_haversine_and_transport_cost_scaling():
    dist = haversine_km(22.5645, 72.9289, 22.6916, 72.8634)
    assert 14.0 < dist < 17.0

    mini = TransportCostModel(
        vehicle_type="pickup_mini_truck",
        vehicle_capacity_quintals=20.0,
        base_trip_fee_inr=400.0,
        per_km_rate_inr=20.0,
        road_detour_factor=1.0,
        loading_per_quintal=15.0,
        unloading_per_quintal=15.0,
        commission_pct=1.0,
        other_per_quintal=10.0,
    )
    e_small_qty = mini.estimate_expenses_per_quintal(10.0, 10.0, 2000.0)
    e_full_load = mini.estimate_expenses_per_quintal(10.0, 20.0, 2000.0)
    e_far = mini.estimate_expenses_per_quintal(50.0, 20.0, 2000.0)

    # Larger quantity amortizes fixed base/per-km trip cost per quintal
    assert e_full_load["transport_cost_per_quintal"] < e_small_qty["transport_cost_per_quintal"]
    # Greater distance increases transport cost
    assert e_far["transport_cost_per_quintal"] > e_full_load["transport_cost_per_quintal"]
    # Exact arithmetic: trip=400+10*20=600 -> 30/qtl + 15 + 15 + 20(comm) + 10 = 90/qtl
    assert e_full_load["total_expenses_per_quintal"] == pytest.approx(90.0)


def test_mandi_comparison_ranking_missing_and_stale():
    reg = _sample_registry()
    prices = pd.DataFrame(
        [
            # Fresh Anand (origin, 0 km)
            {
                "date": "2026-12-01",
                "market": "Anand",
                "market_id": "gj_anand",
                "commodity": "Onion",
                "variety": "Desi",
                "modal_price": 2000.0,
                "unit": "Rs./Quintal",
            },
            # Fresh Nadiad (~15.6 km away, higher price)
            {
                "date": "2026-12-01",
                "market": "Nadiad",
                "market_id": "gj_nadiad",
                "commodity": "Onion",
                "variety": "Desi",
                "modal_price": 2250.0,
                "unit": "Rs./Quintal",
            },
            # Stale Ahmedabad (10 days old, even higher nominal price)
            {
                "date": "2026-11-21",
                "market": "Ahmedabad",
                "market_id": "gj_ahmedabad",
                "commodity": "Onion",
                "variety": "Desi",
                "modal_price": 2500.0,
                "unit": "Rs./Quintal",
            },
            # Different crop should be ignored
            {
                "date": "2026-12-01",
                "market": "MissingPriceMandi",
                "market_id": "gj_missing",
                "commodity": "Potato",
                "variety": "Desi",
                "modal_price": 3000.0,
                "unit": "Rs./Quintal",
            },
        ]
    )

    res = compare_nearby_mandis(
        prices_df=prices,
        crop="Onion",
        origin_market="Anand",
        variety="Desi",
        quantity_quintals=20.0,
        as_of_date="2026-12-01",
        stale_days_threshold=3,
        market_registry=reg,
    )

    assert res.best_market == "Nadiad"
    by_name = {c.market_name: c for c in res.comparisons}
    assert by_name["Nadiad"].ranking == 1
    assert by_name["Nadiad"].data_reliability_status == "fresh"
    assert by_name["Nadiad"].estimated_net_value < by_name["Nadiad"].current_price
    assert by_name["Anand"].ranking == 2
    assert by_name["Ahmedabad"].data_reliability_status == "stale"
    assert by_name["MissingPriceMandi"].data_reliability_status == "unavailable"
    assert by_name["MissingPriceMandi"].ranking is None
    assert by_name["UnverifiedMandi"].data_reliability_status == "unverified_coordinates"
