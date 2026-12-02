"use client";

import React from "react";
import { ArrowDownRight, ArrowRight, ArrowUpRight, Clock } from "lucide-react";
import { cn, formatINR, formatPct } from "@/lib/utils";
import { Badge } from "@/components/ui/badge";

export function PriceDisplay({
  value,
  unit,
  size = "lg",
  className,
}: {
  value: number | null | undefined;
  unit?: string;
  size?: "md" | "lg" | "xl";
  className?: string;
}) {
  const sizeClass =
    size === "xl"
      ? "text-[33px] sm:text-[40px] leading-none"
      : size === "lg"
      ? "text-[28px] sm:text-[32px] leading-tight"
      : "text-[20px] leading-tight";

  return (
    <div className={cn("flex items-baseline gap-2", className)}>
      <span className={cn("font-semibold tabular-nums tracking-tight text-[#1d1d1f]", sizeClass)}>
        {formatINR(value)}
      </span>
      {unit && <span className="text-[13px] text-[#6e6e73]">{unit}</span>}
    </div>
  );
}

export function PriceChangeIndicator({
  changePct,
  periodLabel,
  className,
}: {
  changePct: number | null | undefined;
  periodLabel?: string;
  className?: string;
}) {
  if (changePct === null || changePct === undefined || Number.isNaN(changePct)) {
    return <span className={cn("text-[13px] text-[#6e6e73]", className)}>—</span>;
  }
  const isUp = changePct >= 1.0;
  const isDown = changePct <= -1.0;
  const Icon = isUp ? ArrowUpRight : isDown ? ArrowDownRight : ArrowRight;
  const colorClass = isUp
    ? "text-[#1d7a47] bg-[#eef7f2]"
    : isDown
    ? "text-[#d92d20] bg-[#fef3f2]"
    : "text-[#6e6e73] bg-[#f5f5f7]";

  return (
    <span
      className={cn(
        "inline-flex items-center gap-1 rounded-full px-2.5 py-1 text-[12px] font-medium tabular-nums",
        colorClass,
        className
      )}
    >
      <Icon className="h-3.5 w-3.5" aria-hidden="true" />
      <span>{formatPct(changePct)}</span>
      {periodLabel && <span className="opacity-80 font-normal">({periodLabel})</span>}
    </span>
  );
}

export function DataFreshnessLabel({
  date,
  daysOld,
  isStale,
  freshLabel = "Fresh",
  staleLabel = "Stale",
  className,
}: {
  date?: string | null;
  daysOld?: number | null;
  isStale?: boolean;
  freshLabel?: string;
  staleLabel?: string;
  className?: string;
}) {
  const tone = isStale ? "warning" : "info";
  return (
    <Badge tone={tone} className={className}>
      <Clock className="h-3 w-3" aria-hidden="true" />
      <span className="tabular-nums">
        {date || "—"} · {isStale ? staleLabel : freshLabel}
        {daysOld !== undefined && daysOld !== null ? ` (${daysOld}d)` : ""}
      </span>
    </Badge>
  );
}
