"use client";

import React from "react";
import { formatINR } from "@/lib/utils";

interface TooltipPayloadItem {
  name?: string;
  value?: number;
  color?: string;
}

export function ChartTooltip({
  active,
  payload,
  label,
}: {
  active?: boolean;
  payload?: TooltipPayloadItem[];
  label?: string | number;
}) {
  if (!active || !payload || payload.length === 0) {
    return null;
  }

  return (
    <div className="rounded-[10px] border border-[#e5e7eb] bg-[#ffffff]/95 backdrop-blur-sm px-3.5 py-2.5 shadow-[0_4px_12px_rgba(29,29,31,0.06)]">
      {label !== undefined && (
        <div className="text-[12px] font-medium text-[#6e6e73] mb-1.5 tabular-nums">{label}</div>
      )}
      <div className="space-y-1">
        {payload.map((entry, idx) => (
          <div key={idx} className="flex items-center justify-between gap-4 text-[13px]">
            <span className="flex items-center gap-1.5 text-[#6e6e73]">
              <span
                className="h-2 w-2 rounded-full shrink-0"
                style={{ backgroundColor: entry.color || "#0071e3" }}
              />
              <span>{entry.name}</span>
            </span>
            <span className="font-semibold tabular-nums text-[#1d1d1f]">
              {formatINR(typeof entry.value === "number" ? entry.value : Number(entry.value))}
            </span>
          </div>
        ))}
      </div>
    </div>
  );
}
