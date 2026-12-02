"use client";

import React from "react";
import { CloudRain, Package, TrendingUp } from "lucide-react";
import { AnomalyItem } from "@/lib/api";
import { Lang, localizeMarket } from "@/lib/i18n";
import { formatINR, formatPct } from "@/lib/utils";
import { Badge } from "@/components/ui/badge";

export function IntelligenceEvent({
  anomaly,
  lang,
}: {
  anomaly: AnomalyItem;
  lang: Lang;
}) {
  const tone =
    anomaly.severity === "high" || anomaly.severity === "critical" ? "danger" : "warning";
  return (
    <article className="py-4 border-b border-[#e5e7eb] last:border-b-0 space-y-1.5">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex flex-wrap items-center gap-2">
          <span className="text-[15px] font-semibold text-[#1d1d1f]">
            {localizeMarket(anomaly.market, lang)} · {anomaly.anomaly_type.replaceAll("_", " ")}
          </span>
          <Badge tone={tone}>{formatPct(anomaly.deviation_percentage)}</Badge>
          <Badge tone="neutral">{anomaly.classification}</Badge>
        </div>
        <span className="text-[12px] text-[#6e6e73] tabular-nums">{anomaly.detection_date}</span>
      </div>
      <p className="text-[14px] text-[#1d1d1f] leading-[20px]">{anomaly.explanation}</p>
      <p className="text-[12px] text-[#6e6e73] tabular-nums">
        Observed: {formatINR(anomaly.observed_price)} · Expected norm:{" "}
        {formatINR(anomaly.expected_price_range?.low)}–{formatINR(anomaly.expected_price_range?.high)}
      </p>
    </article>
  );
}

export function WeatherRiskIndicator({
  available,
  rainMm,
  tmaxC,
  note,
  title,
}: {
  available?: boolean;
  rainMm?: number;
  tmaxC?: number;
  note?: string;
  title: string;
}) {
  const elevatedRain = (rainMm ?? 0) >= 10;
  return (
    <div className="rounded-[12px] bg-[#f5f5f7] border border-[#e5e7eb] p-4 space-y-2">
      <div className="flex items-center justify-between gap-2">
        <div className="flex items-center gap-2 text-[14px] font-semibold text-[#1d1d1f]">
          <CloudRain className="h-4 w-4 text-[#0071e3]" aria-hidden="true" />
          <span>{title}</span>
        </div>
        {available && (
          <Badge tone={elevatedRain ? "warning" : "neutral"}>
            {elevatedRain ? "Elevated Rain" : "Normal Conditions"}
          </Badge>
        )}
      </div>
      {available && (
        <p className="text-[14px] text-[#1d1d1f] tabular-nums">
          7d avg rainfall: <strong>{rainMm ?? 0} mm</strong> · Max temp:{" "}
          <strong>{tmaxC ?? "—"}°C</strong>
        </p>
      )}
      <p className="text-[12px] text-[#6e6e73] leading-[18px]">
        {note || "Observational weather context only; does not establish price causation."}
      </p>
    </div>
  );
}

export function ArrivalTrend({
  available,
  note,
  title,
  changePct,
}: {
  available?: boolean;
  note?: string;
  title: string;
  changePct?: number | null;
}) {
  return (
    <div className="rounded-[12px] bg-[#f5f5f7] border border-[#e5e7eb] p-4 space-y-2">
      <div className="flex items-center justify-between gap-2">
        <div className="flex items-center gap-2 text-[14px] font-semibold text-[#1d1d1f]">
          <Package className="h-4 w-4 text-[#0071e3]" aria-hidden="true" />
          <span>{title}</span>
        </div>
        <Badge tone={available ? "success" : "neutral"}>
          <TrendingUp className="h-3 w-3" aria-hidden="true" />
          <span>{available ? formatPct(changePct) : "Archive Unavailable"}</span>
        </Badge>
      </div>
      <p className="text-[13px] text-[#6e6e73] leading-[18px]">
        {note || "Arrival volume is not reported in the current historical archive."}
      </p>
    </div>
  );
}

