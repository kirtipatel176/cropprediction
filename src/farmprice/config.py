"""Configuration loader for FarmPrice Advisor."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

import yaml

DEFAULT_CONFIG_PATH = Path("config/config.yaml")
DEFAULT_MESSAGES_PATH = Path("config/messages_gu.yaml")


def load_config(path: Path | str | None = None) -> dict[str, Any]:
    """Load YAML configuration from the given path or FARMPRICE_CONFIG env var."""
    resolved = Path(path or os.getenv("FARMPRICE_CONFIG", DEFAULT_CONFIG_PATH))
    if not resolved.exists():
        raise FileNotFoundError(f"Config file not found: {resolved}")
    with resolved.open("r", encoding="utf-8") as fh:
        data = yaml.safe_load(fh)
    if not isinstance(data, dict):
        raise ValueError(f"Config at {resolved} must be a mapping")
    return data


def load_messages(path: Path | str | None = None) -> dict[str, Any]:
    """Load localized message templates from YAML."""
    resolved = Path(path or os.getenv("FARMPRICE_MESSAGES", DEFAULT_MESSAGES_PATH))
    if not resolved.exists():
        raise FileNotFoundError(f"Messages file not found: {resolved}")
    with resolved.open("r", encoding="utf-8") as fh:
        data = yaml.safe_load(fh)
    if not isinstance(data, dict):
        raise ValueError(f"Messages file at {resolved} must be a mapping")
    return data
