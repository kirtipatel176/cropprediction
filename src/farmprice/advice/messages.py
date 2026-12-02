"""Render advice records into localized farmer messages."""

from __future__ import annotations

from typing import Any

from farmprice.config import load_messages


def render_message(
    row: dict[str, Any],
    lang: str = "gu",
    messages: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Render an advice dictionary into a localized message with disclaimer."""
    msg_cfg = messages or load_messages()
    templates = msg_cfg.get("templates", {})
    disclaimers = msg_cfg.get("disclaimer", {})

    action = str(row["action"])
    confidence = str(row["confidence"])
    expected_change = float(row["expected_change_pct"])

    action_templates = templates.get(action, {})
    conf_templates = action_templates.get(confidence) or next(iter(action_templates.values()), {})
    template = conf_templates.get(lang) or conf_templates.get("en")

    if not template:
        body = (
            f"{row.get('crop', '')} at {row.get('market', '')}: "
            f"{action} ({expected_change:+.1f}%, confidence={confidence})."
        )
    else:
        body = template.format(
            crop=row.get("crop", ""),
            market=row.get("market", ""),
            data_date=row.get("data_date", ""),
            horizon=row.get("horizon", ""),
            expected_change_pct=expected_change,
            abs_change_pct=abs(expected_change),
        )

    disclaimer = disclaimers.get(lang) or disclaimers.get("en", "")
    full_text = f"{body}\n{disclaimer}".strip()

    return {
        "crop": row.get("crop"),
        "market": row.get("market"),
        "horizon": row.get("horizon"),
        "action": action,
        "confidence": confidence,
        "expected_change_pct": expected_change,
        "data_date": row.get("data_date"),
        "message": full_text,
    }
