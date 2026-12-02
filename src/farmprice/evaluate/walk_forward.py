"""Walk-forward validation with explicit horizon gap to prevent target leakage."""

from __future__ import annotations

from collections.abc import Callable, Sequence
from typing import Any

import pandas as pd


def walk_forward(
    df: pd.DataFrame,
    feature_cols: Sequence[str],
    target_col: str,
    model_factory: Callable[[], Any],
    horizon: int,
    initial_train: int = 730,
    test_window: int = 30,
    step: int = 30,
) -> pd.DataFrame:
    """Evaluate a model with expanding-window walk-forward validation.

    Leaves a gap of `horizon` rows between the end of training and the start
    of test so training targets (t + horizon) never reach into the test period.
    """
    if horizon < 0:
        raise ValueError("horizon must be non-negative")
    if initial_train <= horizon:
        raise ValueError("initial_train must be greater than horizon")
    if test_window <= 0 or step <= 0:
        raise ValueError("test_window and step must be positive")

    clean_df = df.dropna(subset=list(feature_cols) + [target_col])
    parts: list[pd.DataFrame] = []
    start = initial_train

    while start + test_window <= len(clean_df):
        train_end = start - horizon
        train = clean_df.iloc[:train_end]
        test = clean_df.iloc[start : start + test_window]

        model = model_factory()
        model.fit(train[list(feature_cols)], train[target_col])

        parts.append(
            pd.DataFrame(
                {
                    "fold_start": test.index[0],
                    "date": test.index,
                    "price_now": test["price_lag_0"].values,
                    "y_true": test[target_col].values,
                    "y_pred": model.predict(test[list(feature_cols)]),
                }
            )
        )
        start += step

    if not parts:
        return pd.DataFrame(columns=["fold_start", "date", "price_now", "y_true", "y_pred"])
    return pd.concat(parts, ignore_index=True)
