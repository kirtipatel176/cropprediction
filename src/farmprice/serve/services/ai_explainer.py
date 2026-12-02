"""Gemini AI market data explainer with deterministic data-grounded fallback."""

from __future__ import annotations

import json
import logging
import os
from typing import Any, Optional

import requests

logger = logging.getLogger(__name__)

_DEFAULT_MODEL = "gemini-3.5-flash-lite"
_GEMINI_URL_TEMPLATE = (
    "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
)


def _deterministic_summary(context: dict[str, Any], lang: str = "en") -> str:
    crop = context.get("crop", "Crop")
    location = context.get("location", "India")
    unit = context.get("display_unit", "INR/quintal")
    latest_price = context.get("latest_modal_price")
    latest_date = context.get("latest_date")
    min_price = context.get("min_price")
    max_price = context.get("max_price")
    change_pct = context.get("price_change_pct")
    fc_price = context.get("forecast_predicted_price")
    fc_low = context.get("forecast_lower_bound")
    fc_high = context.get("forecast_upper_bound")
    freshness = context.get("freshness_status", "unknown")

    if latest_price is None:
        if lang == "gu":
            return (
                f"{location} માં {crop} માટે તાજેતરના બજાર ભાવ ઉપલબ્ધ નથી. "
                "કૃપા કરીને અન્ય મંડી અથવા તારીખની રેન્જ પસંદ કરો."
            )
        if lang == "hi":
            return (
                f"{location} में {crop} के लिए हाल के बाजार भाव उपलब्ध नहीं हैं। "
                "कृपया कोई अन्य मंडी या दिनांक सीमा चुनें।"
            )
        return (
            f"No recent observed prices were found for {crop} in {location}. "
            "Try selecting a broader district/state or a different date range."
        )

    change_txt = ""
    if change_pct is not None:
        direction = "up" if change_pct > 0 else ("down" if change_pct < 0 else "flat")
        if lang == "gu":
            dir_gu = "વધારો" if change_pct > 0 else ("ઘટાડો" if change_pct < 0 else "સ્થિર")
            change_txt = f" અગાઉના ભાવની સરખામણીમાં {abs(change_pct):.1f}% {dir_gu} નોંધાયો છે."
        elif lang == "hi":
            dir_hi = "बढ़ोतरी" if change_pct > 0 else ("गिरावट" if change_pct < 0 else "स्थिर")
            change_txt = f" पिछले भाव की तुलना में {abs(change_pct):.1f}% {dir_hi} दर्ज की गई है।"
        else:
            change_txt = (
                f" That is {direction} {abs(change_pct):.1f}% "
                "compared to the previous observation."
            )

    fc_txt = ""
    if fc_price is not None:
        if lang == "gu":
            fc_txt = (
                f" ૭-દિવસનો અંદાજિત ભાવ ₹{fc_price:,.2f} {unit} છે "
                f"(રેન્જ: ₹{fc_low:,.2f} – ₹{fc_high:,.2f})."
            )
        elif lang == "hi":
            fc_txt = (
                f" 7-दिन का अनुमानित भाव ₹{fc_price:,.2f} {unit} है "
                f"(सीमा: ₹{fc_low:,.2f} – ₹{fc_high:,.2f})।"
            )
        else:
            fc_txt = (
                f" The 7-day forecast midpoint is ₹{fc_price:,.2f} {unit} "
                f"(interval: ₹{fc_low:,.2f} – ₹{fc_high:,.2f})."
            )

    if lang == "gu":
        return (
            f"{location} માં {crop} નો તાજેતરનો મોડલ ભાવ ({latest_date}, સ્થિતિ: {freshness}) "
            f"₹{latest_price:,.2f} {unit} છે (ન્યૂનતમ ₹{min_price:,.2f} – મહત્તમ ₹{max_price:,.2f})."
            f"{change_txt}{fc_txt}"
        )
    if lang == "hi":
        return (
            f"{location} में {crop} का नवीनतम मॉडल भाव ({latest_date}, स्थिति: {freshness}) "
            f"₹{latest_price:,.2f} {unit} है (न्यूनतम ₹{min_price:,.2f} – अधिकतम ₹{max_price:,.2f})।"
            f"{change_txt}{fc_txt}"
        )
    return (
        f"In {location}, the latest observed modal price for {crop} (as of {latest_date}, "
        f"freshness: {freshness}) is ₹{latest_price:,.2f} {unit} "
        f"(range ₹{min_price:,.2f}–₹{max_price:,.2f}).{change_txt}{fc_txt}"
    )


def generate_ai_market_explanation(
    context: dict[str, Any],
    lang: str = "en",
    question: Optional[str] = None,
) -> dict[str, Any]:
    """Generate a plain-language explanation of real market data using Gemini or fallback."""
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    lang_name = {"gu": "Gujarati", "hi": "Hindi", "en": "English"}.get(lang, "English")

    if not api_key:
        return {
            "provider": "deterministic_data_summary",
            "model": "grounded-rule-explainer",
            "explanation": _deterministic_summary(context, lang=lang),
            "grounded_data": context,
        }

    system_instruction = (
        "You are FarmPrice Advisor's agricultural market analyst. "
        f"Explain the provided JSON market data clearly and concisely in {lang_name} "
        "so a farmer can understand it in 3-4 short sentences. "
        "STRICT RULE: Only cite numbers, dates, units, and locations present in the JSON. "
        "Never invent prices, dates, or forecasts. If forecast fields are null, state that "
        "only historical/observed prices are available for this crop/market."
    )
    user_prompt = f"Market Data JSON:\n{json.dumps(context, ensure_ascii=False, indent=2)}"
    if question:
        user_prompt += f"\n\nFarmer Question: {question}"

    model_name = os.getenv("GEMINI_MODEL", _DEFAULT_MODEL).strip() or _DEFAULT_MODEL
    endpoint = _GEMINI_URL_TEMPLATE.format(model=model_name)

    try:
        resp = requests.post(
            endpoint,
            headers={"x-goog-api-key": api_key, "Content-Type": "application/json"},
            json={
                "system_instruction": {"parts": [{"text": system_instruction}]},
                "contents": [{"role": "user", "parts": [{"text": user_prompt}]}],
                "generationConfig": {"temperature": 0.2, "maxOutputTokens": 300},
            },
            timeout=12,
        )
        resp.raise_for_status()
        data = resp.json()
        text = (
            data.get("candidates", [{}])[0]
            .get("content", {})
            .get("parts", [{}])[0]
            .get("text", "")
            .strip()
        )
        if text:
            return {
                "provider": "gemini",
                "model": model_name,
                "explanation": text,
                "grounded_data": context,
            }
    except Exception as exc:
        logger.warning("Gemini API call failed (%s), using deterministic fallback", type(exc).__name__)

    return {
        "provider": "deterministic_data_summary",
        "model": "grounded-rule-explainer",
        "explanation": _deterministic_summary(context, lang=lang),
        "grounded_data": context,
    }
