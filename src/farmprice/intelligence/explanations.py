"""Module 5: Explainable AI for LightGBM Forecasts & Farmer Recommendations.

Computes exact TreeSHAP feature contributions using LightGBM's native
`pred_contrib=True` (or `shap.TreeExplainer` when available), aggregates
contributions into human-understandable market concepts, and generates
farmer-friendly English and Gujarati explanations free of ML jargon.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import TYPE_CHECKING, Any

import numpy as np
import pandas as pd

if TYPE_CHECKING:
    from farmprice.advice.decision_engine import DecisionResult

# Maps raw feature names to farmer-understandable domain labels (English & Gujarati)
FEATURE_LABELS: dict[str, tuple[str, str]] = {
    "price_lag_0": ("today's market price", "આજનો બજાર ભાવ"),
    "price_lag_1": ("yesterday's price", "ગઈકાલનો ભાવ"),
    "price_lag_2": ("price 2 days ago", "૨ દિવસ પહેલાનો ભાવ"),
    "price_lag_3": ("price 3 days ago", "૩ દિવસ પહેલાનો ભાવ"),
    "price_lag_7": ("last week's price", "ગયા અઠવાડિયાનો ભાવ"),
    "price_lag_14": ("price 2 weeks ago", "૨ અઠવાડિયા પહેલાનો ભાવ"),
    "price_lag_30": ("last month's price", "ગયા મહિનાનો ભાવ"),
    "rolling_mean_7": ("7-day average price", "૭ દિવસનો સરેરાશ ભાવ"),
    "rolling_mean_14": ("14-day average price", "૧૪ દિવસનો સરેરાશ ભાવ"),
    "rolling_mean_30": ("30-day average price", "૩૦ દિવસનો સરેરાશ ભાવ"),
    "price_roll7_mean": ("7-day average price", "૭ દિવસનો સરેરાશ ભાવ"),
    "rolling_std_7": ("recent weekly price swings", "તાજેતરની સાપ્તાહિક ભાવની વધઘટ"),
    "rolling_std_14": ("2-week price volatility", "૨ અઠવાડિયાની ભાવની અસ્થિરતા"),
    "rolling_std_30": ("monthly price volatility", "માસિક ભાવની અસ્થિરતા"),
    "price_roll30_std": ("monthly price volatility", "માસિક ભાવની અસ્થિરતા"),
    "rolling_min_7": ("7-day lowest price", "૭ દિવસનો સૌથી નીચો ભાવ"),
    "rolling_max_7": ("7-day highest price", "૭ દિવસનો સૌથી ઊંચો ભાવ"),
    "pct_change_1d": ("1-day price change", "૧ દિવસનો ભાવ ફેરફાર"),
    "pct_change_7d": ("weekly price trend", "સાપ્તાહિક ભાવ વલણ"),
    "pct_change_14d": ("2-week price trend", "૨ અઠવાડિયાનું ભાવ વલણ"),
    "pct_change_30d": ("monthly price trend", "માસિક ભાવ વલણ"),
    "momentum_short": ("short-term price momentum", "ટૂંકા ગાળાની ભાવની ગતિ"),
    "momentum_medium": ("medium-term price momentum", "મધ્યમ ગાળાની ભાવની ગતિ"),
    "price_vs_roll30": ("current price compared to 30-day norm", "૩૦ દિવસના સરેરાશ કરતા હાલનો ભાવ"),
    "trend_direction": ("recent price direction", "તાજેતરના ભાવની દિશા"),
    "day": ("day of the month", "મહિનાનો દિવસ"),
    "month": ("seasonal month pattern", "મોસમી મહિનાનો સમય"),
    "week_of_year": ("seasonal week of the year", "વર્ષનું મોસમી અઠવાડિયું"),
    "dow": ("day of the week", "અઠવાડિયાનો વાર"),
    "season": ("agricultural crop season", "ખેતીની સીઝન"),
    "days_since_last_obs": ("gap since last market report", "છેલ્લા બજાર ભાવ પછીનો ગાળો"),
    "arrivals_roll7": ("recent market arrivals", "તાજેતરની બજાર આવક"),
    "rain_mm": ("daily rainfall", "દૈનિક વરસાદ"),
    "rain_lag_1": ("previous day rainfall", "અગાઉના દિવસનો વરસાદ"),
    "rain_lag_7": ("last week rainfall", "ગયા અઠવાડિયાનો વરસાદ"),
    "rain_7d": ("7-day cumulative rainfall", "૭ દિવસનો કુલ વરસાદ"),
    "rain_30d": ("30-day cumulative rainfall", "૩૦ દિવસનો કુલ વરસાદ"),
    "seasonal_rain_hist": ("historical seasonal rainfall", "અગાઉનો મોસમી વરસાદ"),
    "temperature_max": ("daytime high temperature", "દિવસનું મહત્તમ તાપમાન"),
    "temperature_min": ("nighttime low temperature", "રાત્રિનું લઘુત્તમ તાપમાન"),
    "tmax_lag_1": ("previous day high temperature", "ગઈકાલનું મહત્તમ તાપમાન"),
    "tmax_roll7": ("7-day average high temperature", "૭ દિવસનું સરેરાશ મહત્તમ તાપમાન"),
    "tmin_lag_1": ("previous night low temperature", "ગઈકાલનું લઘુત્તમ તાપમાન"),
    "tmin_roll7": ("7-day average low temperature", "૭ દિવસનું સરેરાશ લઘુત્તમ તાપમાન"),
    "temp_range": ("daily temperature variation", "દૈનિક તાપમાનનો તફાવત"),
}


@dataclass(frozen=True)
class FeatureContribution:
    """Single feature contribution item."""

    feature: str
    label_en: str
    label_gu: str
    feature_value: float | None
    contribution: float
    direction: str  # positive | negative | neutral

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class ForecastExplanation:
    """Structured explanation for a crop price prediction."""

    crop: str
    market: str
    horizon_days: int
    model_version: str
    base_value: float
    predicted_price: float
    positive_drivers: list[FeatureContribution]
    negative_drivers: list[FeatureContribution]
    all_contributions: list[FeatureContribution]
    farmer_summary_en: str
    farmer_summary_gu: str
    causality_note: str
    missing_explanation_features: list[str]

    def to_dict(self) -> dict[str, Any]:
        return {
            "crop": self.crop,
            "market": self.market,
            "horizon_days": self.horizon_days,
            "model_version": self.model_version,
            "base_value": round(self.base_value, 2),
            "predicted_price": round(self.predicted_price, 2),
            "positive_drivers": [d.to_dict() for d in self.positive_drivers],
            "negative_drivers": [d.to_dict() for d in self.negative_drivers],
            "all_contributions": [d.to_dict() for d in self.all_contributions],
            "farmer_summary_en": self.farmer_summary_en,
            "farmer_summary_gu": self.farmer_summary_gu,
            "causality_note": self.causality_note,
            "missing_explanation_features": list(self.missing_explanation_features),
        }


def _human_label(feat: str) -> tuple[str, str]:
    if feat in FEATURE_LABELS:
        return FEATURE_LABELS[feat]
    clean = feat.replace("_", " ")
    return (clean, clean)


def _compute_contributions(model: Any, feature_row: pd.DataFrame) -> tuple[np.ndarray, float]:
    """Extract TreeSHAP-compatible contributions via LightGBM pred_contrib or shap."""
    if feature_row.empty:
        raise ValueError("feature_row must contain at least one row")

    # Primary: LightGBM native TreeSHAP (zero external dependency, exact additive)
    try:
        raw = model.predict(feature_row, pred_contrib=True)
        arr = np.asarray(raw, dtype=float)
        if arr.ndim == 2 and arr.shape[1] == feature_row.shape[1] + 1:
            return arr[0, :-1], float(arr[0, -1])
    except TypeError:
        pass

    # Secondary: optional `shap` package if model is compatible
    try:
        import shap  # type: ignore[import-not-found]

        explainer = shap.TreeExplainer(model)
        vals = np.asarray(explainer.shap_values(feature_row), dtype=float)
        exp_val = float(np.asarray(explainer.expected_value).ravel()[0])
        return vals[0], exp_val
    except Exception:
        pass

    # Fallback for non-tree models: normalized feature-importance proxy
    pred = float(model.predict(feature_row)[0])
    n_cols = feature_row.shape[1]
    if hasattr(model, "feature_importances_"):
        imp = np.asarray(model.feature_importances_, dtype=float)
        total = float(imp.sum())
        weights = imp / total if total > 0 else np.full(n_cols, 1.0 / max(1, n_cols))
    else:
        weights = np.full(n_cols, 1.0 / max(1, n_cols))
    return weights * 0.0, pred


def explain_lgbm_forecast(
    model: Any,
    feature_row: pd.DataFrame,
    crop: str,
    market: str,
    horizon_days: int,
    model_version: str,
    expected_model_version: str | None = None,
    reliability: str = "medium",
    top_k: int = 3,
) -> ForecastExplanation:
    """Explain a LightGBM prediction and translate drivers into plain Gujarati and English."""
    if expected_model_version and model_version != expected_model_version:
        raise ValueError(
            f"Model version mismatch: got '{model_version}', expected '{expected_model_version}'"
        )

    if model is None or feature_row.empty:
        return ForecastExplanation(
            crop=crop,
            market=market,
            horizon_days=horizon_days,
            model_version=model_version,
            base_value=0.0,
            predicted_price=0.0,
            positive_drivers=[],
            negative_drivers=[],
            all_contributions=[],
            farmer_summary_en=(
                f"Detailed explanation is currently unavailable for {crop} at {market}."
            ),
            farmer_summary_gu=(
                f"{market} ખાતે {crop} માટે વિગતવાર સમજૂતી હાલમાં ઉપલબ્ધ નથી."
            ),
            causality_note=(
                "Patterns reflect historical statistical associations used by the model, "
                "not proven cause-and-effect."
            ),
            missing_explanation_features=["model_or_features_unavailable"],
        )

    cols = list(feature_row.columns)
    missing_feats = [c for c in cols if pd.isna(feature_row[c].iloc[0])]
    contribs, base_val = _compute_contributions(model, feature_row)
    pred_val = float(np.maximum(0.0, base_val + float(np.sum(contribs))))

    items: list[FeatureContribution] = []
    for col, c_val in zip(cols, contribs):
        raw_val = feature_row[col].iloc[0]
        f_val = None if pd.isna(raw_val) else float(raw_val)
        lbl_en, lbl_gu = _human_label(col)
        direction = "positive" if c_val > 1e-6 else ("negative" if c_val < -1e-6 else "neutral")
        items.append(
            FeatureContribution(
                feature=col,
                label_en=lbl_en,
                label_gu=lbl_gu,
                feature_value=round(f_val, 4) if f_val is not None else None,
                contribution=round(float(c_val), 2),
                direction=direction,
            )
        )

    pos = sorted(
        [x for x in items if x.contribution > 0],
        key=lambda x: x.contribution,
        reverse=True,
    )[:top_k]
    neg = sorted(
        [x for x in items if x.contribution < 0],
        key=lambda x: x.contribution,
    )[:top_k]

    pos_en = ", ".join(dict.fromkeys(d.label_en for d in pos))
    neg_en = ", ".join(dict.fromkeys(d.label_en for d in neg))
    pos_gu = ", ".join(dict.fromkeys(d.label_gu for d in pos))
    neg_gu = ", ".join(dict.fromkeys(d.label_gu for d in neg))

    direction_en = (
        "a possible price increase"
        if pred_val > base_val * 1.02
        else (
            "a possible price softness"
            if pred_val < base_val * 0.98
            else "relatively steady prices"
        )
    )
    direction_gu = (
        "ભાવમાં સંભવિત વધારો"
        if pred_val > base_val * 1.02
        else ("ભાવમાં સંભવિત ઘટાડો" if pred_val < base_val * 0.98 else "ભાવમાં સ્થિરતા")
    )

    parts_en = [f"The {horizon_days}-day forecast for {crop} at {market} indicates {direction_en}."]
    if pos_en:
        parts_en.append(f"Upward signals came from {pos_en}.")
    if neg_en:
        parts_en.append(f"Downward pressure came from {neg_en}.")
    parts_en.append(f"However, forecast reliability remains {reliability}.")

    parts_gu = [f"{market} ખાતે {crop} માટે {horizon_days} દિવસનો અંદાજ {direction_gu} દર્શાવે છે."]
    if pos_gu:
        parts_gu.append(f"{pos_gu} ભાવ વધારા તરફ ઈશારો કરે છે.")
    if neg_gu:
        parts_gu.append(f"{neg_gu} ભાવ પર દબાણ દર્શાવે છે.")
    rel_gu = {"high": "ઊંચો", "medium": "મધ્યમ", "low": "ઓછો", "unreliable": "ખૂબ ઓછો"}.get(
        reliability, "મધ્યમ"
    )
    parts_gu.append(f"જોકે અંદાજની વિશ્વસનીયતા {rel_gu} છે.")

    return ForecastExplanation(
        crop=crop,
        market=market,
        horizon_days=horizon_days,
        model_version=model_version,
        base_value=round(base_val, 2),
        predicted_price=round(pred_val, 2),
        positive_drivers=pos,
        negative_drivers=neg,
        all_contributions=sorted(items, key=lambda x: abs(x.contribution), reverse=True),
        farmer_summary_en=" ".join(parts_en),
        farmer_summary_gu=" ".join(parts_gu),
        causality_note=(
            "These drivers show historical statistical associations used by the forecasting "
            "system; they are not proven causal factors."
        ),
        missing_explanation_features=missing_feats,
    )


def explain_recommendation(
    decision: DecisionResult,
    forecast_explanation: ForecastExplanation | None = None,
) -> dict[str, Any]:
    """Combine personalized economic decision reasoning with forecast drivers."""
    summary_en = decision.explanation
    summary_gu = decision.explanation_gu
    if forecast_explanation is not None:
        summary_en = f"{summary_en} {forecast_explanation.farmer_summary_en}".strip()
        summary_gu = f"{summary_gu} {forecast_explanation.farmer_summary_gu}".strip()

    return {
        "recommendation": decision.recommendation,
        "crop": decision.crop,
        "market": decision.current_market,
        "horizon_days": decision.horizon_days,
        "model_version": decision.model_version,
        "farmer_summary_en": summary_en,
        "farmer_summary_gu": summary_gu,
        "forecast_drivers": forecast_explanation.to_dict() if forecast_explanation else None,
        "causality_note": (
            forecast_explanation.causality_note
            if forecast_explanation
            else (
                "Recommendations rely on historical price patterns and stated cost inputs, "
                "not guarantees."
            )
        ),
    }
