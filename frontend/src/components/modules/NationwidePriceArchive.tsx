"use client";

import React, { useEffect, useMemo, useState } from "react";
import { ChevronLeft, ChevronRight, Download, Filter, RefreshCw, TrendingUp } from "lucide-react";
import { apiClient as api } from "@/lib/api";
import { useFarmPrice } from "@/lib/context";
import { convertPriceValue, getUnitLabel } from "@/lib/units";
import { formatINR } from "@/lib/utils";
import { PriceTrendChart } from "@/components/ds/Charts";
import { EmptyState, ErrorState } from "@/components/ds/AlertAndFeedback";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input, Select } from "@/components/ui/input";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";

export function NationwidePriceArchive() {
  const {
    lang,
    selectedCrop,
    selectedState,
    selectedDistrict,
    selectedMarket,
    displayUnit,
  } = useFarmPrice();

  const [states, setStates] = useState<Array<Record<string, unknown>>>([]);
  const [commodities, setCommodities] = useState<Array<Record<string, unknown>>>([]);

  const [stateFilter, setStateFilter] = useState(selectedState || "Gujarat");
  const [districtFilter, setDistrictFilter] = useState(selectedDistrict || "");
  const [marketFilter, setMarketFilter] = useState(selectedMarket && selectedMarket !== "ALL" ? selectedMarket : "");
  const [commodityFilter, setCommodityFilter] = useState(selectedCrop || "Onion");
  const [varietyFilter, setVarietyFilter] = useState("");
  const [gradeFilter, setGradeFilter] = useState("");
  const [startDate, setStartDate] = useState("2024-01-01");
  const [endDate, setEndDate] = useState("2026-04-21");
  const [sortBy, setSortBy] = useState("arrival_date");
  const [sortDir, setSortDir] = useState("desc");

  const [page, setPage] = useState(1);
  const pageSize = 25;
  const [items, setItems] = useState<Array<Record<string, unknown>>>([]);
  const [total, setTotal] = useState(0);
  const [summary, setSummary] = useState<Record<string, unknown>>({});
  const [trends, setTrends] = useState<Array<Record<string, unknown>>>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [reloadNonce, setReloadNonce] = useState(0);

  useEffect(() => {
    if (typeof window !== "undefined") {
      const sp = new URLSearchParams(window.location.search);
      if (sp.get("state")) setStateFilter(sp.get("state") || "");
      if (sp.get("market")) setMarketFilter(sp.get("market") || "");
      if (sp.get("commodity")) setCommodityFilter(sp.get("commodity") || "");
    }
    api.getGeoStates(true).then((r) => setStates(r.items || [])).catch(() => {});
    api
      .getCommodities({ page: 1, page_size: 400, sort_by: "total_records", sort_dir: "desc" })
      .then((r) => setCommodities(r.items || []))
      .catch(() => {});
  }, []);

  useEffect(() => {
    let active = true;
    setLoading(true);
    setError(null);
    api
      .getNationwidePriceHistory({
        state: stateFilter || undefined,
        district: districtFilter || undefined,
        market: marketFilter || undefined,
        commodity: commodityFilter || undefined,
        variety: varietyFilter || undefined,
        grade: gradeFilter || undefined,
        start_date: startDate || undefined,
        end_date: endDate || undefined,
        unit: displayUnit,
        sort_by: sortBy,
        sort_dir: sortDir,
        page,
        page_size: pageSize,
      })
      .then((res) => {
        if (!active) return;
        setItems(res.items || []);
        setTotal(res.total || 0);
        setSummary(res.summary || {});
      })
      .catch((err) => {
        if (!active) return;
        setItems([]);
        setError(err instanceof Error ? err.message : "Failed to load archive records");
      })
      .finally(() => {
        if (active) setLoading(false);
      });

    return () => {
      active = false;
    };
  }, [
    stateFilter,
    districtFilter,
    marketFilter,
    commodityFilter,
    varietyFilter,
    gradeFilter,
    startDate,
    endDate,
    displayUnit,
    sortBy,
    sortDir,
    page,
    reloadNonce,
  ]);

  useEffect(() => {
    let active = true;
    if (!commodityFilter) {
      setTrends([]);
      return;
    }
    api
      .getAnalyticsTrends({
        commodity: commodityFilter,
        state: stateFilter || undefined,
        market: marketFilter || undefined,
        granularity: "yearly",
        start_date: "2001-01-01",
      })
      .then((r) => {
        if (active) setTrends(r.points || []);
      })
      .catch(() => {
        if (active) setTrends([]);
      });
    return () => {
      active = false;
    };
  }, [commodityFilter, stateFilter, marketFilter]);

  const unitLabel = getUnitLabel(displayUnit, lang);

  const convertedTrends = useMemo(() => {
    return trends.map((pt) => {
      const converted = convertPriceValue(
        Number(pt.avg_modal_price ?? 0),
        "Rs./Quintal",
        displayUnit,
        lang
      );
      return {
        period: String(pt.period),
        avg_modal_price: converted.value ?? Number(pt.avg_modal_price ?? 0),
      };
    });
  }, [trends, displayUnit, lang]);

  const syncWithTopBar = () => {
    setStateFilter(selectedState || "");
    setDistrictFilter(selectedDistrict || "");
    setMarketFilter(selectedMarket && selectedMarket !== "ALL" ? selectedMarket : "");
    setCommodityFilter(selectedCrop || "");
    setPage(1);
  };

  const resetAllFilters = () => {
    setStateFilter("Gujarat");
    setDistrictFilter("");
    setMarketFilter("");
    setCommodityFilter("");
    setVarietyFilter("");
    setGradeFilter("");
    setStartDate("2024-01-01");
    setEndDate("2026-04-21");
    setPage(1);
  };

  const totalPages = Math.max(1, Math.ceil(total / pageSize));

  const exportCsv = () => {
    const qs = new URLSearchParams();
    if (stateFilter) qs.set("state", stateFilter);
    if (districtFilter) qs.set("district", districtFilter);
    if (marketFilter) qs.set("market", marketFilter);
    if (commodityFilter) qs.set("commodity", commodityFilter);
    if (varietyFilter) qs.set("variety", varietyFilter);
    if (gradeFilter) qs.set("grade", gradeFilter);
    if (startDate) qs.set("start_date", startDate);
    if (endDate) qs.set("end_date", endDate);
    window.open(`/api/v1/prices/export?${qs.toString()}`, "_blank");
  };

  return (
    <div className="space-y-6">
      <Card>
        <CardHeader>
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <CardTitle className="flex items-center gap-2 text-lg">
                <Filter className="h-4 w-4 text-[#0071e3]" />
                All-India Historical Price Explorer (2001–2026 · 75.98M Records)
              </CardTitle>
              <p className="text-xs text-[#6e6e73] mt-1">
                Query any state, district, market, commodity, variety, grade, and date range directly from the complete Kaggle Parquet archive.
              </p>
            </div>
            <div className="flex items-center gap-2">
              <Button variant="outline" size="sm" onClick={syncWithTopBar}>
                <RefreshCw className="h-3.5 w-3.5 mr-1.5" /> Sync Top Bar
              </Button>
              <Button variant="outline" size="sm" onClick={exportCsv}>
                <Download className="h-3.5 w-3.5 mr-1.5" /> Export Filtered CSV
              </Button>
            </div>
          </div>
        </CardHeader>
        <CardContent className="space-y-4">
          <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-4 gap-3">
            <Select
              value={stateFilter}
              onChange={(e) => {
                setStateFilter(e.target.value);
                setPage(1);
              }}
            >
              <option value="">All States (India)</option>
              {states.map((s) => (
                <option key={String(s.lgd_code)} value={String(s.name)}>
                  {String(s.name)}
                </option>
              ))}
            </Select>

            <Select
              value={commodityFilter}
              onChange={(e) => {
                setCommodityFilter(e.target.value);
                setPage(1);
              }}
            >
              <option value="">All Commodities ({commodities.length})</option>
              {commodities.map((c) => (
                <option key={String(c.id)} value={String(c.original_name)}>
                  {String(c.canonical_name)} ({Number(c.total_records || 0).toLocaleString()})
                </option>
              ))}
            </Select>

            <Input
              placeholder="District (e.g. Pune, Nashik, Rajkot)..."
              value={districtFilter}
              onChange={(e) => {
                setDistrictFilter(e.target.value);
                setPage(1);
              }}
            />

            <Input
              placeholder="Market (e.g. Lasalgaon, Azadpur)..."
              value={marketFilter}
              onChange={(e) => {
                setMarketFilter(e.target.value);
                setPage(1);
              }}
            />

            <Input
              placeholder="Variety..."
              value={varietyFilter}
              onChange={(e) => {
                setVarietyFilter(e.target.value);
                setPage(1);
              }}
            />

            <Input
              placeholder="Grade (e.g. FAQ)..."
              value={gradeFilter}
              onChange={(e) => {
                setGradeFilter(e.target.value);
                setPage(1);
              }}
            />

            <Input
              type="date"
              value={startDate}
              onChange={(e) => {
                setStartDate(e.target.value);
                setPage(1);
              }}
            />

            <Input
              type="date"
              value={endDate}
              onChange={(e) => {
                setEndDate(e.target.value);
                setPage(1);
              }}
            />
          </div>

          {/* Summary Row */}
          <div className="flex flex-wrap items-center gap-3 text-xs bg-[#f5f5f7] p-3 rounded-[8px] border border-[#e5e7eb]">
            <Badge tone="success">{total.toLocaleString()} Matching Records</Badge>
            <Badge tone="neutral">{unitLabel}</Badge>
            <span>
              Min Modal:{" "}
              <strong>
                {summary.min_modal_price !== undefined && summary.min_modal_price !== null
                  ? formatINR(Number(summary.min_modal_price))
                  : "—"}
              </strong>
            </span>
            <span>
              Avg Modal:{" "}
              <strong>
                {summary.avg_modal_price !== undefined && summary.avg_modal_price !== null
                  ? formatINR(Number(summary.avg_modal_price))
                  : "—"}
              </strong>
            </span>
            <span>
              Max Modal:{" "}
              <strong>
                {summary.max_modal_price !== undefined && summary.max_modal_price !== null
                  ? formatINR(Number(summary.max_modal_price))
                  : "—"}
              </strong>
            </span>
            <div className="ml-auto flex items-center gap-2">
              <Select
                value={sortBy}
                onChange={(e) => {
                  setSortBy(e.target.value);
                  setPage(1);
                }}
                className="h-8 text-xs"
              >
                <option value="arrival_date">Sort: Date</option>
                <option value="modal_price">Sort: Modal Price</option>
                <option value="market">Sort: Market</option>
              </Select>
              <Select
                value={sortDir}
                onChange={(e) => {
                  setSortDir(e.target.value);
                  setPage(1);
                }}
                className="h-8 text-xs"
              >
                <option value="desc">Desc</option>
                <option value="asc">Asc</option>
              </Select>
            </div>
          </div>

          {/* Yearly Long-Term Trend Chart + Strip */}
          {convertedTrends.length > 0 && (
            <div className="p-4 rounded-[10px] border border-[#e5e7eb] space-y-3">
              <div className="flex items-center justify-between gap-2">
                <div className="flex items-center gap-1.5 text-xs font-medium text-[#1d1d1f]">
                  <TrendingUp className="h-3.5 w-3.5 text-[#0071e3]" />
                  Long-Term Yearly Trend ({commodityFilter}
                  {stateFilter ? ` · ${stateFilter}` : ""}) · {unitLabel}
                </div>
              </div>
              <PriceTrendChart
                data={convertedTrends.map((pt) => ({
                  date: pt.period,
                  modal_price: pt.avg_modal_price,
                }))}
                modalLabel={`Avg Modal (${unitLabel})`}
                showBounds={false}
                heightClass="h-44"
              />
              <div className="flex gap-2 overflow-x-auto pb-1">
                {convertedTrends.slice(-12).map((pt) => (
                  <div
                    key={pt.period}
                    className="min-w-[82px] p-2 rounded bg-[#f5f5f7] border border-[#e5e7eb] text-center"
                  >
                    <div className="text-[11px] text-[#6e6e73]">{pt.period}</div>
                    <div className="text-xs font-semibold text-[#1d1d1f] tabular-nums">
                      {formatINR(pt.avg_modal_price)}
                    </div>
                  </div>
                ))}
              </div>
            </div>
          )}

          {error && (
            <ErrorState
              message={error}
              retryLabel="Retry"
              onRetry={() => setReloadNonce((n) => n + 1)}
            />
          )}

          {/* Table */}
          {loading ? (
            <div className="py-8 text-center text-sm text-[#6e6e73]">
              Querying nationwide Parquet archive...
            </div>
          ) : items.length === 0 ? (
            <div className="space-y-3 py-4">
              <EmptyState title="No matching records found in the archive." />
              <div className="flex justify-center">
                <Button type="button" variant="outline" size="sm" onClick={resetAllFilters}>
                  Reset filters
                </Button>
              </div>
            </div>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-sm text-left">
                <thead className="bg-[#f5f5f7] text-[#6e6e73] border-b border-[#e5e7eb]">
                  <tr>
                    <th className="py-2 px-3 font-medium">Date</th>
                    <th className="py-2 px-3 font-medium">State / District</th>
                    <th className="py-2 px-3 font-medium">Market</th>
                    <th className="py-2 px-3 font-medium">Commodity (Variety)</th>
                    <th className="py-2 px-3 font-medium text-right">Min</th>
                    <th className="py-2 px-3 font-medium text-right">Modal</th>
                    <th className="py-2 px-3 font-medium text-right">Max</th>
                    <th className="py-2 px-3 font-medium">Quality</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#e5e7eb]">
                  {items.map((r, i) => (
                    <tr key={i} className="hover:bg-[#f5f5f7]/60">
                      <td className="py-2 px-3 font-mono text-xs">{String(r.date)}</td>
                      <td className="py-2 px-3 text-xs text-[#6e6e73]">
                        {String(r.state)} · {String(r.district)}
                      </td>
                      <td className="py-2 px-3 font-medium">{String(r.market)}</td>
                      <td className="py-2 px-3 text-xs">
                        {String(r.commodity)} ({String(r.variety || "—")})
                      </td>
                      <td className="py-2 px-3 text-right font-mono text-xs tabular-nums">
                        {formatINR(r.min_price !== null && r.min_price !== undefined ? Number(r.min_price) : null)}
                      </td>
                      <td className="py-2 px-3 text-right font-mono font-semibold text-[#0066cc] tabular-nums">
                        {formatINR(r.modal_price !== null && r.modal_price !== undefined ? Number(r.modal_price) : null)}
                      </td>
                      <td className="py-2 px-3 text-right font-mono text-xs tabular-nums">
                        {formatINR(r.max_price !== null && r.max_price !== undefined ? Number(r.max_price) : null)}
                      </td>
                      <td className="py-2 px-3">
                        <Badge tone={r.validation_status === "valid" ? "success" : "warning"}>
                          {String(r.validation_status)}
                        </Badge>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}

          <div className="flex items-center justify-between text-xs text-[#6e6e73]">
            <span>
              Page {page} of {totalPages} ({total.toLocaleString()} total records)
            </span>
            <div className="flex items-center gap-2">
              <Button
                variant="outline"
                size="sm"
                disabled={loading || page <= 1}
                onClick={() => setPage((p) => Math.max(1, p - 1))}
              >
                <ChevronLeft className="h-4 w-4" /> Prev
              </Button>
              <Button
                variant="outline"
                size="sm"
                disabled={loading || page >= totalPages}
                onClick={() => setPage((p) => Math.min(totalPages, p + 1))}
              >
                Next <ChevronRight className="h-4 w-4" />
              </Button>
            </div>
          </div>
        </CardContent>
      </Card>
    </div>
  );
}
