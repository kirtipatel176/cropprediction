"""Module 4: Personalized Farmer Decision Engine.

Extends `farmprice.advice.rules` with farmer-specific constraints (harvest
quantity, storage capacity/cost, perishability, spoilage, cash urgency,
waiting horizon), alternative mandi comparisons, and scenario-based
(downside / expected / upside) net economic analysis.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any

from farmprice.advice.rules import make_advice
from farmprice.clean.markets import normalize_commodity_name, normalize_market_name
from farmprice.config import load_config, load_messages
from farmprice.intelligence.mandi_comparison import MandiComparisonResult, TransportCostModel
from farmprice.intelligence.risk_analysis import RiskAnalysisResult

RECOMMENDATION_ACTIONS = (
    "SELL_NOW",
    "CONSIDER_WAITING",
    "CONSIDER_ANOTHER_MANDI",
    "NO_CLEAR_FINANCIAL_ADVANTAGE",
    "LOW_CONFIDENCE",
    "INSUFFICIENT_DATA",
)


@dataclass(frozen=True)
class FarmerContext:
    """Farmer-specific inputs required for personalized selling advice."""

    crop: str
    current_market: str
    harvest_quantity_quintals: float | None = None
    crop_quality: str | None = None
    harvest_date: str | None = None
    storage_available: bool | None = None
    storage_capacity_quintals: float | None = None
    storage_cost_per_quintal_per_week: float | None = None
    transport_cost_per_quintal: float | None = None
    expected_selling_expenses_per_quintal: float | None = None
    immediate_cash_required: bool = False
    crop_perishability: str | None = None  # low | medium | high
    spoilage_rate_per_week: float | None = None
    max_waiting_days: int | None = None
    farmer_lat: float | None = None
    farmer_lon: float | None = None
    vehicle_type: str | None = None
    consent_given: bool = False


@dataclass(frozen=True)
class ScenarioOutcome:
    """Financial outcome for a single forecast scenario (lower, expected, upper)."""

    scenario: str
    gross_price_per_quintal: float
    gross_selling_value_lot: float
    storage_expenses_lot: float
    future_selling_expenses_lot: float
    expected_spoilage_loss_lot: float
    future_net_value_lot: float
    future_net_value_per_quintal: float
    incremental_value_lot: float
    incremental_value_per_quintal: float
    incremental_pct: float

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class DecisionResult:
    """Personalized selling recommendation with scenario economics and caveats."""

    recommendation: str
    baseline_rule_action: str | None
    crop: str
    current_market: str
    horizon_days: int
    quantity_quintals: float | None
    current_estimated_net_value: float | None  # per quintal
    current_estimated_net_lot_value: float | None
    expected_future_net_value: float | None  # per quintal
    expected_future_net_lot_value: float | None
    estimated_incremental_value: float | None  # per quintal
    estimated_incremental_lot_value: float | None
    downside_scenario: dict[str, Any] | None
    expected_scenario: dict[str, Any] | None
    upside_scenario: dict[str, Any] | None
    alternative_mandi: dict[str, Any] | None
    risk_level: str
    forecast_reliability: str
    explanation: str
    explanation_gu: str
    important_limitations: list[str]
    model_version: str | None = None
    dataset_version: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def _compute_scenario(
    scenario_name: str,
    forecast_price: float,
    quantity_qtl: float,
    immediate_net_lot: float,
    immediate_net_per_qtl: float,
    horizon_days: int,
    storage_cost_per_qtl_wk: float,
    future_selling_exp_per_qtl: float,
    spoilage_rate_per_wk: float,
) -> ScenarioOutcome:
    weeks = horizon_days / 7.0
    gross_lot = forecast_price * quantity_qtl
    storage_lot = storage_cost_per_qtl_wk * weeks * quantity_qtl
    spoilage_frac = min(0.95, max(0.0, spoilage_rate_per_wk * weeks))
    spoilage_loss_lot = gross_lot * spoilage_frac
    # Selling expenses apply to the remaining marketable quantity after spoilage
    sellable_qtl = quantity_qtl * (1.0 - spoilage_frac)
    future_exp_lot = future_selling_exp_per_qtl * sellable_qtl
    future_net_lot = gross_lot - storage_lot - future_exp_lot - spoilage_loss_lot
    future_net_per_qtl = future_net_lot / quantity_qtl
    inc_lot = future_net_lot - immediate_net_lot
    inc_per_qtl = future_net_per_qtl - immediate_net_per_qtl
    inc_pct = (inc_per_qtl / immediate_net_per_qtl * 100.0) if immediate_net_per_qtl > 0 else 0.0

    return ScenarioOutcome(
        scenario=scenario_name,
        gross_price_per_quintal=round(forecast_price, 2),
        gross_selling_value_lot=round(gross_lot, 2),
        storage_expenses_lot=round(storage_lot, 2),
        future_selling_expenses_lot=round(future_exp_lot, 2),
        expected_spoilage_loss_lot=round(spoilage_loss_lot, 2),
        future_net_value_lot=round(future_net_lot, 2),
        future_net_value_per_quintal=round(future_net_per_qtl, 2),
        incremental_value_lot=round(inc_lot, 2),
        incremental_value_per_quintal=round(inc_per_qtl, 2),
        incremental_pct=round(inc_pct, 2),
    )


def _best_alternative_mandi(
    mandi_comparison: MandiComparisonResult | None,
    current_market: str,
    current_net_per_qtl: float,
    min_gain_pct: float,
) -> dict[str, Any] | None:
    if mandi_comparison is None or not mandi_comparison.comparisons:
        return None
    curr_cf = normalize_market_name(current_market).casefold()
    candidates = [
        c
        for c in mandi_comparison.comparisons
        if c.market_name.casefold() != curr_cf
        and c.estimated_net_value is not None
        and c.data_reliability_status in {"fresh", "aging"}
    ]
    if not candidates:
        return None
    best = max(candidates, key=lambda c: float(c.estimated_net_value or float("-inf")))
    gain_per_qtl = float(best.estimated_net_value) - current_net_per_qtl
    gain_pct = (gain_per_qtl / current_net_per_qtl * 100.0) if current_net_per_qtl > 0 else 0.0
    if gain_per_qtl <= 0 or gain_pct < min_gain_pct:
        return None
    return {
        "market_id": best.market_id,
        "market_name": best.market_name,
        "distance_km": best.distance_km,
        "current_price": best.current_price,
        "estimated_expenses": best.estimated_expenses,
        "estimated_net_value": best.estimated_net_value,
        "net_gain_per_quintal": round(gain_per_qtl, 2),
        "net_gain_pct": round(gain_pct, 2),
        "price_update_date": best.price_update_date,
        "data_reliability_status": best.data_reliability_status,
    }


def _render_decision_messages(
    recommendation: str,
    crop: str,
    market: str,
    horizon: int,
    current_net: float | None,
    inc_val: float | None,
    downside_val: float | None,
    upside_val: float | None,
    alt_mandi: dict[str, Any] | None,
    reason_en: str,
    reason_gu: str,
    messages_cfg: dict[str, Any],
) -> tuple[str, str]:
    tmpl = messages_cfg.get("decision_templates", {}).get(recommendation, {})
    en_t = tmpl.get("en")
    gu_t = tmpl.get("gu")
    disclaimer_en = messages_cfg.get("disclaimer", {}).get("en", "")
    disclaimer_gu = messages_cfg.get("disclaimer", {}).get("gu", "")

    ctx = {
        "crop": crop,
        "market": market,
        "horizon": horizon,
        "current_net_value": current_net or 0.0,
        "incremental_value": inc_val or 0.0,
        "downside_value": downside_val or 0.0,
        "upside_value": upside_val or 0.0,
        "alt_market": alt_mandi["market_name"] if alt_mandi else "",
        "alt_net_value": alt_mandi["estimated_net_value"] if alt_mandi else 0.0,
        "alt_gain": alt_mandi["net_gain_per_quintal"] if alt_mandi else 0.0,
        "reason": reason_en,
        "reason_gu": reason_gu,
    }
    en_body = en_t.format(**ctx) if en_t else reason_en
    gu_body = gu_t.format(**ctx) if gu_t else reason_gu
    return f"{en_body} {disclaimer_en}".strip(), f"{gu_body} {disclaimer_gu}".strip()


def evaluate_farmer_decision(
    farmer: FarmerContext,
    risk_result: RiskAnalysisResult | None,
    mandi_comparison: MandiComparisonResult | None = None,
    cfg: dict[str, Any] | None = None,
    messages: dict[str, Any] | None = None,
    dataset_version: str | None = None,
) -> DecisionResult:
    """Produce a personalized farmer selling recommendation from forecast, risk, and costs."""
    resolved_cfg = cfg or load_config()
    msg_cfg = messages or load_messages()
    intel_cfg = resolved_cfg.get("intelligence", {})
    dec_cfg = intel_cfg.get("decision", {})
    crop_name = normalize_commodity_name(farmer.crop)
    market_name = normalize_market_name(farmer.current_market)
    crop_defaults = intel_cfg.get("crops", {}).get(crop_name, {})

    limitations: list[str] = [
        "Recommendations are economic decision guidance based on historical patterns, "
        "not guaranteed profit.",
        "Actual net realization depends on crop grade, moisture/shrinkage, and daily mandi fees.",
    ]

    # 1. Check required farmer & forecast inputs — never force a recommendation
    missing_fields: list[str] = []
    if farmer.harvest_quantity_quintals is None or farmer.harvest_quantity_quintals <= 0:
        missing_fields.append("positive harvest_quantity_quintals")
    if farmer.storage_available is None:
        missing_fields.append("storage_available (true/false)")
    if risk_result is None:
        missing_fields.append("valid price forecast and interval")

    if missing_fields:
        reason_en = f"Missing required inputs: {', '.join(missing_fields)}."
        reason_gu = "ચોક્કસ સલાહ માટે જરૂરી માહિતી (જથ્થો, સંગ્રહની સગવડ અથવા ભાવ અંદાજ) અધૂરી છે."
        exp_en, exp_gu = _render_decision_messages(
            "INSUFFICIENT_DATA",
            crop_name,
            market_name,
            risk_result.forecast_horizon_days if risk_result else 7,
            None,
            None,
            None,
            None,
            None,
            reason_en,
            reason_gu,
            msg_cfg,
        )
        return DecisionResult(
            recommendation="INSUFFICIENT_DATA",
            baseline_rule_action=None,
            crop=crop_name,
            current_market=market_name,
            horizon_days=risk_result.forecast_horizon_days if risk_result else 7,
            quantity_quintals=farmer.harvest_quantity_quintals,
            current_estimated_net_value=None,
            current_estimated_net_lot_value=None,
            expected_future_net_value=None,
            expected_future_net_lot_value=None,
            estimated_incremental_value=None,
            estimated_incremental_lot_value=None,
            downside_scenario=None,
            expected_scenario=None,
            upside_scenario=None,
            alternative_mandi=None,
            risk_level="high",
            forecast_reliability=risk_result.reliability if risk_result else "unreliable",
            explanation=f"{reason_en} {exp_en}".strip(),
            explanation_gu=exp_gu,
            important_limitations=limitations + [reason_en],
            model_version=risk_result.model_version if risk_result else None,
            dataset_version=dataset_version,
        )

    assert risk_result is not None
    qty = float(farmer.harvest_quantity_quintals or 0.0)
    horizon = risk_result.forecast_horizon_days

    # Baseline market signal from existing advice/rules.py (reused, not duplicated)
    advice_cfg = dict(resolved_cfg.get("advice", {}))
    base_advice = make_advice(
        price_now=risk_result.current_price,
        pred=risk_result.predicted_price,
        lo=risk_result.lower_prediction_bound,
        hi=risk_result.upper_prediction_bound,
        horizon_days=horizon,
        cfg=advice_cfg,
    )

    # Resolve farmer expenses & crop characteristics
    cost_model = TransportCostModel.from_config(resolved_cfg, vehicle_type=farmer.vehicle_type)
    if farmer.expected_selling_expenses_per_quintal is not None:
        imm_exp_per_qtl = float(farmer.expected_selling_expenses_per_quintal)
    elif farmer.transport_cost_per_quintal is not None:
        imm_exp_per_qtl = (
            float(farmer.transport_cost_per_quintal)
            + cost_model.loading_per_quintal
            + cost_model.unloading_per_quintal
            + risk_result.current_price * (cost_model.commission_pct / 100.0)
            + cost_model.other_per_quintal
        )
    elif mandi_comparison is not None:
        curr_entry = next(
            (
                c
                for c in mandi_comparison.comparisons
                if c.market_name.casefold() == market_name.casefold()
                and c.estimated_expenses is not None
            ),
            None,
        )
        if curr_entry is not None and curr_entry.estimated_expenses is not None:
            imm_exp_per_qtl = float(curr_entry.estimated_expenses)
        else:
            imm_exp_per_qtl = cost_model.estimate_expenses_per_quintal(
                distance_km=5.0,
                quantity_quintals=qty,
                modal_price_per_quintal=risk_result.current_price,
            )["total_expenses_per_quintal"]
    else:
        imm_exp_per_qtl = cost_model.estimate_expenses_per_quintal(
            distance_km=5.0,
            quantity_quintals=qty,
            modal_price_per_quintal=risk_result.current_price,
        )["total_expenses_per_quintal"]

    storage_cost_wk = (
        float(farmer.storage_cost_per_quintal_per_week)
        if farmer.storage_cost_per_quintal_per_week is not None
        else float(crop_defaults.get("storage_cost_per_quintal_per_week", 25.0))
    )
    perishability = (
        str(farmer.crop_perishability).lower()
        if farmer.crop_perishability
        else str(crop_defaults.get("perishability", "medium")).lower()
    )
    spoilage_wk = (
        float(farmer.spoilage_rate_per_week)
        if farmer.spoilage_rate_per_week is not None
        else float(crop_defaults.get("spoilage_rate_per_week", 0.02))
    )
    max_safe_days = int(crop_defaults.get("max_safe_holding_days", 30))

    imm_net_per_qtl = round(risk_result.current_price - imm_exp_per_qtl, 2)
    imm_net_lot = round(imm_net_per_qtl * qty, 2)

    downside = _compute_scenario(
        "downside",
        risk_result.lower_prediction_bound,
        qty,
        imm_net_lot,
        imm_net_per_qtl,
        horizon,
        storage_cost_wk,
        imm_exp_per_qtl,
        spoilage_wk,
    )
    expected = _compute_scenario(
        "expected",
        risk_result.predicted_price,
        qty,
        imm_net_lot,
        imm_net_per_qtl,
        horizon,
        storage_cost_wk,
        imm_exp_per_qtl,
        spoilage_wk,
    )
    upside = _compute_scenario(
        "upside",
        risk_result.upper_prediction_bound,
        qty,
        imm_net_lot,
        imm_net_per_qtl,
        horizon,
        storage_cost_wk,
        imm_exp_per_qtl,
        spoilage_wk,
    )

    better_mandi_min_pct = float(dec_cfg.get("better_mandi_min_gain_pct", 2.0))
    alt_mandi = _best_alternative_mandi(
        mandi_comparison,
        current_market=market_name,
        current_net_per_qtl=imm_net_per_qtl,
        min_gain_pct=better_mandi_min_pct,
    )

    min_net_gain_pct = float(dec_cfg.get("min_net_gain_pct", 3.0))
    max_downside_loss_pct = float(dec_cfg.get("max_downside_loss_pct", -3.0))

    storage_ok = bool(farmer.storage_available) and (
        farmer.storage_capacity_quintals is None or farmer.storage_capacity_quintals >= qty
    )
    within_wait_limit = farmer.max_waiting_days is None or horizon <= farmer.max_waiting_days
    perishability_ok = perishability != "high" and horizon <= max_safe_days

    limitations.extend(risk_result.warnings)
    if farmer.storage_capacity_quintals is not None and farmer.storage_capacity_quintals < qty:
        limitations.append(
            f"Storage capacity ({farmer.storage_capacity_quintals:.1f} qtl) is less than "
            f"harvest quantity ({qty:.1f} qtl)."
        )

    # Decision Logic
    recommendation: str
    reason_en: str
    reason_gu: str

    if alt_mandi is not None and (
        farmer.immediate_cash_required
        or not storage_ok
        or not perishability_ok
        or not within_wait_limit
        or alt_mandi["estimated_net_value"] >= expected.future_net_value_per_quintal
    ):
        recommendation = "CONSIDER_ANOTHER_MANDI"
        alt_gain = alt_mandi["net_gain_per_quintal"]
        reason_en = (
            f"{alt_mandi['market_name']} offers an estimated Rs.{alt_gain:+.0f}/qtl "
            "higher net value today after transport and mandi fees."
        )
        reason_gu = (
            f"{alt_mandi['market_name']} માં ભાડું અને ખર્ચ બાદ કર્યા પછી આજે અંદાજિત "
            f"₹{alt_gain:+.0f}/ક્વિન્ટલ વધુ ચોખ્ખો ભાવ મળી શકે છે."
        )
    elif farmer.immediate_cash_required:
        recommendation = "SELL_NOW"
        reason_en = "Immediate cash requirement leaves no flexibility to hold crop for future sale."
        reason_gu = "તાત્કાલિક રોકડ જરૂરિયાત હોવાથી પાક રોકી રાખવો યોગ્ય નથી."
    elif not storage_ok:
        recommendation = "SELL_NOW"
        reason_en = "Suitable storage is unavailable or insufficient for the full harvest quantity."
        reason_gu = "પૂરતી અને યોગ્ય સંગ્રહ સુવિધા ઉપલબ્ધ ન હોવાથી હાલમાં વેચવું હિતાવહ છે."
    elif not perishability_ok:
        recommendation = "SELL_NOW"
        reason_en = (
            f"{crop_name} has {perishability} perishability; holding for {horizon} days carries "
            "high spoilage risk."
        )
        reason_gu = (
            f"{crop_name} જલ્દી બગડી શકે તેવો પાક હોવાથી {horizon} દિવસ રાહ જોવામાં "
            "નુકસાનનું જોખમ વધુ છે."
        )
    elif not within_wait_limit:
        recommendation = "SELL_NOW"
        reason_en = (
            f"Forecast horizon ({horizon} days) exceeds your maximum waiting period "
            f"({farmer.max_waiting_days} days)."
        )
        reason_gu = f"{horizon} દિવસનો સમય તમારી મહત્તમ રાહ જોવાની મર્યાદા કરતા વધારે છે."
    elif risk_result.reliability in {"low", "unreliable"} or risk_result.is_stale:
        recommendation = "LOW_CONFIDENCE"
        reason_en = (
            "Forecast uncertainty is high or market data is stale; sell based on immediate needs."
        )
        reason_gu = "ભાવની અનિશ્ચિતતા વધુ છે અથવા બજાર માહિતી જૂની છે."
    elif (
        expected.incremental_pct >= min_net_gain_pct
        and downside.incremental_pct >= max_downside_loss_pct
        and base_advice.action == "wait"
    ):
        recommendation = "CONSIDER_WAITING"
        inc_qtl = expected.incremental_value_per_quintal
        inc_pct = expected.incremental_pct
        reason_en = (
            f"Expected future net value exceeds selling now by Rs.{inc_qtl:+.0f}/qtl "
            f"({inc_pct:+.1f}%) after storage and spoilage, with acceptable downside."
        )
        reason_gu = (
            f"સંગ્રહ અને બગાડનો ખર્ચ બાદ કરતા અંદાજિત ચોખ્ખો ફાયદો "
            f"₹{inc_qtl:+.0f}/ક્વિન્ટલ ({inc_pct:+.1f}%) છે."
        )
    elif (
        expected.incremental_value_per_quintal < 0
        or downside.incremental_pct < max_downside_loss_pct
    ):
        recommendation = "SELL_NOW"
        reason_en = (
            "Holding costs, spoilage, or downside price risk outweigh expected future gains."
        )
        reason_gu = "સંગ્રહ ખર્ચ, બગાડ અથવા ભાવ ઘટવાનું જોખમ અંદાજિત ફાયદા કરતા વધારે છે."
    else:
        recommendation = "NO_CLEAR_FINANCIAL_ADVANTAGE"
        reason_en = (
            "Net gain after storage and spoilage does not clearly justify waiting risk."
        )
        reason_gu = "સંગ્રહ અને બગાડ બાદ કરતા રાહ જોવામાં સ્પષ્ટ આર્થિક ફાયદો જણાતો નથી."

    exp_en, exp_gu = _render_decision_messages(
        recommendation=recommendation,
        crop=crop_name,
        market=market_name,
        horizon=horizon,
        current_net=imm_net_per_qtl,
        inc_val=expected.incremental_value_per_quintal,
        downside_val=downside.incremental_value_per_quintal,
        upside_val=upside.incremental_value_per_quintal,
        alt_mandi=alt_mandi,
        reason_en=reason_en,
        reason_gu=reason_gu,
        messages_cfg=msg_cfg,
    )

    return DecisionResult(
        recommendation=recommendation,
        baseline_rule_action=base_advice.action,
        crop=crop_name,
        current_market=market_name,
        horizon_days=horizon,
        quantity_quintals=qty,
        current_estimated_net_value=imm_net_per_qtl,
        current_estimated_net_lot_value=imm_net_lot,
        expected_future_net_value=expected.future_net_value_per_quintal,
        expected_future_net_lot_value=expected.future_net_value_lot,
        estimated_incremental_value=expected.incremental_value_per_quintal,
        estimated_incremental_lot_value=expected.incremental_value_lot,
        downside_scenario=downside.to_dict(),
        expected_scenario=expected.to_dict(),
        upside_scenario=upside.to_dict(),
        alternative_mandi=alt_mandi,
        risk_level=risk_result.risk_level,
        forecast_reliability=risk_result.reliability,
        explanation=exp_en,
        explanation_gu=exp_gu,
        important_limitations=limitations,
        model_version=risk_result.model_version,
        dataset_version=dataset_version,
    )
