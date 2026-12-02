"""Exploratory Data Analysis (EDA) report and visualization generator."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd


def run_eda(
    master_path: Path | str = Path("data/processed/master_dataset.parquet"),
    output_dir: Path | str = Path("data/reports/eda"),
) -> dict[str, Any]:
    """Compute EDA summaries and save charts from the Phase 2 master dataset."""
    out_dir = Path(output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    df = pd.read_parquet(master_path)
    df["date"] = pd.to_datetime(df["date"])
    df = df.sort_values(["market", "commodity", "date"]).reset_index(drop=True)
    # Exclude the isolated 2026-12-01 single-day snapshot when computing continuous returns
    cont = df[df["date"] <= "2026-04-20"].copy()

    # 1. Crop & market summary
    crop_summary = (
        df.groupby("commodity", as_index=False)
        .agg(
            rows=("modal_price", "count"),
            markets=("market", "nunique"),
            mean_price=("modal_price", "mean"),
            median_price=("modal_price", "median"),
            std_price=("modal_price", "std"),
            min_price=("modal_price", "min"),
            max_price=("modal_price", "max"),
            outliers=("data_quality_flag", lambda s: int((s != "ok").sum())),
        )
    )
    crop_summary["cv_pct"] = (
        crop_summary["std_price"] / crop_summary["mean_price"] * 100.0
    ).round(2)
    crop_summary.to_csv(out_dir / "crop_summary.csv", index=False)

    # 2. Market comparison
    market_summary = (
        df.groupby(["commodity", "district", "market"], as_index=False)
        .agg(
            observed_days=("date", "nunique"),
            mean_price=("modal_price", "mean"),
            median_price=("modal_price", "median"),
            std_price=("modal_price", "std"),
        )
    )
    market_summary.to_csv(out_dir / "market_comparison.csv", index=False)

    # 3. Monthly & yearly seasonality
    df["year"] = df["date"].dt.year
    df["month"] = df["date"].dt.month
    df["dow"] = df["date"].dt.dayofweek
    monthly = (
        df.groupby(["commodity", "month"], as_index=False)["modal_price"]
        .agg(mean_price="mean", median_price="median", std_price="std", count="count")
    )
    monthly.to_csv(out_dir / "seasonality_monthly.csv", index=False)

    yearly = (
        df.groupby(["commodity", "year"], as_index=False)["modal_price"]
        .agg(mean_price="mean", median_price="median", std_price="std", count="count")
    )
    yearly.to_csv(out_dir / "yearly_trends.csv", index=False)

    # 4. Volatility (daily pct changes & rolling 30d std)
    cont["pct_change_1d"] = (
        cont.groupby(["market", "commodity"])["modal_price"].pct_change() * 100.0
    )
    # Ignore percentage changes across >7 day reporting gaps
    day_diff = cont.groupby(["market", "commodity"])["date"].diff().dt.days
    cont.loc[day_diff > 7, "pct_change_1d"] = np.nan
    cont["roll30_std"] = (
        cont.groupby(["market", "commodity"])["modal_price"]
        .transform(lambda s: s.rolling(30, min_periods=10).std())
    )
    vol_summary = (
        cont.groupby(["commodity", "market"], as_index=False)
        .agg(
            mean_abs_daily_pct=("pct_change_1d", lambda s: float(s.abs().mean())),
            p95_abs_daily_pct=("pct_change_1d", lambda s: float(s.abs().quantile(0.95))),
            max_daily_jump_pct=("pct_change_1d", "max"),
            max_daily_drop_pct=("pct_change_1d", "min"),
            mean_roll30_std=("roll30_std", "mean"),
        )
    )
    vol_summary.to_csv(out_dir / "volatility_summary.csv", index=False)

    # 5. Weather correlations (observational only, not causal)
    weather_corrs = []
    for crop, grp in cont.groupby("commodity"):
        weather_corrs.append(
            {
                "commodity": crop,
                "corr_rain_mm": float(grp["modal_price"].corr(grp["rain_mm"])),
                "corr_tmax": float(grp["modal_price"].corr(grp["temperature_max"])),
                "corr_tmin": float(grp["modal_price"].corr(grp["temperature_min"])),
                "n_obs": int(len(grp)),
            }
        )
    weather_corr_df = pd.DataFrame(weather_corrs)
    weather_corr_df.to_csv(out_dir / "weather_correlations.csv", index=False)

    # Charts
    # Chart 1: Daily crop-wise price trends (mean across markets)
    fig, ax = plt.subplots(figsize=(11, 4.5))
    daily_mean = cont.groupby(["date", "commodity"], as_index=False)["modal_price"].mean()
    for crop, grp in daily_mean.groupby("commodity"):
        ax.plot(grp["date"], grp["modal_price"].rolling(7, min_periods=1).mean(), label=crop)
    ax.set_title("Gujarat Pilot Crops: 7-Day Smoothed Modal Price Trends (2023–2026)")
    ax.set_ylabel("Modal Price (Rs./Quintal)")
    ax.legend()
    ax.grid(alpha=0.3)
    fig.tight_layout()
    fig.savefig(out_dir / "price_trends_by_crop.png", dpi=150)
    plt.close(fig)

    # Chart 2: Monthly seasonality by crop
    fig, ax = plt.subplots(figsize=(9, 4.5))
    for crop, grp in monthly.groupby("commodity"):
        ax.plot(grp["month"], grp["mean_price"], marker="o", label=crop)
    ax.set_title("Monthly Average Modal Price by Crop (2023–2026)")
    ax.set_xlabel("Month")
    ax.set_ylabel("Mean Modal Price (Rs./Quintal)")
    ax.set_xticks(range(1, 13))
    ax.legend()
    ax.grid(alpha=0.3)
    fig.tight_layout()
    fig.savefig(out_dir / "seasonality_by_month.png", dpi=150)
    plt.close(fig)

    # Chart 3: Market price comparison boxplot
    fig, axes = plt.subplots(1, 3, figsize=(14, 4.5), sharey=False)
    for ax_i, crop in enumerate(sorted(df["commodity"].unique())):
        sub = df[df["commodity"] == crop]
        order = sub.groupby("market")["modal_price"].median().sort_values().index
        data_boxes = [sub[sub["market"] == m]["modal_price"].values for m in order]
        axes[ax_i].boxplot(
            data_boxes, tick_labels=[m.split("(")[0].strip() for m in order], vert=False
        )
        axes[ax_i].set_title(f"{crop} Price by Market")
        axes[ax_i].set_xlabel("Rs./Quintal")
        axes[ax_i].grid(alpha=0.3)
    fig.tight_layout()
    fig.savefig(out_dir / "market_price_comparison.png", dpi=150)
    plt.close(fig)

    # Chart 4: Volatility distribution
    fig, ax = plt.subplots(figsize=(9, 4.5))
    for crop, grp in cont.groupby("commodity"):
        s = grp["pct_change_1d"].dropna().clip(-50, 50)
        ax.hist(s, bins=40, alpha=0.45, density=True, label=crop)
    ax.set_title("Daily Price Return Distribution (% Change, clipped +-50%)")
    ax.set_xlabel("Daily Change (%)")
    ax.legend()
    ax.grid(alpha=0.3)
    fig.tight_layout()
    fig.savefig(out_dir / "volatility_distribution.png", dpi=150)
    plt.close(fig)

    return {
        "crop_summary": crop_summary,
        "market_summary": market_summary,
        "monthly": monthly,
        "yearly": yearly,
        "vol_summary": vol_summary,
        "weather_corr": weather_corr_df,
        "output_dir": str(out_dir),
    }


if __name__ == "__main__":
    res = run_eda()
    print("EDA outputs saved to", res["output_dir"])
    print(res["crop_summary"].to_string(index=False))
    print("\nWeather correlations (observational):")
    print(res["weather_corr"].to_string(index=False))
