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
import { useFarmPrice } from "@/lib/context";
import { apiClient, MandiComparisonResponse } from "@/lib/api";
import { localizeCrop, localizeMarket } from "@/lib/i18n";
import { formatINR } from "@/lib/utils";
import { PageHeader } from "@/components/ds/PageHeader";
import { CropSelector, MarketSelector } from "@/components/ds/Selectors";
import {
  MarketComparisonRow,
  MarketComparisonTable,
} from "@/components/ds/MarketTables";
import { EmptyState, ErrorState, LoadingSkeleton } from "@/components/ds/AlertAndFeedback";
import { Input, Select } from "@/components/ui/input";
import { ChartTooltip } from "@/components/ui/chart-tooltip";
import { Badge } from "@/components/ui/badge";

export function MandiComparison() {
  const {
    lang,
    t,
    selectedCrop,
    setSelectedCrop,
    selectedMarket,
    setSelectedMarket,
    crops,
    markets,
  } = useFarmPrice();

  const [quantity, setQuantity] = useState(25);
  const [vehicle, setVehicle] = useState<"tractor" | "pickup" | "truck">("pickup");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [data, setData] = useState<MandiComparisonResponse | null>(null);
  const [reloadNonce, setReloadNonce] = useState(0);

  useEffect(() => {
    let active = true;
    setLoading(true);
    setError(null);
    apiClient
      .compareMandis({
        crop: selectedCrop,
        origin_market: selectedMarket,
        quantity_quintals: Math.max(1, Number(quantity) || 1),
        vehicle_type: vehicle,
      })
      .then((res) => {
        if (active) setData(res);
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
  }, [selectedCrop, selectedMarket, quantity, vehicle, reloadNonce, t.common.errorLoad]);

  const bestRow = data?.comparisons?.[0] || null;
  const chartData = (data?.comparisons || [])
    .filter((c) => c.estimated_net_value !== null)
    .slice(0, 8)
    .map((c) => ({
      name: localizeMarket(c.market_name, lang),
      net: c.estimated_net_value,
      gross: c.current_price,
    }));

  return (
    <div className="space-y-8">
      <PageHeader
        eyebrow={`${localizeCrop(selectedCrop, lang)} · ${localizeMarket(selectedMarket, lang)}`}
        title={t.mandis.title}
        subtitle={t.mandis.subtitle}
      />

      {/* Comparison Inputs */}
      <section
        aria-label="Mandi comparison parameters"
        className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4 pb-6 border-b border-[#e5e7eb]"
      >
        <CropSelector
          crops={crops}
          value={selectedCrop}
          onChange={setSelectedCrop}
          lang={lang}
          label={t.common.crop}
        />
        <MarketSelector
          markets={markets}
          value={selectedMarket}
          onChange={setSelectedMarket}
          lang={lang}
          label={t.mandis.originMarket}
        />
        <div>
          <label className="block text-[12px] font-medium text-[#6e6e73] mb-1.5">
            {t.mandis.quantity}
          </label>
          <Input
            type="number"
            min={1}
            max={500}
            aria-label={t.mandis.quantity}
            value={quantity}
            onChange={(e) => setQuantity(Number(e.target.value))}
          />
        </div>
        <div>
          <label className="block text-[12px] font-medium text-[#6e6e73] mb-1.5">
            {t.mandis.vehicle}
          </label>
          <Select
            aria-label={t.mandis.vehicle}
            value={vehicle}
            onChange={(e) => setVehicle(e.target.value as "tractor" | "pickup" | "truck")}
          >
            <option value="tractor">{t.mandis.tractor}</option>
            <option value="pickup">{t.mandis.pickup}</option>
            <option value="truck">{t.mandis.truck}</option>
          </Select>
        </div>
      </section>

      {error && (
        <ErrorState
          message={error}
          retryLabel={t.common.retry}
          onRetry={() => setReloadNonce((n) => n + 1)}
        />
      )}

      {loading ? (
        <LoadingSkeleton rows={4} height="h-24" />
      ) : !data || data.comparisons.length === 0 ? (
        <EmptyState title={t.common.noData} />
      ) : (
        <>
          {/* Best Mandi Callout */}
          {bestRow && (
            <section className="rounded-[12px] border border-[#0071e3]/25 bg-[#dbeafe]/55 p-5 flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
              <div className="space-y-1">
                <div className="flex items-center gap-2">
                  <span className="text-[12px] font-semibold uppercase tracking-wider text-[#0066cc]">
                    {t.mandis.bestOption}
                  </span>
                  <Badge tone="success">#{bestRow.ranking}</Badge>
                </div>
                <div className="text-[22px] font-semibold text-[#1d1d1f]">
                  {localizeMarket(bestRow.market_name, lang)} ({bestRow.district})
                </div>
                <p className="text-[13px] text-[#6e6e73]">{t.mandis.breakEvenNote}</p>
              </div>
              <div className="sm:text-right shrink-0">
                <div className="text-[28px] font-semibold tabular-nums text-[#0071e3]">
                  {formatINR(bestRow.estimated_net_value)}
                  <span className="text-[13px] font-normal text-[#6e6e73]"> / {t.common.quintal}</span>
                </div>
                <div className="text-[13px] text-[#1d1d1f] tabular-nums">
                  {t.mandis.netLot}: <strong>{formatINR(bestRow.estimated_net_lot_value)}</strong>
                </div>
              </div>
            </section>
          )}

          {/* Desktop Comparison Table */}
          <div className="hidden md:block">
            <MarketComparisonTable
              entries={data.comparisons}
              lang={lang}
              headers={{
                rank: t.mandis.rank,
                market: t.common.market,
                distance: t.mandis.distance,
                grossPrice: t.mandis.grossPrice,
                expenses: t.mandis.expenses,
                netValue: t.mandis.netValue,
                netLot: t.mandis.netLot,
              }}
            />
          </div>

          {/* Mobile Expandable Comparison Cards */}
          <div className="md:hidden space-y-3">
            {data.comparisons.map((entry) => (
              <MarketComparisonRow key={entry.market_id} entry={entry} lang={lang} />
            ))}
          </div>

          {/* Net Price Comparison Bar Chart */}
          {chartData.length > 0 && (
            <section className="space-y-3 pt-4 border-t border-[#e5e7eb]">
              <h2 className="text-[18px] font-semibold text-[#1d1d1f]">{t.mandis.netValue}</h2>
              <div className="h-72 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart
                    data={chartData}
                    layout="vertical"
                    margin={{ top: 8, right: 20, left: 20, bottom: 4 }}
                  >
                    <CartesianGrid horizontal={false} stroke="#e5e7eb" />
                    <XAxis
                      type="number"
                      tick={{ fontSize: 11, fill: "#6e6e73" }}
                      tickFormatter={(v) => `₹${Number(v).toLocaleString("en-IN")}`}
                    />
                    <YAxis
                      type="category"
                      dataKey="name"
                      width={100}
                      tick={{ fontSize: 12, fill: "#1d1d1f" }}
                    />
                    <Tooltip content={<ChartTooltip />} />
                    <Bar
                      dataKey="net"
                      name={t.mandis.netValue}
                      fill="#0071e3"
                      radius={[0, 6, 6, 0]}
                    />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </section>
          )}

          {/* Limitations */}
          {data.limitations?.length > 0 && (
            <ul className="list-disc pl-5 text-[12px] text-[#6e6e73] space-y-1">
              {data.limitations.map((lim, i) => (
                <li key={i}>{lim}</li>
              ))}
            </ul>
          )}
        </>
      )}
    </div>
  );
}
