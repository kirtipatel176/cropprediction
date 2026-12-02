"""Nationwide master-data builder using DuckDB over the complete Kaggle archive.

Builds complete Commodity Master, Geographical Master (LGD 28 States + 8 UTs + Districts),
Market Master, Source File Inventory, and Forecast Eligibility assessments without
any hardcoded crop or state filtering. Preserves the Gujarat 8-market pilot baseline.
"""

from __future__ import annotations

import json
import logging
import re
from pathlib import Path
from typing import Any

import duckdb
import pandas as pd

from farmprice.clean.geography import (
    ADDITIONAL_LGD_DISTRICTS,
    LGD_STATES_AND_UTS,
    make_district_code,
    resolve_lgd_state,
)
from farmprice.clean.markets import (
    build_market_registry,
    make_market_id,
    normalize_commodity_name,
    normalize_district_name,
    normalize_market_name,
)

logger = logging.getLogger(__name__)

# Category heuristics for agricultural commodities; unknown items remain "Unclassified"
_CATEGORY_KEYWORDS: list[tuple[str, tuple[str, ...]]] = [
    (
        "Vegetables",
        (
            "onion", "potato", "tomato", "brinjal", "cabbage", "cauliflower", "bhindi",
            "ladies finger", "carrot", "radish", "spinach", "gourd", "pumpkin", "cucumber",
            "peas", "beans", "capsicum", "chilly", "chilli", "garlic", "ginger", "turnip",
            "beetroot", "knol-khol", "tinda", "parval", "point", "drumstick", "yam",
            "colocasia", "squash", "lettuce", "amaranthus", "methi", "coriander(leaves)",
            "ridgeguard", "bottle gourd", "bitter gourd", "snake gourd", "ashgourd",
            "sweet potato", "tapioca", "elephant yam",
        ),
    ),
    (
        "Fruits",
        (
            "apple", "banana", "mango", "orange", "grapes", "papaya", "guava", "pomegranate",
            "watermelon", "muskmelon", "pineapple", "lemon", "lime", "mosambi", "kinnow",
            "sapota", "chikoos", "litchi", "pear", "peach", "plum", "plum", "cherry",
            "strawberry", "fig", "jackfruit", "custard apple", "amla", "ber", "jamun",
            "tender coconut", "coconut", "dates", "karbuja", "kiwi",
        ),
    ),
    (
        "Cereals & Grains",
        (
            "wheat", "rice", "paddy", "maize", "bajra", "jowar", "ragi", "barley", "oats",
            "sorghum", "millet", "kodra", "ragi", "foxtail", "quinoa",
        ),
    ),
    (
        "Pulses",
        (
            "gram", "arhar", "tur", "moong", "urad", "masoor", "lentil", "kabuli", "chana",
            "cowpea", "lobia", "moth", "kulthi", "horse gram", "matki", "rajma", "peas(dry)",
        ),
    ),
    (
        "Oilseeds",
        (
            "groundnut", "mustard", "soyabean", "soybean", "sunflower", "sesamum", "sesame",
            "til", "castor", "linseed", "safflower", "niger", "rapeseed", "toria", "copra",
            "mahua", "neem seed",
        ),
    ),
    (
        "Spices & Condiments",
        (
            "turmeric", "cumin", "jeera", "coriander", "fenugreek", "fennel", "ajwain",
            "cardamom", "pepper", "clove", "cinnamon", "nutmeg", "mace", "bay leaf",
            "tamarind", "dry chillies", "red chillies", "garlic", "ginger(dry)", "asafoetida",
            "mustard", "sompu",
        ),
    ),
    (
        "Fibres & Cash Crops",
        (
            "cotton", "jute", "sugarcane", "tobacco", "hemp", "mesta", "kapas",
        ),
    ),
    (
        "Plantation & Beverages",
        (
            "tea", "coffee", "arecanut", "betelnut", "cashewnut", "cashew", "rubber", "cocoa",
            "betel leaves",
        ),
    ),
    (
        "Flowers",
        (
            "rose", "marigold", "jasmine", "chrysanthemum", "tuberose", "gladiolus", "gerbera",
            "carnation", "orchid", "lotus", "flowers",
        ),
    ),
    (
        "Livestock & Animal Products",
        (
            "milk", "ghee", "butter", "egg", "fish", "poultry", "goat", "sheep", "cattle",
            "buffalo", "ox", "cow", "bull", "calf", "wool", "honey", "meat", "pork",
        ),
    ),
    (
        "Dry Fruits & Nuts",
        (
            "almond", "walnut", "pistachio", "raisin", "kismis", "apricot", "makhana",
        ),
    ),
    (
        "Forest & Fodder",
        (
            "bamboo", "firewood", "timber", "teak", "fodder", "grass", "lac", "gum", "mahua",
            "myrobalan", "tendu",
        ),
    ),
]


def classify_commodity(name: str) -> str:
    """Assign an agricultural category to a commodity without discarding unknowns."""
    lower = name.strip().lower()
    for category, keywords in _CATEGORY_KEYWORDS:
        if any(kw in lower for kw in keywords):
            return category
    return "Unclassified"


def _slugify(val: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", str(val).strip().lower()).strip("_") or "unknown"


def build_all_nationwide_masters(
    cfg: dict[str, Any],
    nationwide_glob: str = "data/processed/nationwide_mandi/**/*.parquet",
    manifest_path: Path = Path("data/raw/kaggle_mandi/download_manifest.json"),
    ref_dir: Path = Path("data/reference"),
    reports_dir: Path = Path("data/reports"),
) -> dict[str, Any]:
    """Discover and aggregate complete nationwide masters from the Parquet archive."""
    ref_dir.mkdir(parents=True, exist_ok=True)
    reports_dir.mkdir(parents=True, exist_ok=True)

    con = duckdb.connect()
    con.execute("SET memory_limit='2GB'")

    logger.info("Aggregating nationwide commodity master via DuckDB...")
    cmdt_df = con.execute(
        f"""
        SELECT
            TRIM(commodity_name) AS original_name,
            MIN(commodity_code) AS source_commodity_code,
            COUNT(*) AS total_records,
            COUNT(*) FILTER (WHERE validation_status = 'valid') AS valid_records,
            COUNT(*) FILTER (WHERE validation_status = 'invalid') AS invalid_records,
            COUNT(*) FILTER (WHERE validation_status = 'suspicious_bounds') AS suspicious_records,
            MIN(arrival_date) AS first_date,
            MAX(arrival_date) AS last_date,
            COUNT(DISTINCT arrival_date) AS distinct_dates,
            COUNT(DISTINCT state_name) AS state_count,
            COUNT(DISTINCT district_name) AS district_count,
            COUNT(DISTINCT market_name) AS market_count,
            LIST(DISTINCT variety_name) FILTER (WHERE variety_name IS NOT NULL AND variety_name != '') AS varieties,
            LIST(DISTINCT grade_name) FILTER (WHERE grade_name IS NOT NULL AND grade_name != '') AS grades,
            LIST(DISTINCT state_name) AS states
        FROM read_parquet('{nationwide_glob}', hive_partitioning=true)
        WHERE commodity_name IS NOT NULL AND TRIM(commodity_name) != ''
        GROUP BY TRIM(commodity_name)
        ORDER BY total_records DESC
        """
    ).df()

    pilot_crops_set = {normalize_commodity_name(c["name"]).casefold() for c in cfg.get("crops", [])}
    commodity_rows: list[dict[str, Any]] = []
    seen_slugs: set[str] = set()
    for idx, row in cmdt_df.iterrows():
        orig = str(row["original_name"])
        canonical = normalize_commodity_name(orig)
        base_slug = _slugify(orig)
        slug = base_slug
        if slug in seen_slugs:
            slug = f"{base_slug}_{idx + 1}"
        seen_slugs.add(slug)
        total_rec = int(row["total_records"])
        valid_rec = int(row["valid_records"])
        distinct_d = int(row["distinct_dates"])
        mkt_cnt = int(row["market_count"])
        category = classify_commodity(orig)

        if category == "Unclassified" and total_rec < 100:
            quality_status = "unclassified"
        elif valid_rec / max(total_rec, 1) >= 0.95 and distinct_d >= 365:
            quality_status = "verified"
        elif distinct_d >= 30:
            quality_status = "partial"
        else:
            quality_status = "sparse"

        # Forecast eligibility: at least 180 distinct reporting dates & 1000+ valid records
        forecast_eligible = bool(valid_rec >= 1000 and distinct_d >= 180)
        elig_reason = (
            f"Eligible ({valid_rec:,} valid records across {distinct_d:,} dates)"
            if forecast_eligible
            else f"Insufficient history ({valid_rec:,} valid records, {distinct_d} dates; min 1,000 records & 180 dates)"
        )

        # Resolve LGD state names
        raw_states = list(row["states"]) if row["states"] is not None else []
        raw_varieties = list(row["varieties"]) if row["varieties"] is not None else []
        raw_grades = list(row["grades"]) if row["grades"] is not None else []
        resolved_states = sorted({resolve_lgd_state(s)["name"] for s in raw_states if s})

        commodity_rows.append(
            {
                "id": slug,
                "numeric_id": idx + 1,
                "original_name": orig,
                "canonical_name": canonical,
                "source_commodity_code": (
                    int(row["source_commodity_code"])
                    if pd.notna(row["source_commodity_code"])
                    else None
                ),
                "category": category,
                "alias_names": json.dumps(sorted({orig, canonical})),
                "varieties": json.dumps(sorted({str(v) for v in raw_varieties})[:200]),
                "grades": json.dumps(sorted({str(g) for g in raw_grades})),
                "total_records": total_rec,
                "valid_records": valid_rec,
                "invalid_records": int(row["invalid_records"]),
                "suspicious_records": int(row["suspicious_records"]),
                "first_date": str(row["first_date"])[:10] if pd.notna(row["first_date"]) else None,
                "last_date": str(row["last_date"])[:10] if pd.notna(row["last_date"]) else None,
                "distinct_dates": distinct_d,
                "state_count": len(resolved_states),
                "district_count": int(row["district_count"]),
                "market_count": mkt_cnt,
                "available_states": json.dumps(resolved_states),
                "data_quality_status": quality_status,
                "forecast_eligible": forecast_eligible,
                "forecast_eligibility_reason": elig_reason,
                "is_pilot_crop": canonical.casefold() in pilot_crops_set or orig.casefold() in pilot_crops_set,
            }
        )

    commodity_master_df = pd.DataFrame(commodity_rows)
    commodity_master_df.to_csv(ref_dir / "commodity_master.csv", index=False)

    logger.info("Aggregating nationwide state and district coverage via DuckDB...")
    raw_dist_df = con.execute(
        f"""
        SELECT
            TRIM(state_name) AS raw_state,
            TRIM(district_name) AS raw_district,
            COUNT(*) AS record_count,
            COUNT(DISTINCT market_name) AS market_count,
            COUNT(DISTINCT commodity_name) AS commodity_count,
            MIN(arrival_date) AS first_date,
            MAX(arrival_date) AS last_date
        FROM read_parquet('{nationwide_glob}', hive_partitioning=true)
        WHERE state_name IS NOT NULL AND district_name IS NOT NULL
        GROUP BY TRIM(state_name), TRIM(district_name)
        """
    ).df()

    # Merge Kaggle districts into canonical LGD states + districts
    dist_agg: dict[tuple[str, str], dict[str, Any]] = {}
    for _, r in raw_dist_df.iterrows():
        lgd_st = resolve_lgd_state(r["raw_state"])
        st_name = lgd_st["name"]
        st_code = lgd_st["lgd_code"]
        dist_name = normalize_district_name(r["raw_district"])
        key = (st_name, dist_name.casefold())
        rec = dist_agg.get(key)
        f_d = str(r["first_date"])[:10] if pd.notna(r["first_date"]) else None
        l_d = str(r["last_date"])[:10] if pd.notna(r["last_date"]) else None
        if rec is None:
            dist_agg[key] = {
                "state_name": st_name,
                "state_lgd_code": st_code,
                "district_name": dist_name,
                "district_lgd_code": make_district_code(st_code, dist_name),
                "kaggle_district_names": {str(r["raw_district"])},
                "has_price_data": True,
                "record_count": int(r["record_count"]),
                "market_count": int(r["market_count"]),
                "commodity_count": int(r["commodity_count"]),
                "first_date": f_d,
                "last_date": l_d,
            }
        else:
            rec["kaggle_district_names"].add(str(r["raw_district"]))
            rec["record_count"] += int(r["record_count"])
            rec["market_count"] += int(r["market_count"])
            rec["commodity_count"] = max(rec["commodity_count"], int(r["commodity_count"]))
            if f_d and (not rec["first_date"] or f_d < rec["first_date"]):
                rec["first_date"] = f_d
            if l_d and (not rec["last_date"] or l_d > rec["last_date"]):
                rec["last_date"] = l_d

    # Add LGD districts that have zero price records
    for extra in ADDITIONAL_LGD_DISTRICTS:
        lgd_st = resolve_lgd_state(extra["state_name"])
        key = (lgd_st["name"], extra["district_name"].casefold())
        if key not in dist_agg:
            dist_agg[key] = {
                "state_name": lgd_st["name"],
                "state_lgd_code": lgd_st["lgd_code"],
                "district_name": extra["district_name"],
                "district_lgd_code": make_district_code(lgd_st["lgd_code"], extra["district_name"]),
                "kaggle_district_names": set(),
                "has_price_data": False,
                "record_count": 0,
                "market_count": 0,
                "commodity_count": 0,
                "first_date": None,
                "last_date": None,
            }

    districts_rows = []
    for rec in sorted(dist_agg.values(), key=lambda x: (x["state_name"], x["district_name"])):
        rec_out = dict(rec)
        rec_out["kaggle_district_names"] = json.dumps(sorted(rec["kaggle_district_names"]))
        districts_rows.append(rec_out)
    districts_df = pd.DataFrame(districts_rows)
    districts_df.to_csv(ref_dir / "lgd_districts.csv", index=False)

    # State-level rollup across all 36 LGD States & UTs
    raw_state_stats = con.execute(
        f"""
        SELECT
            TRIM(state_name) AS raw_state,
            COUNT(*) AS record_count,
            COUNT(DISTINCT market_name) AS market_count,
            COUNT(DISTINCT commodity_name) AS commodity_count,
            MIN(arrival_date) AS first_date,
            MAX(arrival_date) AS last_date
        FROM read_parquet('{nationwide_glob}', hive_partitioning=true)
        WHERE state_name IS NOT NULL
        GROUP BY TRIM(state_name)
        """
    ).df()

    state_rollup: dict[str, dict[str, Any]] = {}
    for st in LGD_STATES_AND_UTS:
        state_rollup[st["name"]] = {
            "lgd_code": st["lgd_code"],
            "name": st["name"],
            "type": st["type"],
            "iso_code": st["iso_code"],
            "kaggle_aliases": set(),
            "has_price_data": False,
            "district_count": 0,
            "price_district_count": 0,
            "market_count": 0,
            "commodity_count": 0,
            "record_count": 0,
            "first_date": None,
            "last_date": None,
        }

    for _, r in raw_state_stats.iterrows():
        lgd_st = resolve_lgd_state(r["raw_state"])
        entry = state_rollup.get(lgd_st["name"])
        if entry is None:
            continue
        entry["kaggle_aliases"].add(str(r["raw_state"]))
        entry["has_price_data"] = True
        entry["record_count"] += int(r["record_count"])
        entry["market_count"] += int(r["market_count"])
        entry["commodity_count"] = max(entry["commodity_count"], int(r["commodity_count"]))
        f_d = str(r["first_date"])[:10] if pd.notna(r["first_date"]) else None
        l_d = str(r["last_date"])[:10] if pd.notna(r["last_date"]) else None
        if f_d and (not entry["first_date"] or f_d < entry["first_date"]):
            entry["first_date"] = f_d
        if l_d and (not entry["last_date"] or l_d > entry["last_date"]):
            entry["last_date"] = l_d

    for d_row in districts_rows:
        entry = state_rollup.get(d_row["state_name"])
        if entry:
            entry["district_count"] += 1
            if d_row["has_price_data"]:
                entry["price_district_count"] += 1

    states_rows = []
    for entry in sorted(state_rollup.values(), key=lambda x: x["lgd_code"]):
        out = dict(entry)
        out["kaggle_aliases"] = json.dumps(sorted(entry["kaggle_aliases"]))
        states_rows.append(out)
    states_df = pd.DataFrame(states_rows)
    states_df.to_csv(ref_dir / "lgd_states.csv", index=False)

    logger.info("Aggregating nationwide market master via DuckDB...")
    mkt_raw_df = con.execute(
        f"""
        SELECT
            TRIM(state_name) AS raw_state,
            TRIM(district_name) AS raw_district,
            TRIM(market_name) AS raw_market,
            COUNT(*) AS record_count,
            COUNT(DISTINCT commodity_name) AS commodity_count,
            COUNT(DISTINCT arrival_date) AS reporting_dates,
            MIN(arrival_date) AS first_date,
            MAX(arrival_date) AS last_date
        FROM read_parquet('{nationwide_glob}', hive_partitioning=true)
        WHERE market_name IS NOT NULL AND TRIM(market_name) != ''
        GROUP BY TRIM(state_name), TRIM(district_name), TRIM(market_name)
        ORDER BY record_count DESC
        """
    ).df()

    pilot_reg = build_market_registry(cfg)
    pilot_lookup: dict[tuple[str, str], dict[str, Any]] = {}
    for _, prow in pilot_reg.iterrows():
        pk = (str(prow["state"]).casefold(), normalize_market_name(prow["market"]).casefold())
        pilot_lookup[pk] = dict(prow)

    market_rows: list[dict[str, Any]] = []
    alias_rows: list[dict[str, Any]] = []
    seen_market_ids: set[str] = set()

    # Ensure Gujarat pilot 8 are always present with verified coordinates
    for _, prow in pilot_reg.iterrows():
        mid = str(prow["market_id"])
        seen_market_ids.add(mid)
        lgd_st = resolve_lgd_state(str(prow["state"]))
        market_rows.append(
            {
                "market_id": mid,
                "original_market_name": str(prow["market"]),
                "canonical_market_name": str(prow["market"]),
                "state": lgd_st["name"],
                "state_lgd_code": lgd_st["lgd_code"],
                "district": str(prow["district"]),
                "district_lgd_code": make_district_code(lgd_st["lgd_code"], str(prow["district"])),
                "latitude": float(prow["latitude"]) if pd.notna(prow["latitude"]) else None,
                "longitude": float(prow["longitude"]) if pd.notna(prow["longitude"]) else None,
                "coordinate_source": str(prow["coordinate_source"]),
                "verification_status": "verified",
                "review_status": "verified_pilot",
                "commodity_count": 0,
                "reporting_dates": 0,
                "record_count": 0,
                "first_date": None,
                "last_date": None,
            }
        )

    mkt_index: dict[str, dict[str, Any]] = {r["market_id"]: r for r in market_rows}

    for _, row in mkt_raw_df.iterrows():
        lgd_st = resolve_lgd_state(row["raw_state"])
        st_name = lgd_st["name"]
        dist_name = normalize_district_name(row["raw_district"])
        raw_mkt = str(row["raw_market"])
        norm_mkt = normalize_market_name(raw_mkt)

        pilot_match = pilot_lookup.get((st_name.casefold(), norm_mkt.casefold()))
        if pilot_match:
            mid = str(pilot_match["market_id"])
            entry = mkt_index[mid]
            entry["record_count"] += int(row["record_count"])
            entry["commodity_count"] = max(entry["commodity_count"], int(row["commodity_count"]))
            entry["reporting_dates"] = max(entry["reporting_dates"], int(row["reporting_dates"]))
            f_d = str(row["first_date"])[:10] if pd.notna(row["first_date"]) else None
            l_d = str(row["last_date"])[:10] if pd.notna(row["last_date"]) else None
            if f_d and (not entry["first_date"] or f_d < entry["first_date"]):
                entry["first_date"] = f_d
            if l_d and (not entry["last_date"] or l_d > entry["last_date"]):
                entry["last_date"] = l_d
            alias_rows.append(
                {
                    "market_id": mid,
                    "state": st_name,
                    "district": dist_name,
                    "original_market_name": raw_mkt,
                    "canonical_market_name": entry["canonical_market_name"],
                    "review_status": "verified_pilot",
                }
            )
            continue

        mid = make_market_id(st_name, norm_mkt or raw_mkt)
        f_d = str(row["first_date"])[:10] if pd.notna(row["first_date"]) else None
        l_d = str(row["last_date"])[:10] if pd.notna(row["last_date"]) else None
        if mid not in mkt_index:
            seen_market_ids.add(mid)
            mkt_index[mid] = {
                "market_id": mid,
                "original_market_name": raw_mkt,
                "canonical_market_name": raw_mkt,
                "state": st_name,
                "state_lgd_code": lgd_st["lgd_code"],
                "district": dist_name,
                "district_lgd_code": make_district_code(lgd_st["lgd_code"], dist_name),
                "latitude": None,
                "longitude": None,
                "coordinate_source": "agmarknet_kaggle_unverified",
                "verification_status": "unverified",
                "review_status": "auto_normalized_review",
                "commodity_count": int(row["commodity_count"]),
                "reporting_dates": int(row["reporting_dates"]),
                "record_count": int(row["record_count"]),
                "first_date": f_d,
                "last_date": l_d,
            }
        else:
            entry = mkt_index[mid]
            entry["record_count"] += int(row["record_count"])
            entry["commodity_count"] = max(entry["commodity_count"], int(row["commodity_count"]))
            entry["reporting_dates"] = max(entry["reporting_dates"], int(row["reporting_dates"]))
            if f_d and (not entry["first_date"] or f_d < entry["first_date"]):
                entry["first_date"] = f_d
            if l_d and (not entry["last_date"] or l_d > entry["last_date"]):
                entry["last_date"] = l_d

        alias_rows.append(
            {
                "market_id": mid,
                "state": st_name,
                "district": dist_name,
                "original_market_name": raw_mkt,
                "canonical_market_name": mkt_index[mid]["canonical_market_name"],
                "review_status": "auto_normalized_review",
            }
        )

    market_master_df = pd.DataFrame(list(mkt_index.values())).sort_values(
        ["record_count", "state", "canonical_market_name"], ascending=[False, True, True]
    )
    market_master_df.to_csv(ref_dir / "market_master.csv", index=False)
    pd.DataFrame(alias_rows).drop_duplicates().to_csv(ref_dir / "market_aliases.csv", index=False)

    # Source file inventory from download_manifest.json
    source_files: list[dict[str, Any]] = []
    if manifest_path.exists():
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        for f in manifest.get("files", []):
            source_files.append(
                {
                    "source_name": "kaggle_mandi",
                    "dataset_id": manifest.get("dataset_id", ""),
                    "dataset_version": manifest.get("dataset_version", ""),
                    "relative_path": f.get("relative_path"),
                    "format": "parquet" if f.get("is_parquet") else "csv",
                    "size_bytes": f.get("size_bytes"),
                    "sha256": f.get("sha256"),
                    "row_count": f.get("row_count"),
                    "readable": bool(f.get("readable", True)),
                    "status": "processed" if f.get("is_parquet") else "archived_raw",
                }
            )
    pd.DataFrame(source_files).to_csv(reports_dir / "nationwide_source_inventory.csv", index=False)

    # Overall summary
    summary = con.execute(
        f"""
        SELECT
            COUNT(*) AS total_records,
            COUNT(*) FILTER (WHERE validation_status = 'valid') AS valid_records,
            COUNT(*) FILTER (WHERE validation_status = 'invalid') AS invalid_records,
            COUNT(*) FILTER (WHERE validation_status = 'suspicious_bounds') AS suspicious_records,
            MIN(arrival_date) AS min_date,
            MAX(arrival_date) AS max_date
        FROM read_parquet('{nationwide_glob}', hive_partitioning=true)
        """
    ).fetchone()

    return {
        "total_records": int(summary[0]),
        "valid_records": int(summary[1]),
        "invalid_records": int(summary[2]),
        "suspicious_records": int(summary[3]),
        "min_date": str(summary[4])[:10],
        "max_date": str(summary[5])[:10],
        "commodities_count": len(commodity_master_df),
        "states_count": len(states_df),
        "districts_count": len(districts_df),
        "markets_count": len(market_master_df),
        "source_files_count": len(source_files),
    }
