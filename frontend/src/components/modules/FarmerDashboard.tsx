"use client";

import React, { useEffect, useMemo, useState } from "react";
import Link from "next/link";
import { ArrowRight, MessageSquare } from "lucide-react";
import { useFarmPrice } from "@/lib/context";
import { AnomalyItem, apiClient, ForecastResponse, PriceItem } from "@/lib/api";
import {
  localizeCrop,
  localizeMarket,
  RELIABILITY_LABELS,
} from "@/lib/i18n";
import { formatINR } from "@/lib/utils";
import { PageHeader } from "@/components/ds/PageHeader";
import { DateRangeSelector } from "@/components/ds/Selectors";
import {
  DataFreshnessLabel,
  PriceChangeIndicator,
  PriceDisplay,
} from "@/components/ds/PricePrimitives";
import { PredictionInterval, PriceTrendChart } from "@/components/ds/Charts";
import {
  IntelligenceEvent,
  WeatherRiskIndicator,
} from "@/components/ds/IntelligenceBlocks";
import { RecommendationSummary } from "@/components/ds/RecommendationBlocks";
import { EmptyState, ErrorState, LoadingSkeleton } from "@/components/ds/AlertAndFeedback";
import { AiMarketExplainer } from "@/components/ds/AiMarketExplainer";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { getUnitLabel } from "@/lib/units";

function computeDateWindow(
  days: number,
  anchorDate?: string
): { start_date: string; end_date: string } {
  const parsed = anchorDate ? new Date(`${anchorDate}T00:00:00Z`) : new Date();
  const end = Number.isNaN(parsed.getTime()) ? new Date() : parsed;
  const start = new Date(end);
  start.setUTCDate(end.getUTCDate() - Math.max(1, days));
  return {
    start_date: start.toISOString().slice(0, 10),
    end_date: end.toISOString().slice(0, 10),
  };
}

export function FarmerDashboard() {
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
  const [rangeDays, setRangeDays] = useState(30);
  const [customStartDate, setCustomStartDate] = useState("");
  const [customEndDate, setCustomEndDate] = useState("");
  const [activeWindow, setActiveWindow] = useState<{ start_date: string; end_date: string } | null>(
    null
  );
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [latestItems, setLatestItems] = useState<PriceItem[]>([]);
  const [history, setHistory] = useState<PriceItem[]>([]);
  const [historySummary, setHistorySummary] = useState<Record<string, string | number | null>>({});
  const [forecast, setForecast] = useState<ForecastResponse | null>(null);
  const [anomalies, setAnomalies] = useState<AnomalyItem[]>([]);
  const [reloadNonce, setReloadNonce] = useState(0);

  const activeUnitLabel = getUnitLabel(displayUnit, lang);
  const locationLabel = selectedMarket
    ? localizeMarket(selectedMarket, lang)
    : selectedDistrict
    ? `${selectedDistrict}${selectedState ? `, ${selectedState}` : ""}`
    : selectedState || "All India";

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

    Promise.all([
      apiClient.getLatestPrices({
        crop: selectedCrop,
        state: selectedState || undefined,
        district: selectedDistrict || undefined,
        market: selectedMarket || undefined,
        unit: displayUnit,
        page: 1,
        page_size: 10,
      }),
      selectedMarket && isForecastEligible
        ? apiClient
            .getForecast({
              crop: selectedCrop,
              market: selectedMarket,
              horizon_days: 7,
              include_all_horizons: true,
              unit: displayUnit,
            })
            .catch(() => null)
        : Promise.resolve(null),
      apiClient
        .getAnomalies(selectedCrop, selectedMarket || undefined, 90)
        .catch(() => ({ count: 0, anomalies: [] })),
    ])
      .then(async ([latestRes, fcRes, anomRes]) => {
        if (!active) return;
        const latestList = latestRes.items || [];
        setLatestItems(latestList);
        setForecast(fcRes);
        setAnomalies(anomRes.anomalies || []);

        const anchorDate = fcRes?.data_date || latestList[0]?.date;
        const win =
          rangeDays === -1 && customStartDate && customEndDate
            ? { start_date: customStartDate, end_date: customEndDate }
            : computeDateWindow(rangeDays > 0 ? rangeDays : 30, anchorDate);
        setActiveWindow(win);

        const histRes = await apiClient
          .getPriceHistory({
            crop: selectedCrop,
            state: selectedState || undefined,
            district: selectedDistrict || undefined,
            market: selectedMarket || undefined,
            start_date: win.start_date,
            end_date: win.end_date,
            unit: displayUnit,
            sort_dir: "desc",
            limit: 2000,
          })
          .catch(() => ({
            items: [] as PriceItem[],
            summary: {} as Record<string, string | number | null>,
          }));

        if (!active) return;
        const sortedHist = [...(histRes.items || [])].sort((a, b) =>
          a.date.localeCompare(b.date)
        );
        setHistory(sortedHist);
        setHistorySummary(histRes.summary || {});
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
  }, [
    selectedCrop,
    selectedState,
    selectedDistrict,
    selectedMarket,
    displayUnit,
    rangeDays,
    customStartDate,
    customEndDate,
    crops,
    reloadNonce,
    t.common.errorLoad,
  ]);

  const currentMarketRow = useMemo(() => {
    if (!selectedMarket) return latestItems[0];
    return latestItems.find(
      (item) => item.market.toLowerCase() === selectedMarket.toLowerCase()
    );
  }, [latestItems, selectedMarket]);

  const periodMinPrice = useMemo(() => {
    const sumMin = Number(historySummary?.min_modal_price ?? historySummary?.min_price);
    if (Number.isFinite(sumMin) && sumMin > 0) return sumMin;
    const vals = history
      .map((h) => h.min_price ?? h.modal_price)
      .filter((v): v is number => v !== null && v !== undefined && Number.isFinite(v));
    if (vals.length > 0) return Math.min(...vals);
    return currentMarketRow?.min_price ?? null;
  }, [historySummary, history, currentMarketRow]);

  const periodMaxPrice = useMemo(() => {
    const sumMax = Number(historySummary?.max_modal_price ?? historySummary?.max_price);
    if (Number.isFinite(sumMax) && sumMax > 0) return sumMax;
    const vals = history
      .map((h) => h.max_price ?? h.modal_price)
      .filter((v): v is number => v !== null && v !== undefined && Number.isFinite(v));
    if (vals.length > 0) return Math.max(...vals);
    return currentMarketRow?.max_price ?? null;
  }, [historySummary, history, currentMarketRow]);

  const latestPeriodRow = history.length > 0 ? history[history.length - 1] : undefined;
  const currentModal =
    forecast?.current_price ??
    latestPeriodRow?.modal_price ??
    currentMarketRow?.modal_price ??
    null;
  const changePct7d = useMemo(() => {
    if (history.length >= 8) {
      const latest = history[history.length - 1]?.modal_price;
      const prev = history[Math.max(0, history.length - 8)]?.modal_price;
      if (latest && prev) return ((latest - prev) / prev) * 100;
    }
    return forecast?.expected_change_pct ?? null;
  }, [history, forecast]);

  const directionInfo = useMemo(() => {
    const pct = forecast?.expected_change_pct ?? 0;
    if (pct >= 1.5) return { label: t.dashboard.upward, tone: "success" as const };
    if (pct <= -1.5) return { label: t.dashboard.downward, tone: "danger" as const };
    return { label: t.dashboard.sideways, tone: "neutral" as const };
  }, [forecast, t.dashboard]);

  const reliabilityText =
    RELIABILITY_LABELS[forecast?.reliability || "medium"]?.[lang] ||
    forecast?.reliability ||
    "Medium";

  const horizonRows = useMemo(() => {
    const hMap = forecast?.horizons || {};
    return [7, 14, 30].map((d) => ({
      days: d,
      label:
        d === 7
          ? t.forecast.horizon7
          : d === 14
          ? t.forecast.horizon14
          : t.forecast.horizon30,
      item: hMap[String(d)] || (d === 7 ? forecast : null),
    }));
  }, [forecast, t.forecast]);

  const quickSummary = useMemo(() => {
    if (!forecast) {
      return {
        action: t.dashboard.openDecisionTool,
        explanation: t.common.disclaimer,
        risk: "medium",
      };
    }
    if (forecast.expected_change_pct >= 2.0) {
      return {
        action:
          lang === "gu"
            ? "બજાર વધારા તરફ — ગણતરી તપાસો"
            : lang === "hi"
            ? "बाजार बढ़त की ओर — सलाह जांचें"
            : "Upward signal — review holding math",
        explanation:
          lang === "gu"
            ? `૭ દિવસનો મોડેલ અંદાજ ${formatINR(forecast.predicted_price)} છે, પરંતુ સંગ્રહ અને બગાડ ખર્ચ બાદ ચોખ્ખો ફાયદો નિર્ણય સહાયમાં ચકાસો.`
            : lang === "hi"
            ? `7 दिन का मॉडल अनुमान ${formatINR(forecast.predicted_price)} है, लेकिन भंडारण और नुकसान घटाकर शुद्ध लाभ जांचें।`
            : `7-day model midpoint is ${formatINR(forecast.predicted_price)}. Check storage and spoilage math before holding.`,
        risk: forecast.risk_level,
      };
    }
    return {
      action:
        lang === "gu"
          ? "નજીકની મંડી અને ખર્ચ સરખાવો"
          : lang === "hi"
          ? "नज़दीकी मंडी और खर्च तुलना करें"
          : "Compare nearby mandis before selling",
      explanation:
        lang === "gu"
          ? `હાલનો ભાવ ${formatINR(forecast.current_price)} અને ૭-દિવસ અંદાજ ${formatINR(forecast.predicted_price)} વચ્ચે મર્યાદિત ફેરફાર છે.`
          : lang === "hi"
          ? `वर्तमान भाव ${formatINR(forecast.current_price)} और 7-दिन अनुमान ${formatINR(forecast.predicted_price)} के बीच सीमित अंतर है।`
          : `7-day expected shift from ${formatINR(forecast.current_price)} to ${formatINR(forecast.predicted_price)} is modest; transport comparison may matter more.`,
      risk: forecast.risk_level,
    };
  }, [forecast, lang, t.common.disclaimer, t.dashboard.openDecisionTool]);

  return (
    <div className="space-y-8">
      <PageHeader
        eyebrow={`${t.dashboard.greeting} · ${localizeCrop(selectedCrop, lang)} · ${locationLabel}`}
        title={t.dashboard.title}
        subtitle={t.dashboard.subtitle}
        actions={
          <>
            <Link href="/assistant">
              <Button variant="outline" size="sm">
                <MessageSquare className="h-4 w-4 mr-1.5" aria-hidden="true" />
                {t.nav.assistant}
              </Button>
            </Link>
            <Link href="/advice">
              <Button size="sm">
                <span>{t.dashboard.openDecisionTool}</span>
                <ArrowRight className="h-4 w-4 ml-1.5" aria-hidden="true" />
              </Button>
            </Link>
          </>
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
        <LoadingSkeleton rows={4} height="h-32" />
      ) : (
        <>
          {/* Apple-Style Hero Market Snapshot */}
          <section
            aria-label="Current price and 7-day forecast summary"
            className="grid grid-cols-1 lg:grid-cols-12 gap-6 rounded-2xl border border-[#e5e7eb] bg-[#FFFFFF] p-6 shadow-[0_1px_2px_rgba(0,0,0,0.03)]"
          >
            <div className="lg:col-span-6 space-y-3">
              <div className="flex flex-wrap items-center gap-2">
                <span className="text-[12px] font-medium uppercase tracking-wider text-[#6e6e73]">
                  {t.dashboard.currentModalPrice}
                </span>
                <DataFreshnessLabel
                  date={forecast?.data_date || currentMarketRow?.date}
                  daysOld={forecast?.days_since_update ?? currentMarketRow?.days_since_update}
                  isStale={
                    forecast?.is_stale ??
                    (currentMarketRow?.freshness_status
                      ? currentMarketRow.freshness_status !== "fresh"
                      : false)
                  }
                  freshLabel={t.common.fresh}
                  staleLabel={t.common.stale}
                />
              </div>

              <PriceDisplay
                value={currentModal}
                unit={currentMarketRow?.display_unit || activeUnitLabel}
                size="xl"
              />

              <div className="flex flex-wrap items-center gap-3 pt-1">
                <PriceChangeIndicator changePct={changePct7d} periodLabel="7d" />
                {(periodMinPrice !== null || periodMaxPrice !== null) && (
                  <span className="text-[13px] text-[#6e6e73] tabular-nums">
                    {t.prices.minPrice}: {formatINR(periodMinPrice)} ·{" "}
                    {t.prices.maxPrice}: {formatINR(periodMaxPrice)}
                  </span>
                )}
              </div>
            </div>

            <div className="lg:col-span-6 lg:border-l lg:border-[#e5e7eb] lg:pl-8 space-y-4">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <span className="text-[12px] font-medium uppercase tracking-wider text-[#6e6e73]">
                  {t.dashboard.forecast7d}
                </span>
                <div className="flex flex-wrap items-center gap-2">
                  <Badge tone={directionInfo.tone}>{directionInfo.label}</Badge>
                  <Badge tone="neutral">
                    {t.dashboard.reliability}: {reliabilityText}
                  </Badge>
                </div>
              </div>

              <div className="flex flex-wrap items-baseline justify-between gap-3">
                <PriceDisplay
                  value={forecast?.predicted_price}
                  unit={activeUnitLabel}
                  size="lg"
                />
                {forecast && (
                  <PriceChangeIndicator changePct={forecast.expected_change_pct} />
                )}
              </div>

              {forecast && (
                <PredictionInterval
                  lower={forecast.lower_prediction_bound}
                  predicted={forecast.predicted_price}
                  upper={forecast.upper_prediction_bound}
                  nominalCoverage={forecast.nominal_coverage}
                  empiricalCoverage={forecast.empirical_coverage}
                />
              )}
            </div>
          </section>

          {/* Interactive Price Trend Chart */}
          <section className="space-y-4 rounded-2xl border border-[#e5e7eb] bg-[#FFFFFF] p-6 shadow-[0_1px_2px_rgba(0,0,0,0.03)]">
            <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
              <div>
                <h2 className="text-[18px] font-semibold text-[#1d1d1f]">
                  {t.dashboard.priceTrend}
                </h2>
                <p className="text-[13px] text-[#6e6e73]">
                  {localizeCrop(selectedCrop, lang)} · {locationLabel} · {activeUnitLabel}
                  {activeWindow
                    ? ` · ${activeWindow.start_date} → ${activeWindow.end_date}`
                    : ""}
                </p>
              </div>
              <div className="flex flex-wrap items-center gap-2">
                <DateRangeSelector
                  value={rangeDays}
                  onChange={setRangeDays}
                  options={[
                    { days: 7, label: t.prices.range7 },
                    { days: 15, label: "15D" },
                    { days: 30, label: t.prices.range30 },
                    { days: 90, label: t.prices.range90 },
                    { days: 365, label: t.prices.range365 },
                    { days: -1, label: "Custom" },
                  ]}
                />
                {rangeDays === -1 && (
                  <div className="flex items-center gap-1.5">
                    <Input
                      type="date"
                      aria-label="Start date"
                      value={customStartDate}
                      onChange={(e) => setCustomStartDate(e.target.value)}
                      className="h-8 text-[12px] w-36"
                    />
                    <span className="text-[12px] text-[#6e6e73]">to</span>
                    <Input
                      type="date"
                      aria-label="End date"
                      value={customEndDate}
                      onChange={(e) => setCustomEndDate(e.target.value)}
                      className="h-8 text-[12px] w-36"
                    />
                  </div>
                )}
              </div>
            </div>

            {history.length > 0 ? (
              <PriceTrendChart
                data={history.map((h) => ({
                  date: h.date,
                  modal_price: h.modal_price,
                  min_price: h.min_price,
                  max_price: h.max_price,
                }))}
                modalLabel={t.prices.modalPrice}
                minLabel={t.prices.minPrice}
                maxLabel={t.prices.maxPrice}
              />
            ) : (
              <p className="text-[14px] text-[#6e6e73] py-8">{t.common.noData}</p>
            )}
          </section>

          {/* 7 / 14 / 30 Day Forecast Overview Strip */}
          <section className="space-y-4 pb-8 border-b border-[#e5e7eb]">
            <div className="flex items-center justify-between">
              <h2 className="text-[18px] font-semibold text-[#1d1d1f]">
                {t.dashboard.forecastOverview}
              </h2>
              <Link
                href="/forecast"
                className="text-[13px] font-medium text-[#0071e3] hover:underline inline-flex items-center gap-1"
              >
                <span>{t.nav.forecast}</span>
                <ArrowRight className="h-3.5 w-3.5" />
              </Link>
            </div>

            <div className="grid grid-cols-1 md:grid-cols-3 divide-y md:divide-y-0 md:divide-x divide-[#e5e7eb] rounded-[12px] border border-[#e5e7eb] bg-[#FFFFFF]">
              {horizonRows.map((h) => (
                <div key={h.days} className="p-4 sm:p-5 space-y-1.5">
                  <div className="flex items-center justify-between">
                    <span className="text-[13px] font-medium text-[#6e6e73]">{h.label}</span>
                    {h.item && <PriceChangeIndicator changePct={h.item.expected_change_pct} />}
                  </div>
                  <div className="text-[22px] font-semibold tabular-nums text-[#1d1d1f]">
                    {h.item ? formatINR(h.item.predicted_price) : "—"}
                  </div>
                  <div className="text-[12px] text-[#6e6e73] tabular-nums">
                    {h.item
                      ? `${t.dashboard.predictedRange}: ${formatINR(h.item.lower_prediction_bound)} – ${formatINR(h.item.upper_prediction_bound)}`
                      : t.common.noData}
                  </div>
                </div>
              ))}
            </div>
          </section>

          {/* Intelligence & Recommendation Split */}
          <section className="grid grid-cols-1 lg:grid-cols-12 gap-8">
            <div className="lg:col-span-7 space-y-6">
              <div>
                <div className="flex items-center justify-between mb-2">
                  <h2 className="text-[18px] font-semibold text-[#1d1d1f]">
                    {t.dashboard.importantAlerts}
                  </h2>
                  <Link
                    href="/intelligence"
                    className="text-[13px] font-medium text-[#0071e3] hover:underline"
                  >
                    {t.nav.intelligence}
                  </Link>
                </div>
                {anomalies.length > 0 ? (
                  <div className="divide-y divide-[#e5e7eb] border-t border-b border-[#e5e7eb]">
                    {anomalies.slice(0, 3).map((anom, idx) => (
                      <IntelligenceEvent key={`${anom.market}-${idx}`} anomaly={anom} lang={lang} />
                    ))}
                  </div>
                ) : (
                  <p className="text-[14px] text-[#6e6e73] py-4 border-t border-[#e5e7eb]">
                    {t.dashboard.noAlerts}
                  </p>
                )}
              </div>

              {/* Recent APMC Updates — Strictly Location-Aware */}
              <div>
                <div className="flex items-center justify-between mb-3">
                  <div>
                    <h2 className="text-[18px] font-semibold text-[#1d1d1f]">
                      {t.dashboard.recentUpdates}
                    </h2>
                    <p className="text-[12px] text-[#6e6e73]">
                      {selectedMarket
                        ? localizeMarket(selectedMarket, lang)
                        : selectedDistrict
                        ? `${selectedDistrict}, ${selectedState}`
                        : selectedState || "All India"}{" "}
                      · {localizeCrop(selectedCrop, lang)} · {activeUnitLabel}
                    </p>
                  </div>
                  <Link
                    href="/prices"
                    className="text-[13px] font-medium text-[#0071e3] hover:underline"
                  >
                    {t.nav.prices}
                  </Link>
                </div>
                {latestItems.length > 0 ? (
                  <div className="divide-y divide-[#e5e7eb] border-t border-b border-[#e5e7eb]">
                    {latestItems.slice(0, 6).map((item, idx) => (
                      <div
                        key={`${item.market_id || item.market}-${item.variety}-${item.grade || idx}`}
                        className="py-3 flex items-center justify-between gap-3 text-[14px]"
                      >
                        <div className="min-w-0 space-y-0.5">
                          <div className="flex flex-wrap items-center gap-1.5">
                            <span className="font-medium text-[#1d1d1f] truncate">
                              {localizeMarket(item.market, lang)}
                            </span>
                            {item.freshness_status && (
                              <Badge
                                tone={
                                  item.freshness_status === "fresh"
                                    ? "success"
                                    : item.freshness_status === "aging"
                                    ? "warning"
                                    : "neutral"
                                }
                              >
                                {item.freshness_status}
                              </Badge>
                            )}
                          </div>
                          <div className="text-[12px] text-[#6e6e73] truncate">
                            {[item.district, item.state].filter(Boolean).join(", ")} ·{" "}
                            {item.variety}
                            {item.grade ? ` (${item.grade})` : ""} · {item.date}
                            {item.source_name ? ` · ${item.source_name}` : ""}
                          </div>
                        </div>
                        <div className="text-right tabular-nums shrink-0 space-y-0.5">
                          <div className="font-semibold text-[#1d1d1f]">
                            {formatINR(item.modal_price)}{" "}
                            <span className="text-[11px] font-normal text-[#6e6e73]">
                              {item.display_unit || activeUnitLabel}
                            </span>
                          </div>
                          <div className="text-[11px] text-[#6e6e73] flex items-center justify-end gap-2">
                            <span>
                              {formatINR(item.min_price)}–{formatINR(item.max_price)}
                            </span>
                            {item.price_change_pct !== null &&
                              item.price_change_pct !== undefined && (
                                <span
                                  className={
                                    item.price_change_pct > 0
                                      ? "text-[#1d7a47]"
                                      : item.price_change_pct < 0
                                      ? "text-[#d92d20]"
                                      : ""
                                  }
                                >
                                  {item.price_change_pct > 0 ? "+" : ""}
                                  {item.price_change_pct.toFixed(1)}%
                                </span>
                              )}
                          </div>
                        </div>
                      </div>
                    ))}
                  </div>
                ) : (
                  <EmptyState
                    title={t.common.noData}
                    description={`No recent ${selectedCrop} market updates found for ${
                      selectedMarket || selectedDistrict || selectedState || "India"
                    }.`}
                  />
                )}
              </div>
            </div>

            <div className="lg:col-span-5 space-y-5">
              <AiMarketExplainer
                crop={selectedCrop}
                state={selectedState}
                district={selectedDistrict}
                market={selectedMarket}
                unit={displayUnit}
                lang={lang}
              />
              <div>
                <h2 className="text-[18px] font-semibold text-[#1d1d1f] mb-3">
                  {t.dashboard.recommendation}
                </h2>
                <RecommendationSummary
                  actionLabel={quickSummary.action}
                  explanation={quickSummary.explanation}
                  riskLevel={quickSummary.risk}
                  riskLabel={t.advice.riskLevel}
                  limitations={[t.forecast.notGuaranteed]}
                />
              </div>

              <WeatherRiskIndicator
                title={t.intelligence.weatherObs}
                available={currentMarketRow?.rain_mm !== null || currentMarketRow?.temperature_max !== null}
                rainMm={currentMarketRow?.rain_mm ?? undefined}
                tmaxC={currentMarketRow?.temperature_max ?? undefined}
              />
            </div>
          </section>
        </>
      )}
    </div>
  );
}
