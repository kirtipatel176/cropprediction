"use client";

import React, { useState } from "react";
import { ChevronDown, ChevronUp } from "lucide-react";
import { MandiComparisonEntry } from "@/lib/api";
import { Lang, localizeMarket } from "@/lib/i18n";
import { formatINR } from "@/lib/utils";
import { Badge } from "@/components/ui/badge";

export function NetValueBreakdown({
  entry,
}: {
  entry: MandiComparisonEntry;
}) {
  const b = entry.expense_breakdown || {};
  return (
    <div className="rounded-[8px] bg-[#f5f5f7] border border-[#e5e7eb] p-3 text-[13px] space-y-1.5">
      <div className="flex justify-between">
        <span className="text-[#6e6e73]">Modal price</span>
        <span className="font-medium tabular-nums text-[#1d1d1f]">
          {formatINR(entry.current_price)}
        </span>
      </div>
      <div className="flex justify-between">
        <span className="text-[#6e6e73]">Transport</span>
        <span className="tabular-nums text-[#d92d20]">
          −{formatINR(b.transport_cost_per_quintal)}
        </span>
      </div>
      <div className="flex justify-between">
        <span className="text-[#6e6e73]">Loading &amp; unloading</span>
        <span className="tabular-nums text-[#d92d20]">
          −{formatINR((b.loading_cost_per_quintal || 0) + (b.unloading_cost_per_quintal || 0))}
        </span>
      </div>
      <div className="flex justify-between">
        <span className="text-[#6e6e73]">Commission &amp; fees</span>
        <span className="tabular-nums text-[#d92d20]">
          −{formatINR((b.commission_per_quintal || 0) + (b.other_costs_per_quintal || 0))}
        </span>
      </div>
      <div className="flex justify-between pt-1.5 border-t border-[#e5e7eb] font-semibold">
        <span className="text-[#1d1d1f]">Estimated net value / qtl</span>
        <span className="tabular-nums text-[#0071e3]">{formatINR(entry.estimated_net_value)}</span>
      </div>
    </div>
  );
}

export function MarketComparisonRow({
  entry,
  lang,
}: {
  entry: MandiComparisonEntry;
  lang: Lang;
}) {
  const [expanded, setExpanded] = useState(entry.ranking === 1);
  return (
    <div className="rounded-[12px] border border-[#e5e7eb] bg-[#FFFFFF] p-4 space-y-3">
      <div className="flex items-start justify-between gap-3">
        <div>
          <div className="flex items-center gap-2">
            <span className="text-[12px] font-semibold text-[#0071e3]">#{entry.ranking}</span>
            <span className="text-[16px] font-semibold text-[#1d1d1f]">
              {localizeMarket(entry.market_name, lang)}
            </span>
          </div>
          <p className="text-[12px] text-[#6e6e73] mt-0.5">
            {entry.district} · {entry.road_distance_km ?? entry.distance_km ?? "—"} km
          </p>
        </div>
        <div className="text-right">
          <div className="text-[20px] font-semibold tabular-nums text-[#0071e3]">
            {formatINR(entry.estimated_net_value)}
          </div>
          <div className="text-[11px] text-[#6e6e73]">Net / qtl</div>
        </div>
      </div>

      <div className="flex items-center justify-between text-[13px] pt-2 border-t border-[#e5e7eb]">
        <div className="flex items-center gap-3 tabular-nums">
          <span className="text-[#6e6e73]">Price: {formatINR(entry.current_price)}</span>
          <span className="text-[#d92d20]">Costs: −{formatINR(entry.estimated_expenses)}</span>
        </div>
        <button
          type="button"
          onClick={() => setExpanded((v) => !v)}
          className="inline-flex items-center gap-1 text-[12px] font-medium text-[#0071e3] min-h-[36px] px-2"
        >
          <span>{expanded ? "Hide" : "Details"}</span>
          {expanded ? <ChevronUp className="h-3.5 w-3.5" /> : <ChevronDown className="h-3.5 w-3.5" />}
        </button>
      </div>

      {expanded && <NetValueBreakdown entry={entry} />}
    </div>
  );
}

export function MarketComparisonTable({
  entries,
  lang,
  headers,
}: {
  entries: MandiComparisonEntry[];
  lang: Lang;
  headers: {
    rank: string;
    market: string;
    distance: string;
    grossPrice: string;
    expenses: string;
    netValue: string;
    netLot: string;
  };
}) {
  return (
    <div className="overflow-x-auto rounded-[12px] border border-[#e5e7eb] bg-[#FFFFFF]">
      <table className="w-full text-[14px] text-left">
        <thead className="bg-[#f5f5f7] border-b border-[#e5e7eb]">
          <tr className="text-[12px] font-medium text-[#6e6e73]">
            <th className="py-3 pl-4 pr-3">{headers.rank}</th>
            <th className="py-3 pr-3">{headers.market}</th>
            <th className="py-3 pr-3 text-right">{headers.distance}</th>
            <th className="py-3 pr-3 text-right">{headers.grossPrice}</th>
            <th className="py-3 pr-3 text-right">{headers.expenses}</th>
            <th className="py-3 pr-3 text-right">{headers.netValue}</th>
            <th className="py-3 pr-3 text-right">{headers.netLot}</th>
            <th className="py-3 pr-4">Status</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-[#e5e7eb]">
          {entries.map((row) => (
            <tr key={row.market_id} className="hover:bg-[#f5f5f7]/70">
              <td className="py-3 pl-4 pr-3 font-medium text-[#1d1d1f]">#{row.ranking}</td>
              <td className="py-3 pr-3 font-medium text-[#1d1d1f]">
                {localizeMarket(row.market_name, lang)}
                <div className="text-[12px] font-normal text-[#6e6e73]">{row.district}</div>
              </td>
              <td className="py-3 pr-3 text-right tabular-nums">
                {row.road_distance_km ?? row.distance_km ?? "—"} km
              </td>
              <td className="py-3 pr-3 text-right tabular-nums">{formatINR(row.current_price)}</td>
              <td className="py-3 pr-3 text-right tabular-nums text-[#d92d20]">
                −{formatINR(row.estimated_expenses)}
              </td>
              <td className="py-3 pr-3 text-right font-semibold tabular-nums text-[#0071e3]">
                {formatINR(row.estimated_net_value)}
              </td>
              <td className="py-3 pr-3 text-right tabular-nums">
                {formatINR(row.estimated_net_lot_value)}
              </td>
              <td className="py-3 pr-4">
                <Badge
                  tone={
                    row.data_reliability_status === "fresh"
                      ? "success"
                      : row.data_reliability_status === "aging"
                      ? "warning"
                      : "danger"
                  }
                >
                  {row.data_reliability_status}
                </Badge>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

