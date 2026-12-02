"use client";

import React, { useEffect, useMemo, useState } from "react";
import { Info, ShieldAlert } from "lucide-react";
import { useFarmPrice } from "@/lib/context";
import { apiClient, ForecastResponse, PriceItem } from "@/lib/api";
import { localizeCrop, localizeMarket, RELIABILITY_LABELS } from "@/lib/i18n";
import { formatINR } from "@/lib/utils";
import { PageHeader } from "@/components/ds/PageHeader";
import { DateRangeSelector } from "@/components/ds/Selectors";
import { AiMarketExplainer } from "@/components/ds/AiMarketExplainer";
import { getUnitLabel } from "@/lib/units";
import {
  DataFreshnessLabel,
  PriceChangeIndicator,
  PriceDisplay,
} from "@/components/ds/PricePrimitives";
import { ForecastChart, PredictionInterval } from "@/components/ds/Charts";
import { EmptyState, ErrorState, LoadingSkeleton } from "@/components/ds/AlertAndFeedback";
import { Badge } from "@/components/ui/badge";

interface ExplanationState {
  farmer_summary_en: string;
  farmer_summary_gu: string;
  causality_note: string;
  positive_drivers: Array<{ label_en: string; label_gu: string; contribution: number }>;
  negative_drivers: Array<{ label_en: string; label_gu: string; contribution: number }>;
}

export function ForecastDashboard() {
  const {
    lang,
    t,
    selectedCrop,
    selectedState,
    selectedDistrict,
    selectedMarket,
    displayUnit,
    crops,
  } = useFarmPrice();
  const activeUnitLabel = getUnitLabel(displayUnit, lang);

  const [horizon, setHorizon] = useState(7);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [forecast, setForecast] = useState<ForecastResponse | null>(null);
  const [history, setHistory] = useState<PriceItem[]>([]);
  const [explanation, setExplanation] = useState<ExplanationState | null>(null);
  const [reloadNonce, setReloadNonce] = useState(0);

  useEffect(() => {
    let active = true;
    setLoading(true);
    setError(null);

    const selectedCropMeta = crops.find(
      (c) => c.name_en.toLowerCase() === selectedCrop.toLowerCase()
    );
    const isForecastEligible =
      selectedCropMeta?.forecast_available ??
      ["onion", "potato", "tomato"].includes(selectedCrop.toLowerCase());

    if (!isForecastEligible || !selectedMarket) {
      apiClient
        .getPriceHistory({
          crop: selectedCrop,
          market: selectedMarket || undefined,
          unit: displayUnit,
          sort_dir: "asc",
          limit: 14,
        })
        .catch(() => ({ items: [] as PriceItem[] }))
        .then((hist) => {
          if (!active) return;
          setForecast(null);
          setExplanation(null);
          setHistory(hist.items || []);
        })
        .finally(() => {
          if (active) setLoading(false);
        });
      return () => {
        active = false;
      };
    }

    Promise.all([
      apiClient.getForecast({
        crop: selectedCrop,
        market: selectedMarket,
        horizon_days: horizon,
        include_all_horizons: true,
        unit: displayUnit,
      }),
      apiClient
        .getPriceHistory({
          crop: selectedCrop,
          market: selectedMarket,
          unit: displayUnit,
          sort_dir: "asc",
          limit: 14,
        })
        .catch(() => ({ items: [] as PriceItem[] })),
      apiClient.getExplanation(selectedCrop, selectedMarket, horizon).catch(() => null),
    ])
      .then(([fc, hist, exp]) => {
        if (!active) return;
        setForecast(fc);
        setHistory(hist.items || []);
        setExplanation(exp);
      })
      .catch((err) => {
        if (!active) return;
        setError(err instanceof Error ? err.message : t.common.errorLoad);
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [selectedCrop, selectedMarket, horizon, displayUnit, crops, reloadNonce, t.common.errorLoad]);

  const chartData = useMemo(() => {
    if (!forecast) return [];
    const hMap = forecast.horizons || {};
    const histPoints = history.slice(-6).map((row) => ({
      label: row.date.slice(5),
      observed: row.modal_price,
      predicted: null as number | null,
      lower: null as number | null,
      upper: null as number | null,
    }));

    const anchorPoint = {
      label: t.forecast.currentPrice,
      observed: forecast.current_price,
      predicted: forecast.current_price,
      lower: forecast.current_price,
      upper: forecast.current_price,
    };

    const futurePoints = [7, 14, 30].map((d) => {
      const f = hMap[String(d)] || (d === forecast.forecast_horizon_days ? forecast : null);
      return {
        label: `+${d}d`,
        observed: null as number | null,
        predicted: f?.predicted_price ?? null,
        lower: f?.lower_prediction_bound ?? null,
        upper: f?.upper_prediction_bound ?? null,
      };
    });

    return [...histPoints, anchorPoint, ...futurePoints];
  }, [forecast, history, t.forecast.currentPrice]);

  const reliabilityLabel =
    RELIABILITY_LABELS[forecast?.reliability || "medium"]?.[lang] ||
    forecast?.reliability ||
    "Medium";

  const mae = forecast?.historical_model_error?.mae_inr ?? forecast?.historical_model_error?.mae;
  const smape = forecast?.historical_model_error?.smape_pct ?? forecast?.historical_model_error?.smape;

  return (
    <div className="space-y-8">
      <PageHeader
        eyebrow={`${localizeCrop(selectedCrop, lang)} · ${
          selectedMarket ? localizeMarket(selectedMarket, lang) : "All Markets"
        } · ${activeUnitLabel}`}
        title={t.forecast.title}
        subtitle={t.forecast.subtitle}
        actions={
          <div className="flex flex-wrap items-center gap-3">
            {forecast && (
              <DataFreshnessLabel
                date={forecast.data_date}
                daysOld={forecast.days_since_update}
                isStale={forecast.is_stale}
                freshLabel={t.common.fresh}
                staleLabel={t.common.stale}
              />
            )}
            <DateRangeSelector
              value={horizon}
              onChange={setHorizon}
              options={[
                { days: 7, label: t.forecast.horizon7 },
                { days: 14, label: t.forecast.horizon14 },
                { days: 30, label: t.forecast.horizon30 },
              ]}
            />
          </div>
        }
      />

      {error && (
        <ErrorState
          message={error}
          retryLabel={t.common.retry}
          onRetry={() => setReloadNonce((n) => n + 1)}
        />
      )}

      {loading ? (
        <LoadingSkeleton rows={4} height="h-28" />
      ) : forecast ? (
        <>
          {/* Headline Price Comparison */}
          <section className="grid grid-cols-1 md:grid-cols-3 gap-6 pb-8 border-b border-[#e5e7eb]">
            <div className="space-y-1.5">
              <div className="text-[12px] font-medium uppercase tracking-wider text-[#6e6e73]">
                {t.forecast.currentPrice}
              </div>
              <PriceDisplay value={forecast.current_price} unit={t.common.perQuintal} size="lg" />
              <div className="text-[12px] text-[#6e6e73] tabular-nums">{forecast.data_date}</div>
            </div>

            <div className="space-y-1.5">
              <div className="text-[12px] font-medium uppercase tracking-wider text-[#6e6e73]">
                {t.forecast.expectedPrice} (+{forecast.forecast_horizon_days}d)
              </div>
              <PriceDisplay value={forecast.predicted_price} unit={t.common.perQuintal} size="lg" />
              <PriceChangeIndicator changePct={forecast.expected_change_pct} />
            </div>

            <div className="space-y-2">
              <div className="flex items-center justify-between">
                <span className="text-[12px] font-medium uppercase tracking-wider text-[#6e6e73]">
                  {t.dashboard.predictedRange}
                </span>
                <Badge tone={forecast.reliability === "high" ? "success" : "neutral"}>
                  {reliabilityLabel}
                </Badge>
              </div>
              <PredictionInterval
                lower={forecast.lower_prediction_bound}
                predicted={forecast.predicted_price}
                upper={forecast.upper_prediction_bound}
                nominalCoverage={forecast.nominal_coverage}
                empiricalCoverage={forecast.empirical_coverage}
              />
            </div>
          </section>

          {/* Forecast Curve + Uncertainty Interval */}
          <section className="space-y-3 pb-8 border-b border-[#e5e7eb]">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <h2 className="text-[18px] font-semibold text-[#1d1d1f]">
                {t.forecast.expectedPrice} &amp; {t.dashboard.predictedRange}
              </h2>
              <span className="text-[12px] text-[#6e6e73]">
                Model: {forecast.model_version}
              </span>
            </div>
            <ForecastChart
              data={chartData}
              currentPrice={forecast.current_price}
              predictedLabel={t.forecast.expectedPrice}
              lowerLabel={t.forecast.lowerBound}
              upperLabel={t.forecast.upperBound}
            />
          </section>

          {/* Drivers & Accuracy Details */}
          <section className="grid grid-cols-1 lg:grid-cols-12 gap-8">
            <div className="lg:col-span-7 space-y-4">
              <h2 className="text-[18px] font-semibold text-[#1d1d1f]">
                {t.forecast.driversTitle}
              </h2>
              {explanation ? (
                <div className="space-y-4">
                  <p className="text-[15px] text-[#1d1d1f] leading-[22px]">
                    {lang === "gu" ? explanation.farmer_summary_gu : explanation.farmer_summary_en}
                  </p>
                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                    <div className="rounded-[12px] border border-[#e5e7eb] p-4 space-y-2">
                      <div className="text-[12px] font-semibold uppercase tracking-wider text-[#1d7a47]">
                        {t.dashboard.upward}
                      </div>
                      <ul className="space-y-1.5 text-[13px] text-[#1d1d1f]">
                        {(explanation.positive_drivers || []).slice(0, 4).map((d, i) => (
                          <li key={i} className="flex justify-between gap-2">
                            <span>{lang === "gu" ? d.label_gu : d.label_en}</span>
                            <span className="tabular-nums text-[#1d7a47]">
                              +{d.contribution.toFixed(1)}
                            </span>
                          </li>
                        ))}
                      </ul>
                    </div>
                    <div className="rounded-[12px] border border-[#e5e7eb] p-4 space-y-2">
                      <div className="text-[12px] font-semibold uppercase tracking-wider text-[#d92d20]">
                        {t.dashboard.downward}
                      </div>
                      <ul className="space-y-1.5 text-[13px] text-[#1d1d1f]">
                        {(explanation.negative_drivers || []).slice(0, 4).map((d, i) => (
                          <li key={i} className="flex justify-between gap-2">
                            <span>{lang === "gu" ? d.label_gu : d.label_en}</span>
                            <span className="tabular-nums text-[#d92d20]">
                              {d.contribution.toFixed(1)}
                            </span>
                          </li>
                        ))}
                      </ul>
                    </div>
                  </div>
                  <p className="text-[12px] text-[#6e6e73]">{explanation.causality_note}</p>
                </div>
              ) : (
                <p className="text-[14px] text-[#6e6e73]">{t.common.noData}</p>
              )}
            </div>

            <div className="lg:col-span-5 space-y-4">
              <h2 className="text-[18px] font-semibold text-[#1d1d1f]">
                {t.forecast.methodology}
              </h2>
              <div className="rounded-[12px] border border-[#e5e7eb] bg-[#f5f5f7] p-4 space-y-3 text-[13px]">
                <div className="flex justify-between">
                  <span className="text-[#6e6e73]">{t.forecast.accuracy}</span>
                  <span className="font-medium tabular-nums text-[#1d1d1f]">
                    MAE {mae !== undefined ? formatINR(mae) : "—"} · sMAPE{" "}
                    {smape !== undefined ? `${Number(smape).toFixed(1)}%` : "—"}
                  </span>
                </div>
                <div className="flex justify-between">
                  <span className="text-[#6e6e73]">Model version</span>
                  <span className="font-medium text-[#1d1d1f]">{forecast.model_version}</span>
                </div>
                <p className="text-[12px] text-[#6e6e73] leading-[18px] pt-2 border-t border-[#e5e7eb]">
                  {lang === "gu"
                    ? forecast.uncertainty_disclaimer_gu || forecast.uncertainty_disclaimer
                    : lang === "hi"
                    ? forecast.uncertainty_disclaimer_hi || forecast.uncertainty_disclaimer
                    : forecast.uncertainty_disclaimer}
                </p>
              </div>

              <div className="rounded-[12px] border border-[#B77B24]/35 bg-[#FDF7EC] p-4 flex items-start gap-2.5 text-[13px] text-[#1d1d1f]">
                <ShieldAlert className="h-4 w-4 text-[#B77B24] shrink-0 mt-0.5" aria-hidden="true" />
                <div>
                  <div className="font-semibold">{t.forecast.notGuaranteed}</div>
                  {forecast.warnings?.length > 0 && (
                    <ul className="mt-1.5 space-y-1 text-[12px] text-[#6e6e73]">
                      {forecast.warnings.map((w, idx) => (
                        <li key={idx} className="flex items-start gap-1">
                          <Info className="h-3 w-3 mt-0.5 shrink-0" />
                          <span>{w}</span>
                        </li>
                      ))}
                    </ul>
                  )}
                </div>
              </div>
            </div>
          </section>
        </>
      ) : !error ? (
        <section className="space-y-6">
          <AiMarketExplainer
            crop={selectedCrop}
            state={selectedState}
            district={selectedDistrict}
            market={selectedMarket}
            unit={displayUnit}
            lang={lang}
          />
          <EmptyState
            title={
              !selectedMarket
                ? "Select a specific Market / APMC in the top bar to view ML forecasts"
                : `ML Forecast not available for ${localizeCrop(selectedCrop, lang)} at ${localizeMarket(selectedMarket, lang)}`
            }
            description="Validated ML price forecasts are currently available for Gujarat pilot crops (Onion, Potato, Tomato across 8 pilot APMCs). Select a pilot crop and specific APMC for 7/14/30-day forecasts."
          />
          {history.length > 0 && (
            <div className="rounded-[12px] border border-[#e5e7eb] bg-[#FFFFFF] p-5 space-y-2">
              <h3 className="text-[15px] font-semibold text-[#1d1d1f]">
                Recent Observed Prices ({activeUnitLabel})
              </h3>
              <div className="divide-y divide-[#e5e7eb]">
                {history.slice(-5).reverse().map((row, idx) => (
                  <div key={`${row.date}-${idx}`} className="py-2 flex justify-between text-[13px]">
                    <span className="text-[#6e6e73]">
                      {row.date} · {row.variety}
                    </span>
                    <span className="font-semibold tabular-nums text-[#1d1d1f]">
                      {formatINR(row.modal_price)} ({formatINR(row.min_price)}–{formatINR(row.max_price)})
                    </span>
                  </div>
                ))}
              </div>
            </div>
          )}
        </section>
      ) : null}
    </div>
  );
}
