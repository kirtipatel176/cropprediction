"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { Search, Sprout, ChevronLeft, ChevronRight } from "lucide-react";
import { apiClient as api } from "@/lib/api";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input, Select } from "@/components/ui/input";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";

export function CommodityDirectory() {
  const [items, setItems] = useState<Array<Record<string, unknown>>>([]);
  const [categories, setCategories] = useState<
    Array<{ category: string; commodity_count: number; total_records: number }>
  >([]);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const [pageSize] = useState(25);
  const [search, setSearch] = useState("");
  const [category, setCategory] = useState("");
  const [eligibleOnly, setEligibleOnly] = useState<string>("all");
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    api
      .getCommodityCategories()
      .then((res) => setCategories(res.items || []))
      .catch(() => {});
  }, []);

  useEffect(() => {
    let active = true;
    setLoading(true);
    api
      .getCommodities({
        search: search || undefined,
        category: category || undefined,
        forecast_eligible:
          eligibleOnly === "yes" ? true : eligibleOnly === "no" ? false : undefined,
        page,
        page_size: pageSize,
      })
      .then((res) => {
        if (!active) return;
        setItems(res.items || []);
        setTotal(res.total || 0);
      })
      .catch(() => {
        if (active) setItems([]);
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [search, category, eligibleOnly, page, pageSize]);

  const totalPages = Math.max(1, Math.ceil(total / pageSize));

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-[#1d1d1f]">
            Nationwide Commodity Directory
          </h1>
          <p className="text-sm text-[#6e6e73]">
            All {total.toLocaleString()} agricultural commodities discovered in the complete Kaggle Agmarknet archive (2001–2026).
          </p>
        </div>
        <Badge tone="success">{total.toLocaleString()} Total Commodities</Badge>
      </div>

      <Card>
        <CardContent className="pt-5">
          <div className="grid grid-cols-1 md:grid-cols-4 gap-3">
            <div className="relative md:col-span-2">
              <Search className="h-4 w-4 text-[#6e6e73] absolute left-3 top-3" />
              <Input
                placeholder="Search any commodity (e.g. Rice, Wheat, Cotton, Onion, Jeera)..."
                value={search}
                onChange={(e) => {
                  setSearch(e.target.value);
                  setPage(1);
                }}
                className="pl-9"
              />
            </div>
            <Select
              value={category}
              onChange={(e) => {
                setCategory(e.target.value);
                setPage(1);
              }}
            >
              <option value="">All Categories ({categories.length})</option>
              {categories.map((c) => (
                <option key={c.category} value={c.category}>
                  {c.category} ({c.commodity_count})
                </option>
              ))}
            </Select>
            <Select
              value={eligibleOnly}
              onChange={(e) => {
                setEligibleOnly(e.target.value);
                setPage(1);
              }}
            >
              <option value="all">All Forecast Statuses</option>
              <option value="yes">Forecast Eligible</option>
              <option value="no">Insufficient History</option>
            </Select>
          </div>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2 text-base">
            <Sprout className="h-4 w-4 text-[#0071e3]" />
            Commodities Master ({total.toLocaleString()})
          </CardTitle>
        </CardHeader>
        <CardContent>
          {loading ? (
            <div className="py-8 text-center text-sm text-[#6e6e73]">
              Loading nationwide commodities...
            </div>
          ) : items.length === 0 ? (
            <div className="py-8 text-center text-sm text-[#6e6e73]">
              No commodities match the selected filters.
            </div>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-sm text-left">
                <thead className="bg-[#f5f5f7] text-[#6e6e73] border-b border-[#e5e7eb]">
                  <tr>
                    <th className="py-2.5 px-3 font-medium">Commodity</th>
                    <th className="py-2.5 px-3 font-medium">Category</th>
                    <th className="py-2.5 px-3 font-medium text-right">Records</th>
                    <th className="py-2.5 px-3 font-medium text-right">States</th>
                    <th className="py-2.5 px-3 font-medium text-right">Markets</th>
                    <th className="py-2.5 px-3 font-medium">Date Range</th>
                    <th className="py-2.5 px-3 font-medium">Forecast Readiness</th>
                    <th className="py-2.5 px-3 font-medium text-right">Explore</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#e5e7eb]">
                  {items.map((c) => (
                    <tr key={String(c.id)} className="hover:bg-[#f5f5f7]/60">
                      <td className="py-2.5 px-3">
                        <div className="font-medium text-[#1d1d1f]">
                          {String(c.canonical_name)}
                        </div>
                        {c.original_name !== c.canonical_name && (
                          <div className="text-xs text-[#6e6e73]">
                            Raw: {String(c.original_name)}
                          </div>
                        )}
                      </td>
                      <td className="py-2.5 px-3 text-[#6e6e73]">{String(c.category)}</td>
                      <td className="py-2.5 px-3 text-right font-mono">
                        {Number(c.total_records || 0).toLocaleString()}
                      </td>
                      <td className="py-2.5 px-3 text-right">
                        {Number(c.state_count || 0)}
                      </td>
                      <td className="py-2.5 px-3 text-right">
                        {Number(c.market_count || 0).toLocaleString()}
                      </td>
                      <td className="py-2.5 px-3 text-xs text-[#6e6e73]">
                        {String(c.first_date || "—")} → {String(c.last_date || "—")}
                      </td>
                      <td className="py-2.5 px-3">
                        <Badge tone={c.forecast_eligible ? "success" : "neutral"}>
                          {c.forecast_eligible ? "Eligible" : "Insufficient"}
                        </Badge>
                      </td>
                      <td className="py-2.5 px-3 text-right">
                        <Link
                          href={`/prices?commodity=${encodeURIComponent(String(c.original_name))}`}
                          className="text-xs font-medium text-[#0071e3] hover:underline"
                        >
                          View Prices →
                        </Link>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}

          <div className="mt-4 flex items-center justify-between text-xs text-[#6e6e73]">
            <span>
              Page {page} of {totalPages} ({total.toLocaleString()} total commodities)
            </span>
            <div className="flex items-center gap-2">
              <Button
                variant="outline"
                size="sm"
                disabled={page <= 1}
                onClick={() => setPage((p) => Math.max(1, p - 1))}
              >
                <ChevronLeft className="h-4 w-4" /> Prev
              </Button>
              <Button
                variant="outline"
                size="sm"
                disabled={page >= totalPages}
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
