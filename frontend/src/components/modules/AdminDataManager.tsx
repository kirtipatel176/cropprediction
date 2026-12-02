"use client";

import React, { useEffect, useState } from "react";
import { Database, Download, FileCheck, ShieldCheck, Cpu } from "lucide-react";
import { apiClient as api } from "@/lib/api";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";

export function AdminDataManager() {
  const [tab, setTab] = useState<"sources" | "reconciliation" | "eligibility">("sources");
  const [sources, setSources] = useState<Array<Record<string, unknown>>>([]);
  const [recon, setRecon] = useState<Record<string, Array<Record<string, unknown>>>>({});
  const [eligibility, setEligibility] = useState<Array<Record<string, unknown>>>([]);
  const [eligTotal, setEligTotal] = useState(0);
  const [eligCommodity, setEligCommodity] = useState("");
  const [eligState, setEligState] = useState("");

  useEffect(() => {
    api.getAdminSources().then((res) => setSources(res.items || [])).catch(() => {});
    api.getAdminReconciliation().then((res) => setRecon(res || {})).catch(() => {});
  }, []);

  useEffect(() => {
    if (tab !== "eligibility") return;
    api
      .getMlEligibility({
        commodity: eligCommodity || undefined,
        state: eligState || undefined,
        page: 1,
        page_size: 40,
      })
      .then((res) => {
        setEligibility(res.items || []);
        setEligTotal(res.total || 0);
      })
      .catch(() => {});
  }, [tab, eligCommodity, eligState]);

  const downloadCsv = (kind: string) => {
    window.open(`/api/v1/admin/export?kind=${encodeURIComponent(kind)}`, "_blank");
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-[#1d1d1f]">
            Admin Data Management & Reconciliation
          </h1>
          <p className="text-sm text-[#6e6e73]">
            Inspect all 52 Kaggle source files, source reconciliation logs, ML forecast readiness, and export complete masters.
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <Button variant="outline" size="sm" onClick={() => downloadCsv("commodities")}>
            <Download className="h-3.5 w-3.5 mr-1.5" /> Commodities CSV
          </Button>
          <Button variant="outline" size="sm" onClick={() => downloadCsv("markets")}>
            <Download className="h-3.5 w-3.5 mr-1.5" /> Markets CSV
          </Button>
          <Button variant="outline" size="sm" onClick={() => downloadCsv("states")}>
            <Download className="h-3.5 w-3.5 mr-1.5" /> LGD States CSV
          </Button>
          <Button variant="outline" size="sm" onClick={() => downloadCsv("sources")}>
            <Download className="h-3.5 w-3.5 mr-1.5" /> Source Inventory CSV
          </Button>
        </div>
      </div>

      {/* Tabs */}
      <div className="flex gap-2 border-b border-[#e5e7eb] pb-2">
        <Button
          variant={tab === "sources" ? "default" : "ghost"}
          size="sm"
          onClick={() => setTab("sources")}
        >
          <FileCheck className="h-4 w-4 mr-1.5" /> Source Files ({sources.length})
        </Button>
        <Button
          variant={tab === "reconciliation" ? "default" : "ghost"}
          size="sm"
          onClick={() => setTab("reconciliation")}
        >
          <ShieldCheck className="h-4 w-4 mr-1.5" /> Reconciliation & Precedence
        </Button>
        <Button
          variant={tab === "eligibility" ? "default" : "ghost"}
          size="sm"
          onClick={() => setTab("eligibility")}
        >
          <Cpu className="h-4 w-4 mr-1.5" /> ML Forecast Eligibility
        </Button>
      </div>

      {tab === "sources" && (
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2 text-base">
              <Database className="h-4 w-4 text-[#0071e3]" />
              Discovered & Processed Kaggle Source Files ({sources.length})
            </CardTitle>
          </CardHeader>
          <CardContent>
            <div className="overflow-x-auto max-h-[520px] overflow-y-auto">
              <table className="w-full text-sm text-left">
                <thead className="bg-[#f5f5f7] text-[#6e6e73] border-b border-[#e5e7eb] sticky top-0">
                  <tr>
                    <th className="py-2 px-3 font-medium">Relative Path</th>
                    <th className="py-2 px-3 font-medium">Format</th>
                    <th className="py-2 px-3 font-medium text-right">Size (MB)</th>
                    <th className="py-2 px-3 font-medium text-right">Rows</th>
                    <th className="py-2 px-3 font-medium">SHA-256</th>
                    <th className="py-2 px-3 font-medium">Status</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#e5e7eb]">
                  {sources.map((s) => (
                    <tr key={String(s.relative_path)} className="hover:bg-[#f5f5f7]/60">
                      <td className="py-2 px-3 font-mono text-xs">{String(s.relative_path)}</td>
                      <td className="py-2 px-3 uppercase text-xs">{String(s.format)}</td>
                      <td className="py-2 px-3 text-right font-mono text-xs">
                        {s.size_bytes ? (Number(s.size_bytes) / (1024 * 1024)).toFixed(2) : "—"}
                      </td>
                      <td className="py-2 px-3 text-right font-mono text-xs">
                        {s.row_count ? Number(s.row_count).toLocaleString() : "—"}
                      </td>
                      <td className="py-2 px-3 font-mono text-[11px] text-[#6e6e73]">
                        {String(s.sha256 || "").slice(0, 14)}…
                      </td>
                      <td className="py-2 px-3">
                        <Badge tone={s.status === "processed" ? "success" : "neutral"}>
                          {String(s.status)}
                        </Badge>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </CardContent>
        </Card>
      )}

      {tab === "reconciliation" && (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          <Card>
            <CardHeader>
              <CardTitle className="text-base">Source Precedence Policy</CardTitle>
            </CardHeader>
            <CardContent className="text-sm space-y-2">
              {(recon.source_precedence || []).map((r, i) => (
                <div key={i} className="p-2.5 rounded border border-[#e5e7eb] bg-[#f5f5f7]/50 text-xs">
                  <pre className="whitespace-pre-wrap">{JSON.stringify(r, null, 2)}</pre>
                </div>
              ))}
              {(!recon.source_precedence || recon.source_precedence.length === 0) && (
                <div className="text-xs text-[#6e6e73]">No precedence overrides logged.</div>
              )}
            </CardContent>
          </Card>
          <Card>
            <CardHeader>
              <CardTitle className="text-base">Conflicting Records Sample</CardTitle>
            </CardHeader>
            <CardContent className="text-sm space-y-2 max-h-[360px] overflow-y-auto">
              {(recon.conflicts || []).slice(0, 15).map((r, i) => (
                <div key={i} className="p-2.5 rounded border border-[#e5e7eb] text-xs">
                  <div className="font-medium">
                    {String(r.market_name || "")} · {String(r.commodity_name || "")} ({String(r.arrival_date || "")})
                  </div>
                  <div className="text-[#6e6e73]">
                    {String(r.sources || "")} | Modal prices: {String(r.modal_prices || "")}
                  </div>
                </div>
              ))}
              {(!recon.conflicts || recon.conflicts.length === 0) && (
                <div className="text-xs text-[#6e6e73]">No conflicting records found.</div>
              )}
            </CardContent>
          </Card>
        </div>
      )}

      {tab === "eligibility" && (
        <Card>
          <CardHeader>
            <CardTitle className="text-base">
              ML Forecast Readiness Assessment ({eligTotal.toLocaleString()} commodity-market pairs)
            </CardTitle>
          </CardHeader>
          <CardContent className="space-y-4">
            <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
              <Input
                placeholder="Filter by commodity (e.g. Onion, Wheat, Cotton)..."
                value={eligCommodity}
                onChange={(e) => setEligCommodity(e.target.value)}
              />
              <Input
                placeholder="Filter by state (e.g. Gujarat, Maharashtra, Punjab)..."
                value={eligState}
                onChange={(e) => setEligState(e.target.value)}
              />
            </div>
            <div className="overflow-x-auto">
              <table className="w-full text-sm text-left">
                <thead className="bg-[#f5f5f7] text-[#6e6e73] border-b border-[#e5e7eb]">
                  <tr>
                    <th className="py-2 px-3 font-medium">Commodity</th>
                    <th className="py-2 px-3 font-medium">Market (State)</th>
                    <th className="py-2 px-3 font-medium text-right">Records</th>
                    <th className="py-2 px-3 font-medium text-right">Dates</th>
                    <th className="py-2 px-3 font-medium">Status</th>
                    <th className="py-2 px-3 font-medium">Validation / Metrics</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#e5e7eb]">
                  {eligibility.map((e, idx) => {
                    const m = e.metrics as Record<string, unknown> | null;
                    return (
                      <tr key={idx} className="hover:bg-[#f5f5f7]/60">
                        <td className="py-2 px-3 font-medium">{String(e.commodity)}</td>
                        <td className="py-2 px-3 text-xs">
                          {String(e.market)} ({String(e.state)})
                        </td>
                        <td className="py-2 px-3 text-right font-mono text-xs">
                          {Number(e.record_count || 0).toLocaleString()}
                        </td>
                        <td className="py-2 px-3 text-right font-mono text-xs">
                          {Number(e.distinct_dates || 0).toLocaleString()}
                        </td>
                        <td className="py-2 px-3">
                          <Badge
                            tone={
                              e.status === "trained"
                                ? "success"
                                : e.status === "eligible_untrained"
                                ? "warning"
                                : "neutral"
                            }
                          >
                            {String(e.status)}
                          </Badge>
                        </td>
                        <td className="py-2 px-3 text-xs text-[#6e6e73]">
                          {m
                            ? `MAE: ₹${m.mae} | MASE vs Naive: ${m.mase_vs_naive} | DirAcc: ${(Number(m.directional_accuracy || 0) * 100).toFixed(1)}%`
                            : String(e.reason)}
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          </CardContent>
        </Card>
      )}
    </div>
  );
}
