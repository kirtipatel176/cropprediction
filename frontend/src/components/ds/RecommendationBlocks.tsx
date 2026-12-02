"use client";

import React from "react";
import { formatINR } from "@/lib/utils";
import { Badge } from "@/components/ui/badge";

export function RecommendationSummary({
  actionLabel,
  explanation,
  driverSummary,
  riskLevel,
  limitations,
  riskLabel = "Risk",
}: {
  actionLabel: string;
  explanation: string;
  driverSummary?: string;
  riskLevel: string;
  limitations?: string[];
  riskLabel?: string;
}) {
  const tone = riskLevel === "low" ? "success" : riskLevel === "high" ? "danger" : "warning";
  return (
    <div className="rounded-[12px] border border-[#0071e3]/25 bg-[#dbeafe]/55 p-5 space-y-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="text-[20px] font-semibold text-[#1d1d1f]">{actionLabel}</div>
        <Badge tone={tone}>
          {riskLabel}: {riskLevel}
        </Badge>
      </div>
      <p className="text-[15px] text-[#1d1d1f] leading-[22px]">{explanation}</p>
      {driverSummary && (
        <p className="text-[13px] text-[#6e6e73] border-t border-[#e5e7eb] pt-2.5">
          {driverSummary}
        </p>
      )}
      {limitations && limitations.length > 0 && (
        <ul className="list-disc pl-5 text-[12px] text-[#6e6e73] space-y-1 pt-1">
          {limitations.map((lim, i) => (
            <li key={i}>{lim}</li>
          ))}
        </ul>
      )}
    </div>
  );
}

export function RecommendationScenario({
  title,
  scenario,
  accent = "neutral",
}: {
  title: string;
  scenario: Record<string, number> | null | undefined;
  accent?: "neutral" | "positive" | "negative";
}) {
  if (!scenario) return null;
  const valColor =
    accent === "positive"
      ? "text-[#1d7a47]"
      : accent === "negative"
      ? "text-[#d92d20]"
      : "text-[#1d1d1f]";

  return (
    <div className="rounded-[12px] border border-[#e5e7eb] bg-[#FFFFFF] p-4 space-y-2 text-[13px]">
      <div className="text-[12px] font-medium text-[#6e6e73]">{title}</div>
      <div className={`text-[22px] font-semibold tabular-nums ${valColor}`}>
        {formatINR(scenario.future_net_value_lot)}
      </div>
      <div className="text-[12px] text-[#6e6e73] tabular-nums space-y-0.5 pt-2 border-t border-[#e5e7eb]">
        <div className="flex justify-between">
          <span>Gross sale value</span>
          <span>{formatINR(scenario.gross_selling_value_lot)}</span>
        </div>
        <div className="flex justify-between">
          <span>− Storage</span>
          <span className="text-[#d92d20]">−{formatINR(scenario.storage_expenses_lot)}</span>
        </div>
        <div className="flex justify-between">
          <span>− Selling &amp; transport</span>
          <span className="text-[#d92d20]">−{formatINR(scenario.future_selling_expenses_lot)}</span>
        </div>
        <div className="flex justify-between">
          <span>− Est. spoilage</span>
          <span className="text-[#d92d20]">−{formatINR(scenario.expected_spoilage_loss_lot)}</span>
        </div>
      </div>
    </div>
  );
}

