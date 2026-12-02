"""Official Indian LGD (Local Government Directory) Geography Master and Kaggle Mapping.

Maintains all 28 States and 8 Union Territories (36 total) with official LGD state
codes, plus district mappings between Kaggle mandi names and official LGD records.
Clearly distinguishes administrative coverage from agricultural price-data coverage.
"""

from __future__ import annotations

import re
from typing import Any

# Official LGD 28 States + 8 Union Territories (36 total)
LGD_STATES_AND_UTS: list[dict[str, Any]] = [
    {"lgd_code": "01", "name": "Jammu and Kashmir", "type": "Union Territory", "iso_code": "IN-JK"},
    {"lgd_code": "02", "name": "Himachal Pradesh", "type": "State", "iso_code": "IN-HP"},
    {"lgd_code": "03", "name": "Punjab", "type": "State", "iso_code": "IN-PB"},
    {"lgd_code": "04", "name": "Chandigarh", "type": "Union Territory", "iso_code": "IN-CH"},
    {"lgd_code": "05", "name": "Uttarakhand", "type": "State", "iso_code": "IN-UK"},
    {"lgd_code": "06", "name": "Haryana", "type": "State", "iso_code": "IN-HR"},
    {"lgd_code": "07", "name": "Delhi", "type": "Union Territory", "iso_code": "IN-DL"},
    {"lgd_code": "08", "name": "Rajasthan", "type": "State", "iso_code": "IN-RJ"},
    {"lgd_code": "09", "name": "Uttar Pradesh", "type": "State", "iso_code": "IN-UP"},
    {"lgd_code": "10", "name": "Bihar", "type": "State", "iso_code": "IN-BR"},
    {"lgd_code": "11", "name": "Sikkim", "type": "State", "iso_code": "IN-SK"},
    {"lgd_code": "12", "name": "Arunachal Pradesh", "type": "State", "iso_code": "IN-AR"},
    {"lgd_code": "13", "name": "Nagaland", "type": "State", "iso_code": "IN-NL"},
    {"lgd_code": "14", "name": "Manipur", "type": "State", "iso_code": "IN-MN"},
    {"lgd_code": "15", "name": "Mizoram", "type": "State", "iso_code": "IN-MZ"},
    {"lgd_code": "16", "name": "Tripura", "type": "State", "iso_code": "IN-TR"},
    {"lgd_code": "17", "name": "Meghalaya", "type": "State", "iso_code": "IN-ML"},
    {"lgd_code": "18", "name": "Assam", "type": "State", "iso_code": "IN-AS"},
    {"lgd_code": "19", "name": "West Bengal", "type": "State", "iso_code": "IN-WB"},
    {"lgd_code": "20", "name": "Jharkhand", "type": "State", "iso_code": "IN-JH"},
    {"lgd_code": "21", "name": "Odisha", "type": "State", "iso_code": "IN-OR"},
    {"lgd_code": "22", "name": "Chhattisgarh", "type": "State", "iso_code": "IN-CG"},
    {"lgd_code": "23", "name": "Madhya Pradesh", "type": "State", "iso_code": "IN-MP"},
    {"lgd_code": "24", "name": "Gujarat", "type": "State", "iso_code": "IN-GJ"},
    {"lgd_code": "26", "name": "Dadra and Nagar Haveli and Daman and Diu", "type": "Union Territory", "iso_code": "IN-DH"},
    {"lgd_code": "27", "name": "Maharashtra", "type": "State", "iso_code": "IN-MH"},
    {"lgd_code": "28", "name": "Andhra Pradesh", "type": "State", "iso_code": "IN-AP"},
    {"lgd_code": "29", "name": "Karnataka", "type": "State", "iso_code": "IN-KA"},
    {"lgd_code": "30", "name": "Goa", "type": "State", "iso_code": "IN-GA"},
    {"lgd_code": "31", "name": "Lakshadweep", "type": "Union Territory", "iso_code": "IN-LD"},
    {"lgd_code": "32", "name": "Kerala", "type": "State", "iso_code": "IN-KL"},
    {"lgd_code": "33", "name": "Tamil Nadu", "type": "State", "iso_code": "IN-TN"},
    {"lgd_code": "34", "name": "Puducherry", "type": "Union Territory", "iso_code": "IN-PY"},
    {"lgd_code": "35", "name": "Andaman and Nicobar Islands", "type": "Union Territory", "iso_code": "IN-AN"},
    {"lgd_code": "36", "name": "Telangana", "type": "State", "iso_code": "IN-TG"},
    {"lgd_code": "37", "name": "Ladakh", "type": "Union Territory", "iso_code": "IN-LA"},
]

# Maps Kaggle / legacy state strings (lowercased) -> canonical LGD state name
KAGGLE_STATE_TO_LGD: dict[str, str] = {
    "andaman and nicobar": "Andaman and Nicobar Islands",
    "andaman and nicobar islands": "Andaman and Nicobar Islands",
    "andaman & nicobar": "Andaman and Nicobar Islands",
    "andhra pradesh": "Andhra Pradesh",
    "arunachal pradesh": "Arunachal Pradesh",
    "assam": "Assam",
    "bihar": "Bihar",
    "chandigarh": "Chandigarh",
    "chattisgarh": "Chhattisgarh",
    "chhattisgarh": "Chhattisgarh",
    "dadra and nagar haveli": "Dadra and Nagar Haveli and Daman and Diu",
    "daman and diu": "Dadra and Nagar Haveli and Daman and Diu",
    "dadra and nagar haveli and daman and diu": "Dadra and Nagar Haveli and Daman and Diu",
    "delhi": "Delhi",
    "nct of delhi": "Delhi",
    "goa": "Goa",
    "gujarat": "Gujarat",
    "haryana": "Haryana",
    "himachal pradesh": "Himachal Pradesh",
    "jammu and kashmir": "Jammu and Kashmir",
    "jammu & kashmir": "Jammu and Kashmir",
    "jharkhand": "Jharkhand",
    "karnataka": "Karnataka",
    "kerala": "Kerala",
    "keralam": "Kerala",
    "ladakh": "Ladakh",
    "lakshadweep": "Lakshadweep",
    "madhya pradesh": "Madhya Pradesh",
    "maharashtra": "Maharashtra",
    "manipur": "Manipur",
    "meghalaya": "Meghalaya",
    "mizoram": "Mizoram",
    "nagaland": "Nagaland",
    "odisha": "Odisha",
    "orissa": "Odisha",
    "pondicherry": "Puducherry",
    "puducherry": "Puducherry",
    "punjab": "Punjab",
    "rajasthan": "Rajasthan",
    "sikkim": "Sikkim",
    "tamil nadu": "Tamil Nadu",
    "telangana": "Telangana",
    "tripura": "Tripura",
    "uttar pradesh": "Uttar Pradesh",
    "uttarakhand": "Uttarakhand",
    "uttrakhand": "Uttarakhand",
    "uttaranchal": "Uttarakhand",
    "west bengal": "West Bengal",
}

# Official LGD Districts for UTs/areas that have zero or partial Kaggle coverage,
# ensuring administrative completeness even where mandi price data is absent.
ADDITIONAL_LGD_DISTRICTS: list[dict[str, str]] = [
    {"state_name": "Ladakh", "district_name": "Leh", "lgd_district_code": "003"},
    {"state_name": "Ladakh", "district_name": "Kargil", "lgd_district_code": "004"},
    {"state_name": "Lakshadweep", "district_name": "Lakshadweep", "lgd_district_code": "553"},
    {
        "state_name": "Dadra and Nagar Haveli and Daman and Diu",
        "district_name": "Dadra and Nagar Haveli",
        "lgd_district_code": "465",
    },
    {
        "state_name": "Dadra and Nagar Haveli and Daman and Diu",
        "district_name": "Daman",
        "lgd_district_code": "463",
    },
    {
        "state_name": "Dadra and Nagar Haveli and Daman and Diu",
        "district_name": "Diu",
        "lgd_district_code": "464",
    },
]

_LGD_BY_NAME: dict[str, dict[str, Any]] = {
    row["name"].casefold(): row for row in LGD_STATES_AND_UTS
}


def resolve_lgd_state(raw_state: str | None) -> dict[str, Any]:
    """Map a raw state string to its canonical LGD state record."""
    cleaned = re.sub(r"\s+", " ", str(raw_state or "")).strip()
    canonical = KAGGLE_STATE_TO_LGD.get(cleaned.casefold(), cleaned)
    meta = _LGD_BY_NAME.get(canonical.casefold())
    if meta:
        return dict(meta)
    return {
        "lgd_code": None,
        "name": canonical or "Unknown",
        "type": "Unknown",
        "iso_code": None,
    }


def make_district_code(state_lgd_code: str | None, district_name: str) -> str:
    """Create a deterministic LGD-prefixed district key."""
    prefix = state_lgd_code or "00"
    slug = re.sub(r"[^a-z0-9]+", "_", district_name.strip().lower()).strip("_") or "unknown"
    return f"lgd_{prefix}_{slug}"
