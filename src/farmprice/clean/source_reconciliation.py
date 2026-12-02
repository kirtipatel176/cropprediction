"""Duplicate detection and multi-source reconciliation with provenance preservation."""

from __future__ import annotations

from typing import Any

import pandas as pd

IDENTITY_COLS: list[str] = [
    "arrival_date",
    "state_name",
    "district_name",
    "market_name",
    "commodity_name",
    "variety_name",
    "grade_name",
]

# Lower rank = higher precedence when reconciling confirmed source conflicts.
DEFAULT_SOURCE_PRECEDENCE: dict[str, int] = {
    "data_gov_snapshot": 1,
    "official_agmarknet": 1,
    "existing_hf_gujarat": 2,
    "kaggle_mandi": 3,
}


def reconcile_sources(
    df: pd.DataFrame,
    source_precedence: dict[str, int] | None = None,
) -> tuple[pd.DataFrame, dict[str, pd.DataFrame | dict[str, Any]]]:
    """Reconcile observations across sources without silently dropping conflicts.

    Returns (reconciled_df, reports_dict) where reports_dict contains:
    - 'exact_duplicates': rows with identical identity and identical prices
    - 'conflicts': all source versions of observations with conflicting prices
    - 'source_overlap': counts of shared identities by source pair
    - 'unresolved_identity': rows missing any required identity component
    - 'source_precedence': precedence policy and resolution counts
    - 'summary': aggregate counts
    """
    precedence = source_precedence or DEFAULT_SOURCE_PRECEDENCE
    if df.empty:
        empty_reports: dict[str, pd.DataFrame | dict[str, Any]] = {
            "exact_duplicates": df.copy(),
            "conflicts": df.copy(),
            "source_overlap": pd.DataFrame(columns=["source_set", "identity_count"]),
            "unresolved_identity": df.copy(),
            "source_precedence": pd.DataFrame(
                columns=["source_name", "precedence_rank", "selected_rows"]
            ),
            "summary": {
                "input_rows": 0,
                "unresolved_identity_rows": 0,
                "unique_identities": 0,
                "exact_duplicate_rows": 0,
                "conflicting_identities": 0,
                "conflicting_rows": 0,
                "reconciled_rows": 0,
            },
        }
        return df.copy(), empty_reports

    work = df.copy()
    for col in IDENTITY_COLS:
        if col not in work.columns:
            work[col] = ""
        work[col] = work[col].fillna("").astype(str).str.strip()

    # Identify unresolved identities (missing date, state, market, or commodity)
    required_id_cols = ["arrival_date", "state_name", "market_name", "commodity_name"]
    unresolved_mask = pd.Series(False, index=work.index)
    for col in required_id_cols:
        unresolved_mask = unresolved_mask | (work[col] == "")

    unresolved_df = work.loc[unresolved_mask].copy()
    resolved = work.loc[~unresolved_mask].copy()

    if resolved.empty:
        return resolved, {
            "exact_duplicates": resolved.copy(),
            "conflicts": resolved.copy(),
            "source_overlap": pd.DataFrame(columns=["source_set", "identity_count"]),
            "unresolved_identity": unresolved_df,
            "source_precedence": pd.DataFrame(
                columns=["source_name", "precedence_rank", "selected_rows"]
            ),
            "summary": {
                "input_rows": int(len(work)),
                "unresolved_identity_rows": int(len(unresolved_df)),
                "unique_identities": 0,
                "exact_duplicate_rows": 0,
                "conflicting_identities": 0,
                "conflicting_rows": 0,
                "reconciled_rows": 0,
            },
        }

    resolved["_prec_rank"] = (
        resolved["source_name"].map(lambda s: precedence.get(str(s), 99)).astype(int)
    )
    resolved["_id_key"] = list(zip(*(resolved[c] for c in IDENTITY_COLS)))

    # Sort by identity, precedence rank (best first), and source_updated_at desc
    sort_cols = ["_id_key", "_prec_rank"]
    if "source_updated_at" in resolved.columns:
        resolved["_upd"] = resolved["source_updated_at"].fillna("").astype(str)
        sort_cols.append("_upd")
    resolved = resolved.sort_values(
        sort_cols, ascending=[True, True] + [False] * (len(sort_cols) - 2)
    )

    # Exact duplicates: same identity + same (min_price, max_price, modal_price)
    price_key_cols = ["_id_key", "min_price", "max_price", "modal_price"]
    exact_dup_mask = resolved.duplicated(subset=price_key_cols, keep="first")
    exact_duplicates_df = resolved.loc[exact_dup_mask].drop(
        columns=["_prec_rank", "_id_key", "_upd"], errors="ignore"
    )

    deduped = resolved.loc[~exact_dup_mask].copy()

    # Detect conflicts: identities with >1 remaining distinct price row
    id_counts = deduped.groupby("_id_key", sort=False)["_id_key"].transform("count")
    conflict_mask = id_counts > 1
    conflicts_df = deduped.loc[conflict_mask].drop(
        columns=["_prec_rank", "_id_key", "_upd"], errors="ignore"
    )

    # Source overlap report across all resolved records
    overlap_series = resolved.groupby("_id_key", sort=False)["source_name"].apply(
        lambda s: "|".join(sorted(set(s.astype(str))))
    )
    overlap_df = (
        overlap_series.value_counts()
        .rename_axis("source_set")
        .reset_index(name="identity_count")
    )

    # Select winning row per identity by precedence, recording resolution metadata
    conflict_sources_map = (
        deduped.loc[conflict_mask]
        .groupby("_id_key", sort=False)["source_name"]
        .apply(lambda s: "|".join(sorted(set(s.astype(str)))))
        .to_dict()
    )

    winners = deduped.drop_duplicates(subset=["_id_key"], keep="first").copy()
    winners["conflict_flag"] = winners["_id_key"].isin(conflict_sources_map)
    winners["conflict_sources"] = winners["_id_key"].map(
        lambda k: conflict_sources_map.get(k, "")
    )
    winners["resolution_decision"] = [
        f"selected_{src}_by_precedence" if is_conf else "unique_or_exact_match"
        for src, is_conf in zip(winners["source_name"], winners["conflict_flag"])
    ]

    winners = winners.drop(columns=["_prec_rank", "_id_key", "_upd"], errors="ignore").reset_index(
        drop=True
    )

    prec_counts = winners["source_name"].value_counts().to_dict()
    prec_report = pd.DataFrame(
        [
            {
                "source_name": src,
                "precedence_rank": precedence.get(src, 99),
                "selected_rows": int(cnt),
            }
            for src, cnt in sorted(prec_counts.items(), key=lambda kv: precedence.get(kv[0], 99))
        ]
    )

    summary = {
        "input_rows": int(len(work)),
        "unresolved_identity_rows": int(len(unresolved_df)),
        "unique_identities": int(len(winners)),
        "exact_duplicate_rows": int(len(exact_duplicates_df)),
        "conflicting_identities": int(len(conflict_sources_map)),
        "conflicting_rows": int(len(conflicts_df)),
        "reconciled_rows": int(len(winners)),
    }

    return winners, {
        "exact_duplicates": exact_duplicates_df,
        "conflicts": conflicts_df,
        "source_overlap": overlap_df,
        "unresolved_identity": unresolved_df,
        "source_precedence": prec_report,
        "summary": summary,
    }
