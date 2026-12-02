"""Agricultural Market Intelligence modules for FarmPrice Advisor (Phase 4)."""

from __future__ import annotations

from farmprice.intelligence.alerts import (
    AlertDispatcher,
    AlertPreferences,
    AlertRecord,
    evaluate_alerts,
)
from farmprice.intelligence.anomaly_detection import (
    AnomalyRecord,
    detect_market_anomalies,
    detect_price_anomalies,
)
from farmprice.intelligence.explanations import (
    ForecastExplanation,
    explain_lgbm_forecast,
    explain_recommendation,
)
from farmprice.intelligence.mandi_comparison import (
    MandiComparisonResult,
    TransportCostModel,
    compare_nearby_mandis,
    haversine_km,
)
from farmprice.intelligence.market_trends import (
    analyze_market_trends,
)
from farmprice.intelligence.risk_analysis import (
    RiskAnalysisResult,
    analyze_forecast_risk,
)

__all__ = [
    "AlertDispatcher",
    "AlertPreferences",
    "AlertRecord",
    "AnomalyRecord",
    "ForecastExplanation",
    "MandiComparisonResult",
    "RiskAnalysisResult",
    "TransportCostModel",
    "analyze_forecast_risk",
    "analyze_market_trends",
    "compare_nearby_mandis",
    "detect_market_anomalies",
    "detect_price_anomalies",
    "evaluate_alerts",
    "explain_lgbm_forecast",
    "explain_recommendation",
    "haversine_km",
]
