"use client";

import React from "react";
import {
  Area,
  CartesianGrid,
  ComposedChart,
  Legend,
  Line,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { formatINR } from "@/lib/utils";
import { ChartTooltip } from "@/components/ui/chart-tooltip";

export function PriceTrendChart({
  data,
  modalLabel = "Modal Price",
  minLabel = "Min",
  maxLabel = "Max",
  showBounds = true,
  heightClass = "h-72 sm:h-80",
}: {
  data: Array<{ date: string; modal_price: number; min_price?: number | null; max_price?: number | null }>;
  modalLabel?: string;
  minLabel?: string;
  maxLabel?: string;
  showBounds?: boolean;
  heightClass?: string;
}) {
  return (
    <div className={`w-full ${heightClass}`}>
      <ResponsiveContainer width="100%" height="100%">
        <ComposedChart data={data} margin={{ top: 10, right: 12, left: 0, bottom: 4 }}>
          <defs>
            <linearGradient id="agriPriceFill" x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stopColor="#0071e3" stopOpacity={0.14} />
              <stop offset="100%" stopColor="#0071e3" stopOpacity={0.0} />
            </linearGradient>
          </defs>
          <CartesianGrid vertical={false} stroke="#e5e7eb" />
          <XAxis
            dataKey="date"
            tick={{ fontSize: 11, fill: "#6e6e73" }}
            tickLine={false}
            axisLine={{ stroke: "#e5e7eb" }}
            minTickGap={28}
          />
          <YAxis
            tick={{ fontSize: 11, fill: "#6e6e73" }}
            tickLine={false}
            axisLine={false}
            tickFormatter={(v) => `₹${Number(v).toLocaleString("en-IN")}`}
            width={62}
          />
          <Tooltip content={<ChartTooltip />} />
          <Legend wrapperStyle={{ fontSize: "12px", paddingTop: "8px" }} />
          <Area
            type="monotone"
            dataKey="modal_price"
            name={modalLabel}
            stroke="#0071e3"
            strokeWidth={2.5}
            fill="url(#agriPriceFill)"
            dot={false}
            activeDot={{ r: 5, fill: "#0071e3", stroke: "#FFFFFF", strokeWidth: 2 }}
          />
          {showBounds && (
            <>
              <Line
                type="monotone"
                dataKey="max_price"
                name={maxLabel}
                stroke="#6e6e73"
                strokeWidth={1.2}
                strokeDasharray="4 4"
                dot={false}
              />
              <Line
                type="monotone"
                dataKey="min_price"
                name={minLabel}
                stroke="#A5B2AA"
                strokeWidth={1.2}
                strokeDasharray="4 4"
                dot={false}
              />
            </>
          )}
        </ComposedChart>
      </ResponsiveContainer>
    </div>
  );
}

export function ForecastChart({
  data,
  currentPrice,
  predictedLabel = "Forecast",
  lowerLabel = "Lower Bound",
  upperLabel = "Upper Bound",
  historicalLabel = "Observed",
}: {
  data: Array<{
    label: string;
    observed?: number | null;
    predicted?: number | null;
    lower?: number | null;
    upper?: number | null;
  }>;
  currentPrice: number;
  predictedLabel?: string;
  lowerLabel?: string;
  upperLabel?: string;
  historicalLabel?: string;
}) {
  return (
    <div className="h-72 sm:h-80 w-full">
      <ResponsiveContainer width="100%" height="100%">
        <ComposedChart data={data} margin={{ top: 12, right: 16, left: 0, bottom: 8 }}>
          <defs>
            <linearGradient id="forecastIntervalFill" x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stopColor="#0071e3" stopOpacity={0.18} />
              <stop offset="100%" stopColor="#dbeafe" stopOpacity={0.35} />
            </linearGradient>
          </defs>
          <CartesianGrid vertical={false} stroke="#e5e7eb" />
          <XAxis
            dataKey="label"
            tick={{ fontSize: 11, fill: "#6e6e73" }}
            tickLine={false}
            axisLine={{ stroke: "#e5e7eb" }}
          />
          <YAxis
            tick={{ fontSize: 11, fill: "#6e6e73" }}
            tickLine={false}
            axisLine={false}
            domain={["auto", "auto"]}
            tickFormatter={(v) => `₹${Number(v).toLocaleString("en-IN")}`}
            width={62}
          />
          <Tooltip content={<ChartTooltip />} />
          <Legend wrapperStyle={{ fontSize: "12px", paddingTop: "8px" }} />
          <ReferenceLine y={currentPrice} stroke="#6e6e73" strokeDasharray="3 3" />
          <Area
            type="monotone"
            dataKey="upper"
            name={upperLabel}
            fill="url(#forecastIntervalFill)"
            stroke="#0071e3"
            strokeOpacity={0.35}
            strokeDasharray="4 4"
            connectNulls
          />
          <Area
            type="monotone"
            dataKey="lower"
            name={lowerLabel}
            fill="#FFFFFF"
            stroke="#0071e3"
            strokeOpacity={0.35}
            strokeDasharray="4 4"
            connectNulls
          />
          <Line
            type="monotone"
            dataKey="observed"
            name={historicalLabel}
            stroke="#1d1d1f"
            strokeWidth={2.2}
            dot={{ r: 3, fill: "#1d1d1f" }}
            connectNulls
          />
          <Line
            type="monotone"
            dataKey="predicted"
            name={predictedLabel}
            stroke="#0071e3"
            strokeWidth={2.5}
            strokeDasharray="6 4"
            dot={{ r: 5, fill: "#FFFFFF", stroke: "#0071e3", strokeWidth: 2.5 }}
            connectNulls
          />
        </ComposedChart>
      </ResponsiveContainer>
    </div>
  );
}

export function PredictionInterval({
  lower,
  predicted,
  upper,
  nominalCoverage,
  empiricalCoverage,
}: {
  lower: number;
  predicted: number;
  upper: number;
  nominalCoverage?: number;
  empiricalCoverage?: number | null;
}) {
  const span = Math.max(1, upper - lower);
  const markerPct = Math.min(96, Math.max(4, ((predicted - lower) / span) * 100));

  return (
    <div className="space-y-2">
      <div className="flex items-center justify-between text-[13px] tabular-nums">
        <span className="text-[#6e6e73]">{formatINR(lower)}</span>
        <span className="font-semibold text-[#1d1d1f]">{formatINR(predicted)}</span>
        <span className="text-[#6e6e73]">{formatINR(upper)}</span>
      </div>
      <div className="relative h-2.5 w-full rounded-full bg-[#dbeafe]">
        <div
          className="absolute top-1/2 -translate-y-1/2 h-3.5 w-3.5 rounded-full bg-[#0071e3] border-2 border-[#FFFFFF]"
          style={{ left: `calc(${markerPct}% - 7px)` }}
        />
      </div>
      <div className="flex flex-wrap justify-between gap-2 text-[12px] text-[#6e6e73]">
        <span>
          Target interval coverage: {nominalCoverage ? `${Math.round(nominalCoverage * 100)}%` : "80%"}
        </span>
        {empiricalCoverage !== null && empiricalCoverage !== undefined && (
          <span>Recent empirical coverage: {Math.round(empiricalCoverage * 100)}%</span>
        )}
      </div>
    </div>
  );
}

