"use client";

import React, { useEffect, useState } from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { apiClient, AnomalyItem } from "@/lib/api";
import { useFarmPrice } from "@/lib/context";
import { localizeCrop, localizeMarket } from "@/lib/i18n";
import { formatINR } from "@/lib/utils";
import { PageHeader } from "@/components/ds/PageHeader";
import { CropSelector } from "@/components/ds/Selectors";
import { PriceChangeIndicator } from "@/components/ds/PricePrimitives";
import {
  ArrivalTrend,
  IntelligenceEvent,
  WeatherRiskIndicator,
} from "@/components/ds/IntelligenceBlocks";
import { EmptyState, ErrorState, LoadingSkeleton } from "@/components/ds/AlertAndFeedback";
import { ChartTooltip } from "@/components/ui/chart-tooltip";

const MONTH_SHORT = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];

export function MarketIntelligence() {
  const { lang, t, selectedCrop, setSelectedCrop, crops } = useFarmPrice();
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [cropStats, setCropStats] = useState<Record<string, unknown> | null>(null);
  const [anomalies, setAnomalies] = useState<AnomalyItem[]>([]);
  const [disclaimer, setDisclaimer] = useState<string>("");
  const [reloadNonce, setReloadNonce] = useState(0);

  useEffect(() => {
    let active = true;
    setLoading(true);
    setError(null);
    Promise.all([
      apiClient.getMarketTrends(selectedCrop),
      apiClient.getAnomalies(selectedCrop, undefined, 90),
    ])
      .then(([trends, anom]) => {
        if (!active) return;
        setCropStats(trends.crops?.[selectedCrop] ?? null);
        setDisclaimer(trends.disclaimer ?? "");
        setAnomalies(anom.anomalies || []);
      })
      .catch((err) => {
        if (active) setError(err instanceof Error ? err.message : t.common.errorLoad);
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [selectedCrop, reloadNonce, t.common.errorLoad]);

  const trend = (cropStats?.trend ?? {}) as {
    change_7d_pct?: number;
    change_30d_pct?: number;
    change_90d_pct?: number;
    seasonality?: { monthly_profile?: Array<{ month: number; median_price: number }> };
  };
  const spread = (cropStats?.market_differences ?? {}) as {
    spread_inr?: number;
    spread_pct?: number;
    markets?: Array<{ market: string; modal_price: number; district: string }>;
  };
  const weather = (cropStats?.weather_observations ?? {}) as {
    available?: boolean;
    recent_7d_avg_rain_mm?: number;
    recent_7d_avg_tmax_c?: number;
    observational_note?: string;
  };
  const arrivals = (cropStats?.arrivals_trend ?? {}) as { available?: boolean; note?: string };

  const seasonalData = (trend.seasonality?.monthly_profile || []).map((item) => ({
    ...item,
    monthLabel: MONTH_SHORT[item.month - 1] ?? String(item.month),
  }));

  return (
    <div className="space-y-8">
      <PageHeader
        eyebrow={localizeCrop(selectedCrop, lang)}
        title={t.intelligence.title}
        subtitle={t.intelligence.subtitle}
        actions={
          <CropSelector
            crops={crops}
            value={selectedCrop}
            onChange={setSelectedCrop}
            lang={lang}
            className="min-w-[170px]"
          />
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
      ) : (
        <>
          {/* Trend Overview Strip */}
          <section className="grid grid-cols-1 sm:grid-cols-4 divide-y sm:divide-y-0 sm:divide-x divide-[#e5e7eb] rounded-[12px] border border-[#e5e7eb] bg-[#FFFFFF]">
            <div className="p-4 space-y-1.5">
              <div className="text-[12px] text-[#6e6e73]">{t.intelligence.change7d}</div>
              <PriceChangeIndicator changePct={trend.change_7d_pct} />
            </div>
            <div className="p-4 space-y-1.5">
              <div className="text-[12px] text-[#6e6e73]">{t.intelligence.change30d}</div>
              <PriceChangeIndicator changePct={trend.change_30d_pct} />
            </div>
            <div className="p-4 space-y-1.5">
              <div className="text-[12px] text-[#6e6e73]">{t.intelligence.change90d}</div>
              <PriceChangeIndicator changePct={trend.change_90d_pct} />
            </div>
            <div className="p-4 space-y-1">
              <div className="text-[12px] text-[#6e6e73]">{t.intelligence.spread}</div>
              <div className="text-[20px] font-semibold tabular-nums text-[#1d1d1f]">
                {spread.spread_inr !== undefined ? formatINR(spread.spread_inr) : "—"}
              </div>
              {spread.spread_pct !== undefined && (
                <div className="text-[12px] text-[#6e6e73] tabular-nums">
                  {spread.spread_pct.toFixed(1)}% spread
                </div>
              )}
            </div>
          </section>

          {/* Seasonality Chart */}
          {seasonalData.length > 0 && (
            <section className="space-y-3 pb-8 border-b border-[#e5e7eb]">
              <h2 className="text-[18px] font-semibold text-[#1d1d1f]">
                {t.intelligence.seasonality}
              </h2>
              <div className="h-72 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={seasonalData} margin={{ top: 10, right: 12, left: 0, bottom: 4 }}>
                    <CartesianGrid vertical={false} stroke="#e5e7eb" />
                    <XAxis dataKey="monthLabel" tick={{ fontSize: 12, fill: "#6e6e73" }} />
                    <YAxis
                      tick={{ fontSize: 11, fill: "#6e6e73" }}
                      tickFormatter={(v) => `₹${Number(v).toLocaleString("en-IN")}`}
                      width={62}
                    />
                    <Tooltip content={<ChartTooltip />} />
                    <Bar
                      dataKey="median_price"
                      name={t.prices.modalPrice}
                      fill="#0071e3"
                      radius={[6, 6, 0, 0]}
                    />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </section>
          )}

          {/* Editorial Intelligence Split */}
          <section className="grid grid-cols-1 lg:grid-cols-12 gap-8">
            <div className="lg:col-span-7 space-y-4">
              <h2 className="text-[18px] font-semibold text-[#1d1d1f]">
                {t.intelligence.anomalies}
              </h2>
              {anomalies.length > 0 ? (
                <div className="border-t border-b border-[#e5e7eb] divide-y divide-[#e5e7eb]">
                  {anomalies.map((anom, idx) => (
                    <IntelligenceEvent
                      key={`${anom.market}-${anom.detection_date}-${idx}`}
                      anomaly={anom}
                      lang={lang}
                    />
                  ))}
                </div>
              ) : (
                <EmptyState title={t.dashboard.noAlerts} />
              )}
            </div>

            <div className="lg:col-span-5 space-y-5">
              <WeatherRiskIndicator
                title={t.intelligence.weatherObs}
                available={weather.available}
                rainMm={weather.recent_7d_avg_rain_mm}
                tmaxC={weather.recent_7d_avg_tmax_c}
                note={weather.observational_note}
              />

              <ArrivalTrend
                title={t.intelligence.supplyInfo}
                available={arrivals.available}
                note={arrivals.note}
              />

              {spread.markets && spread.markets.length > 0 && (
                <div className="space-y-2 pt-2">
                  <h3 className="text-[15px] font-semibold text-[#1d1d1f]">
                    {t.intelligence.spread}
                  </h3>
                  <div className="divide-y divide-[#e5e7eb] border-t border-b border-[#e5e7eb]">
                    {spread.markets.slice(0, 6).map((m) => (
                      <div
                        key={m.market}
                        className="py-2.5 flex items-center justify-between text-[14px]"
                      >
                        <div>
                          <div className="font-medium text-[#1d1d1f]">
                            {localizeMarket(m.market, lang)}
                          </div>
                          <div className="text-[12px] text-[#6e6e73]">{m.district}</div>
                        </div>
                        <div className="font-semibold tabular-nums text-[#0071e3]">
                          {formatINR(m.modal_price)}
                        </div>
                      </div>
                    ))}
                  </div>
                </div>
              )}
            </div>
          </section>

          {disclaimer && (
            <p className="text-[12px] text-[#6e6e73] pt-4 border-t border-[#e5e7eb]">
              {disclaimer}
            </p>
          )}
        </>
      )}
    </div>
  );
}
