"use client";

import React, { useEffect, useState } from "react";
import { BarChart3, CheckCircle2, Database, FileSpreadsheet, ShieldAlert } from "lucide-react";
import { apiClient as api } from "@/lib/api";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";

export function DatasetCoverageDashboard() {
  const [coverage, setCoverage] = useState<Record<string, unknown> | null>(null);
  const [states, setStates] = useState<Array<Record<string, unknown>>>([]);
  const [topCommodities, setTopCommodities] = useState<Array<Record<string, unknown>>>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    Promise.all([
      api.getCoverageIndia(),
      api.getGeoStates(),
      api.getCommodities({ page: 1, page_size: 15, sort_by: "total_records", sort_dir: "desc" }),
    ])
      .then(([cov, st, cmdt]) => {
        setCoverage(cov);
        setStates(st.items || []);
        setTopCommodities(cmdt.items || []);
      })
      .catch(() => {})
      .finally(() => setLoading(false));
  }, []);

  if (loading) {
    return <div className="py-12 text-center text-sm text-[#6e6e73]">Loading dataset coverage...</div>;
  }

  const manifest = (coverage?.manifest || {}) as Record<string, unknown>;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-[#1d1d1f]">
            Complete Dataset Coverage & Quality Dashboard
          </h1>
          <p className="text-sm text-[#6e6e73]">
            Live inventory of the complete Kaggle Agmarknet archive integrated into FarmPrice Advisor.
          </p>
        </div>
        <Badge tone="success">
          {String(coverage?.first_available_date || "2001-01-10")} →{" "}
          {String(coverage?.latest_available_date || "2026-04-21")}
        </Badge>
      </div>

      {/* KPI Cards */}
      <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
        <Card>
          <CardContent className="pt-5">
            <div className="text-xs text-[#6e6e73]">Total Imported Records</div>
            <div className="text-2xl font-bold text-[#1d1d1f] mt-1 font-mono">
              {Number(coverage?.total_imported_records || 0).toLocaleString()}
            </div>
            <div className="text-xs text-[#0071e3] mt-1">
              Source: {Number(coverage?.total_source_records || 0).toLocaleString()}
            </div>
          </CardContent>
        </Card>
        <Card>
          <CardContent className="pt-5">
            <div className="text-xs text-[#6e6e73]">Unique Commodities</div>
            <div className="text-2xl font-bold text-[#1d1d1f] mt-1">
              {Number(coverage?.unique_commodities || 0).toLocaleString()}
            </div>
            <div className="text-xs text-[#6e6e73] mt-1">Across 13 categories</div>
          </CardContent>
        </Card>
        <Card>
          <CardContent className="pt-5">
            <div className="text-xs text-[#6e6e73]">Markets & Districts</div>
            <div className="text-2xl font-bold text-[#1d1d1f] mt-1">
              {Number(coverage?.unique_markets || 0).toLocaleString()}
            </div>
            <div className="text-xs text-[#6e6e73] mt-1">
              {Number(coverage?.unique_districts || 0).toLocaleString()} districts
            </div>
          </CardContent>
        </Card>
        <Card>
          <CardContent className="pt-5">
            <div className="text-xs text-[#6e6e73]">LGD States & UTs</div>
            <div className="text-2xl font-bold text-[#1d1d1f] mt-1">
              {Number(coverage?.states_with_price_data || 0)} /{" "}
              {Number(coverage?.total_lgd_states_and_uts || 36)}
            </div>
            <div className="text-xs text-[#6e6e73] mt-1">
              {Number(coverage?.states_without_price_data || 0)} UTs with 0 mandi rows
            </div>
          </CardContent>
        </Card>
      </div>

      {/* Reconciliation & Provenance */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2 text-base">
              <Database className="h-4 w-4 text-[#0071e3]" />
              Source Provenance & Reconciliation
            </CardTitle>
          </CardHeader>
          <CardContent className="space-y-2 text-sm">
            <div className="flex justify-between py-1 border-b border-[#e5e7eb]">
              <span className="text-[#6e6e73]">Dataset ID</span>
              <span className="font-mono text-xs">{String(manifest.dataset_id || "khandelwalmanas/daily-commodity-prices-india")}</span>
            </div>
            <div className="flex justify-between py-1 border-b border-[#e5e7eb]">
              <span className="text-[#6e6e73]">Dataset Version</span>
              <span className="font-mono">{String(manifest.dataset_version || "134")}</span>
            </div>
            <div className="flex justify-between py-1 border-b border-[#e5e7eb]">
              <span className="text-[#6e6e73]">Source Files Accounted</span>
              <span>{Number(coverage?.source_files_count || 52)} files (26 Parquet + 26 CSV)</span>
            </div>
            <div className="flex justify-between py-1 border-b border-[#e5e7eb]">
              <span className="text-[#6e6e73]">Exact Duplicates Detected (Gujarat Pilot Audit)</span>
              <span>{Number(coverage?.duplicate_candidates_detected || 0).toLocaleString()}</span>
            </div>
            <div className="flex justify-between py-1 border-b border-[#e5e7eb]">
              <span className="text-[#6e6e73]">Conflicting Records Detected</span>
              <span>{Number(coverage?.conflicting_records_detected || 0).toLocaleString()}</span>
            </div>
            <div className="pt-2 text-xs text-[#6e6e73] flex items-start gap-2">
              <ShieldAlert className="h-4 w-4 shrink-0 text-amber-600" />
              <span>{String(manifest.license_note || "Verify Kaggle dataset reuse & licensing terms before production redistribution.")}</span>
            </div>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2 text-base">
              <BarChart3 className="h-4 w-4 text-[#0071e3]" />
              Top Commodities by Historical Volume
            </CardTitle>
          </CardHeader>
          <CardContent>
            <div className="space-y-2 max-h-[260px] overflow-y-auto text-sm">
              {topCommodities.map((c) => (
                <div key={String(c.id)} className="flex items-center justify-between py-1 border-b border-[#e5e7eb]">
                  <div>
                    <span className="font-medium text-[#1d1d1f]">{String(c.canonical_name)}</span>
                    <span className="text-xs text-[#6e6e73] ml-2">({String(c.category)})</span>
                  </div>
                  <div className="text-right font-mono text-xs">
                    {Number(c.total_records || 0).toLocaleString()} rows · {Number(c.market_count || 0)} mkts
                  </div>
                </div>
              ))}
            </div>
          </CardContent>
        </Card>
      </div>

      {/* State-level summary */}
      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2 text-base">
            <CheckCircle2 className="h-4 w-4 text-[#0071e3]" />
            State & UT Coverage Breakdown (All 36 LGD Jurisdictions)
          </CardTitle>
        </CardHeader>
        <CardContent>
          <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-3 gap-3 text-xs">
            {states.map((s) => (
              <div key={String(s.lgd_code)} className="p-3 rounded-[8px] border border-[#e5e7eb] bg-[#f5f5f7]/50">
                <div className="flex items-center justify-between font-medium text-[#1d1d1f]">
                  <span>{String(s.name)}</span>
                  <Badge tone={s.has_price_data ? "success" : "neutral"}>
                    {s.has_price_data ? "Active" : "No Data"}
                  </Badge>
                </div>
                <div className="mt-1.5 text-[#6e6e73]">
                  {Number(s.record_count || 0).toLocaleString()} records · {Number(s.market_count || 0)} markets · {Number(s.commodity_count || 0)} crops
                </div>
              </div>
            ))}
          </div>
        </CardContent>
      </Card>
    </div>
  );
}
