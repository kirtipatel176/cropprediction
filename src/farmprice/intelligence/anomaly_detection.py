"""Module 2: Price Anomaly Detection.

Detects sudden spikes, sudden drops, abnormal volatility, market-specific
divergences, seasonal deviations, and suspicious data-quality records while
distinguishing data-quality errors from genuine market events.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any

import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest

from farmprice.clean.markets import normalize_commodity_name, normalize_market_name

MAD_SCALE = 1.4826


@dataclass(frozen=True)
class AnomalyRecord:
    """Structured anomaly detection output for a market-crop-date observation."""

    market: str
    crop: str
    detection_date: str
    observed_price: float
    expected_price_range: tuple[float, float]
    deviation_percentage: float
    anomaly_type: str
    detection_method: str
    severity: str  # low | medium | high | critical
    classification: str  # data_quality_suspect | genuine_market_event | needs_investigation
    investigation_status: str
    explanation: str

    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        d["expected_price_range"] = {
            "low": round(float(self.expected_price_range[0]), 2),
            "high": round(float(self.expected_price_range[1]), 2),
        }
        return d


def _severity_from_deviation(abs_dev_pct: float, is_structural: bool = False) -> str:
    if is_structural or abs_dev_pct >= 60.0:
        return "critical"
    if abs_dev_pct >= 35.0:
        return "high"
    if abs_dev_pct >= 18.0:
        return "medium"
    return "low"


def _classify_event(
    is_structural: bool,
    reverts_immediately: bool,
    peer_corroborated: bool,
    weather_disruption: bool,
) -> tuple[str, str]:
    """Distinguish probable data-quality issues from genuine market movements."""
    if is_structural:
        return (
            "data_quality_suspect",
            "requires_data_verification",
        )
    if reverts_immediately and not peer_corroborated:
        return (
            "data_quality_suspect",
            "isolated_spike_or_drop_verify_source",
        )
    if peer_corroborated or weather_disruption:
        return (
            "genuine_market_event",
            "corroborated_market_movement",
        )
    return (
        "needs_investigation",
        "monitor_next_session",
    )


def detect_price_anomalies(
    series_df: pd.DataFrame,
    market: str,
    crop: str,
    window: int = 30,
    mad_k: float = 4.0,
    z_threshold: float = 3.0,
    iqr_k: float = 2.0,
    use_isolation_forest: bool = True,
    peer_prices_df: pd.DataFrame | None = None,
) -> list[AnomalyRecord]:
    """Run multi-method anomaly detection on a single (market, crop) time series.

    Uses strictly historical/past rolling baselines at each date t (shifted by 1 day
    for expected range so current observation does not contaminate its own baseline).
    """
    if series_df.empty:
        return []

    work = series_df.copy()
    work["date"] = pd.to_datetime(work["date"], errors="coerce").dt.normalize()
    work = work.dropna(subset=["date"]).sort_values("date").drop_duplicates("date")
    work = work.reset_index(drop=True)
    if work.empty:
        return []

    prices = pd.to_numeric(work["modal_price"], errors="coerce")
    min_p = (
        pd.to_numeric(work["min_price"], errors="coerce")
        if "min_price" in work.columns
        else pd.Series(np.nan, index=work.index)
    )
    max_p = (
        pd.to_numeric(work["max_price"], errors="coerce")
        if "max_price" in work.columns
        else pd.Series(np.nan, index=work.index)
    )
    rain = (
        pd.to_numeric(work["rain_mm"], errors="coerce").fillna(0.0)
        if "rain_mm" in work.columns
        else pd.Series(0.0, index=work.index)
    )

    # Past-only rolling statistics (shifted by 1 so observation t is compared against t-window..t-1)
    past_p = prices.shift(1)
    roll_med = past_p.rolling(window, min_periods=7).median()
    roll_mad = (past_p - roll_med).abs().rolling(window, min_periods=7).median()
    roll_mean = past_p.rolling(window, min_periods=7).mean()
    roll_std = past_p.rolling(window, min_periods=7).std()
    q25 = past_p.rolling(window, min_periods=10).quantile(0.25)
    q75 = past_p.rolling(window, min_periods=10).quantile(0.75)
    iqr = q75 - q25

    pct_1d = prices.pct_change() * 100.0
    day_gap = work["date"].diff().dt.days.fillna(1)
    pct_1d = pct_1d.where(day_gap <= 7)

    vol_7 = pct_1d.rolling(7, min_periods=4).std()
    past_vol_med = vol_7.shift(1).rolling(window, min_periods=10).median()
    past_vol_iqr = (
        vol_7.shift(1).rolling(window, min_periods=10).quantile(0.75)
        - vol_7.shift(1).rolling(window, min_periods=10).quantile(0.25)
    )

    # Same-month historical baseline across prior dates (seasonal expectation)
    work["_month"] = work["date"].dt.month
    seasonal_med = pd.Series(np.nan, index=work.index, dtype=float)
    seasonal_iqr = pd.Series(np.nan, index=work.index, dtype=float)
    for _m_val, grp_idx in work.groupby("_month").groups.items():
        idx_list = sorted(grp_idx)
        for pos, i in enumerate(idx_list):
            if pos >= 15:
                hist_vals = prices.iloc[idx_list[:pos]].dropna()
                if len(hist_vals) >= 15:
                    seasonal_med.iat[i] = float(hist_vals.median())
                    seasonal_iqr.iat[i] = float(hist_vals.quantile(0.75) - hist_vals.quantile(0.25))

    # Cross-market peer benchmark (same crop, same date, excluding target market)
    peer_med_by_date: dict[pd.Timestamp, float] = {}
    peer_pct_by_date: dict[pd.Timestamp, float] = {}
    if peer_prices_df is not None and not peer_prices_df.empty:
        peers = peer_prices_df.copy()
        peers["date"] = pd.to_datetime(peers["date"], errors="coerce").dt.normalize()
        peers = peers[
            (peers["commodity"].map(normalize_commodity_name).str.casefold() == crop.casefold())
            & (peers["market"].map(normalize_market_name).str.casefold() != market.casefold())
        ].dropna(subset=["date", "modal_price"])
        if not peers.empty:
            peers = peers.sort_values(["market", "date"])
            peers["pct_1d"] = peers.groupby("market")["modal_price"].pct_change() * 100.0
            peer_daily = peers.groupby("date").agg(
                med_price=("modal_price", "median"),
                med_pct=("pct_1d", "median"),
            )
            peer_med_by_date = peer_daily["med_price"].to_dict()
            peer_pct_by_date = peer_daily["med_pct"].dropna().to_dict()

    # Optional exploratory Isolation Forest on standardized movement features
    iso_flags = pd.Series(False, index=work.index)
    if use_isolation_forest and len(work) >= 35:
        feat_frame = pd.DataFrame(
            {
                "dev_med": np.where(roll_med > 0, (prices - roll_med) / roll_med, 0.0),
                "pct_1d": pct_1d.fillna(0.0) / 100.0,
                "vol_7": vol_7.fillna(0.0) / 100.0,
            }
        ).replace([np.inf, -np.inf], 0.0).fillna(0.0)
        valid_mask = roll_med.notna() & prices.notna()
        if int(valid_mask.sum()) >= 30:
            iso = IsolationForest(contamination=0.03, random_state=42)
            preds = iso.fit_predict(feat_frame.loc[valid_mask])
            iso_flags.loc[valid_mask] = preds == -1

    records: list[AnomalyRecord] = []

    for i in range(len(work)):
        dt = work["date"].iat[i]
        obs = prices.iat[i]
        dt_str = str(dt.date())

        # 1. Structural / suspicious data-quality records
        structural_reasons: list[str] = []
        if pd.isna(obs) or obs <= 0:
            structural_reasons.append("non-positive or missing modal price")
        if pd.notna(min_p.iat[i]) and pd.notna(obs) and min_p.iat[i] > obs:
            structural_reasons.append(f"min_price ({min_p.iat[i]:.0f}) > modal_price ({obs:.0f})")
        if pd.notna(max_p.iat[i]) and pd.notna(obs) and obs > max_p.iat[i]:
            structural_reasons.append(f"modal_price ({obs:.0f}) > max_price ({max_p.iat[i]:.0f})")

        if structural_reasons:
            base_med = float(roll_med.iat[i]) if pd.notna(roll_med.iat[i]) else 0.0
            base_std = float(roll_std.iat[i]) if pd.notna(roll_std.iat[i]) else 0.0
            obs_val = 0.0 if pd.isna(obs) else float(obs)
            dev_pct = ((obs_val - base_med) / base_med * 100.0) if base_med > 0 else 0.0
            records.append(
                AnomalyRecord(
                    market=market,
                    crop=crop,
                    detection_date=dt_str,
                    observed_price=round(obs_val, 2),
                    expected_price_range=(
                        max(0.0, round(base_med - 2 * base_std, 2)),
                        round(base_med + 2 * base_std, 2),
                    ),
                    deviation_percentage=round(dev_pct, 2),
                    anomaly_type="suspicious_record",
                    detection_method="structural_check",
                    severity="critical",
                    classification="data_quality_suspect",
                    investigation_status="requires_data_verification",
                    explanation=f"Suspicious price record: {'; '.join(structural_reasons)}.",
                )
            )
            continue

        if pd.isna(roll_med.iat[i]) or roll_med.iat[i] <= 0:
            continue

        med = float(roll_med.iat[i])
        mad = float(roll_mad.iat[i]) if pd.notna(roll_mad.iat[i]) else 0.0
        std = float(roll_std.iat[i]) if pd.notna(roll_std.iat[i]) else 0.0
        mean = float(roll_mean.iat[i]) if pd.notna(roll_mean.iat[i]) else med

        # Expected range using MAD / IQR fallback
        mad_band = max(mad * MAD_SCALE * mad_k, med * 0.12)
        if pd.notna(iqr.iat[i]) and iqr.iat[i] > 0:
            iqr_lo = max(0.0, float(q25.iat[i]) - iqr_k * float(iqr.iat[i]))
            iqr_hi = float(q75.iat[i]) + iqr_k * float(iqr.iat[i])
        else:
            iqr_lo = max(0.0, med - mad_band)
            iqr_hi = med + mad_band

        exp_lo = max(0.0, min(med - mad_band, iqr_lo))
        exp_hi = max(med + mad_band, iqr_hi)

        dev_pct = (obs - med) / med * 100.0
        z_val = (obs - mean) / std if std > 1e-6 else 0.0

        # Check immediate single-day reversion (t+1 returns near t-1)
        reverts = False
        if 0 < i < len(work) - 1 and pd.notna(prices.iat[i - 1]) and pd.notna(prices.iat[i + 1]):
            prev_p = float(prices.iat[i - 1])
            next_p = float(prices.iat[i + 1])
            if prev_p > 0 and abs(obs - prev_p) / prev_p > 0.25:
                reverts = abs(next_p - prev_p) / prev_p < 0.10

        peer_pct = peer_pct_by_date.get(dt)
        obs_pct = float(pct_1d.iat[i]) if pd.notna(pct_1d.iat[i]) else 0.0
        peer_corroborated = (
            peer_pct is not None
            and abs(peer_pct) >= 8.0
            and np.sign(peer_pct) == np.sign(obs - med)
        )
        weather_disruption = bool(rain.iat[i] >= 25.0 or (i > 0 and rain.iat[i - 1] >= 25.0))

        # 2. Sudden price increase / decrease (MAD, IQR, Z-score)
        mad_trigger = mad > 0 and abs(obs - med) > mad_k * MAD_SCALE * mad
        iqr_trigger = obs < iqr_lo or obs > iqr_hi
        z_trigger = abs(z_val) >= z_threshold

        if (mad_trigger and (iqr_trigger or z_trigger)) or (abs(dev_pct) >= 30.0 and z_trigger):
            a_type = "sudden_spike" if obs > med else "sudden_drop"
            methods = [
                m_name
                for m_name, ok in (
                    ("rolling_mad", mad_trigger),
                    ("iqr", iqr_trigger),
                    ("rolling_zscore", z_trigger),
                )
                if ok
            ]
            if bool(iso_flags.iat[i]):
                methods.append("isolation_forest")
            cls_label, status = _classify_event(
                is_structural=False,
                reverts_immediately=reverts,
                peer_corroborated=peer_corroborated,
                weather_disruption=weather_disruption,
            )
            context_notes: list[str] = []
            if peer_corroborated:
                context_notes.append("Peer mandis moved in the same direction")
            if weather_disruption:
                context_notes.append("Coincides with heavy rainfall (>=25mm)")
            if reverts and not peer_corroborated:
                context_notes.append("Single-day jump reverted next session; verify mandi slip")
            suffix = f" ({'; '.join(context_notes)})" if context_notes else ""
            records.append(
                AnomalyRecord(
                    market=market,
                    crop=crop,
                    detection_date=dt_str,
                    observed_price=round(float(obs), 2),
                    expected_price_range=(round(exp_lo, 2), round(exp_hi, 2)),
                    deviation_percentage=round(float(dev_pct), 2),
                    anomaly_type=a_type,
                    detection_method="+".join(methods) or "rolling_mad",
                    severity=_severity_from_deviation(abs(dev_pct)),
                    classification=cls_label,
                    investigation_status=status,
                    explanation=(
                        f"Observed modal price Rs.{obs:.0f}/qtl is {dev_pct:+.1f}% vs "
                        f"30-day rolling median Rs.{med:.0f}/qtl{suffix}."
                    ),
                )
            )
            continue

        # 3. Unusual market-specific price divergence from peer mandis
        if dt in peer_med_by_date and peer_med_by_date[dt] > 0:
            p_med = peer_med_by_date[dt]
            spread_pct = (obs - p_med) / p_med * 100.0
            if abs(spread_pct) >= 40.0 and abs(obs_pct) >= 10.0:
                records.append(
                    AnomalyRecord(
                        market=market,
                        crop=crop,
                        detection_date=dt_str,
                        observed_price=round(float(obs), 2),
                        expected_price_range=(round(p_med * 0.75, 2), round(p_med * 1.25, 2)),
                        deviation_percentage=round(float(spread_pct), 2),
                        anomaly_type="market_divergence",
                        detection_method="cross_market_comparison",
                        severity=_severity_from_deviation(abs(spread_pct)),
                        classification="data_quality_suspect"
                        if reverts
                        else "needs_investigation",
                        investigation_status="verify_local_supply_or_data",
                        explanation=(
                            f"{market} modal price (Rs.{obs:.0f}) diverged {spread_pct:+.1f}% "
                            f"from peer Gujarat mandis (median Rs.{p_med:.0f})."
                        ),
                    )
                )
                continue

        # 4. Abnormally high volatility
        if (
            pd.notna(vol_7.iat[i])
            and pd.notna(past_vol_med.iat[i])
            and past_vol_med.iat[i] > 0
        ):
            v_thresh = max(
                float(past_vol_med.iat[i]) * 2.5,
                float(past_vol_med.iat[i]) + 2.0 * float(past_vol_iqr.iat[i] or 0.0),
                12.0,
            )
            if float(vol_7.iat[i]) > v_thresh:
                vol_dev = (float(vol_7.iat[i]) - float(past_vol_med.iat[i])) / float(
                    past_vol_med.iat[i]
                ) * 100.0
                records.append(
                    AnomalyRecord(
                        market=market,
                        crop=crop,
                        detection_date=dt_str,
                        observed_price=round(float(obs), 2),
                        expected_price_range=(round(exp_lo, 2), round(exp_hi, 2)),
                        deviation_percentage=round(float(vol_dev), 2),
                        anomaly_type="high_volatility",
                        detection_method="rolling_volatility_iqr",
                        severity="medium" if vol_dev < 150.0 else "high",
                        classification="genuine_market_event",
                        investigation_status="elevated_price_risk",
                        explanation=(
                            f"7-day price return volatility ({vol_7.iat[i]:.1f}%) is "
                            f"above historical baseline ({past_vol_med.iat[i]:.1f}%)."
                        ),
                    )
                )
                continue

        # 5. Seasonal deviation
        if pd.notna(seasonal_med.iat[i]) and seasonal_med.iat[i] > 0:
            s_med = float(seasonal_med.iat[i])
            s_iqr = float(seasonal_iqr.iat[i]) if pd.notna(seasonal_iqr.iat[i]) else s_med * 0.25
            s_lo = max(0.0, s_med - max(1.5 * s_iqr, s_med * 0.35))
            s_hi = s_med + max(1.5 * s_iqr, s_med * 0.35)
            if obs < s_lo or obs > s_hi:
                s_dev = (obs - s_med) / s_med * 100.0
                records.append(
                    AnomalyRecord(
                        market=market,
                        crop=crop,
                        detection_date=dt_str,
                        observed_price=round(float(obs), 2),
                        expected_price_range=(round(s_lo, 2), round(s_hi, 2)),
                        deviation_percentage=round(float(s_dev), 2),
                        anomaly_type="seasonal_deviation",
                        detection_method="seasonal_iqr",
                        severity=_severity_from_deviation(abs(s_dev)),
                        classification="genuine_market_event",
                        investigation_status="seasonal_shift_observed",
                        explanation=(
                            f"Observed price Rs.{obs:.0f} deviates {s_dev:+.1f}% from "
                            f"historical month-{dt.month} median Rs.{s_med:.0f}."
                        ),
                    )
                )
                continue

        # 6. Exploratory Isolation Forest flag if not caught by univariate rules
        if bool(iso_flags.iat[i]) and abs(dev_pct) >= 15.0:
            records.append(
                AnomalyRecord(
                    market=market,
                    crop=crop,
                    detection_date=dt_str,
                    observed_price=round(float(obs), 2),
                    expected_price_range=(round(exp_lo, 2), round(exp_hi, 2)),
                    deviation_percentage=round(float(dev_pct), 2),
                    anomaly_type="sudden_spike" if obs > med else "sudden_drop",
                    detection_method="isolation_forest",
                    severity=_severity_from_deviation(abs(dev_pct)),
                    classification="needs_investigation",
                    investigation_status="exploratory_multivariate_flag",
                    explanation=(
                        f"Multivariate Isolation Forest flagged unusual price/volatility "
                        f"pattern (Rs.{obs:.0f}, {dev_pct:+.1f}% vs 30d median)."
                    ),
                )
            )

    return records


def detect_market_anomalies(
    master_df: pd.DataFrame,
    crop: str | None = None,
    market: str | None = None,
    lookback_days: int | None = None,
    as_of_date: str | pd.Timestamp | None = None,
    **kwargs: Any,
) -> list[AnomalyRecord]:
    """Detect anomalies across one or all (market, crop) pairs in master_df."""
    if master_df.empty:
        return []

    work = master_df.copy()
    work["date"] = pd.to_datetime(work["date"], errors="coerce").dt.normalize()
    work = work.dropna(subset=["date"])
    if work.empty:
        return []

    ref_date = pd.Timestamp(as_of_date).normalize() if as_of_date else work["date"].max()
    work = work[work["date"] <= ref_date]
    work["commodity"] = work["commodity"].map(normalize_commodity_name)
    work["market"] = work["market"].map(normalize_market_name)

    if crop:
        norm_c = normalize_commodity_name(crop).casefold()
        work = work[work["commodity"].str.casefold() == norm_c]

    if work.empty:
        return []

    target_market_cf = normalize_market_name(market).casefold() if market else None
    all_records: list[AnomalyRecord] = []

    for (mkt_name, crop_name), grp in work.groupby(["market", "commodity"], sort=True):
        if target_market_cf and str(mkt_name).casefold() != target_market_cf:
            continue
        recs = detect_price_anomalies(
            grp,
            market=str(mkt_name),
            crop=str(crop_name),
            peer_prices_df=work,
            **kwargs,
        )
        if lookback_days is not None:
            cutoff_str = str((ref_date - pd.Timedelta(days=lookback_days)).date())
            recs = [r for r in recs if r.detection_date >= cutoff_str]
        all_records.extend(recs)

    all_records.sort(key=lambda r: (r.detection_date, r.severity), reverse=True)
    return all_records
