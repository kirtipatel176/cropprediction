"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { MapPin, Search, ChevronLeft, ChevronRight } from "lucide-react";
import { apiClient as api } from "@/lib/api";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input, Select } from "@/components/ui/input";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";

export function NationwideMarketDirectory() {
  const [items, setItems] = useState<Array<Record<string, unknown>>>([]);
  const [states, setStates] = useState<Array<Record<string, unknown>>>([]);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const pageSize = 25;
  const [search, setSearch] = useState("");
  const [stateFilter, setStateFilter] = useState("");
  const [districtFilter, setDistrictFilter] = useState("");
  const [districts, setDistricts] = useState<Array<Record<string, unknown>>>([]);
  const [verifFilter, setVerifFilter] = useState("");
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    api.getGeoStates(true).then((res) => setStates(res.items || [])).catch(() => {});
  }, []);

  useEffect(() => {
    if (!stateFilter) {
      setDistricts([]);
      setDistrictFilter("");
      return;
    }
    api
      .getGeoDistricts({ state: stateFilter, has_price_data: true, page: 1, page_size: 200 })
      .then((res) => setDistricts(res.items || []))
      .catch(() => setDistricts([]));
  }, [stateFilter]);

  useEffect(() => {
    let active = true;
    setLoading(true);
    api
      .getMarketsPaginated({
        search: search || undefined,
        state: stateFilter || undefined,
        district: districtFilter || undefined,
        verification_status: verifFilter || undefined,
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
  }, [search, stateFilter, districtFilter, verifFilter, page]);

  const totalPages = Math.max(1, Math.ceil(total / pageSize));

  return (
    <Card>
      <CardHeader>
        <div className="flex flex-wrap items-center justify-between gap-2">
          <CardTitle className="flex items-center gap-2 text-base">
            <MapPin className="h-4 w-4 text-[#0071e3]" />
            All-India Agricultural Market Directory ({total.toLocaleString()} markets)
          </CardTitle>
          <Badge tone="success">Complete Kaggle Market Master</Badge>
        </div>
      </CardHeader>
      <CardContent className="space-y-4">
        <div className="grid grid-cols-1 md:grid-cols-5 gap-3">
          <div className="relative md:col-span-2">
            <Search className="h-4 w-4 text-[#6e6e73] absolute left-3 top-3" />
            <Input
              placeholder="Search market, district, or state across India..."
              value={search}
              onChange={(e) => {
                setSearch(e.target.value);
                setPage(1);
              }}
              className="pl-9"
            />
          </div>
          <Select
            value={stateFilter}
            onChange={(e) => {
              setStateFilter(e.target.value);
              setDistrictFilter("");
              setPage(1);
            }}
          >
            <option value="">All Reporting States</option>
            {states.map((s) => (
              <option key={String(s.lgd_code)} value={String(s.name)}>
                {String(s.name)} ({Number(s.market_count || 0)})
              </option>
            ))}
          </Select>
          <Select
            value={districtFilter}
            disabled={!stateFilter}
            onChange={(e) => {
              setDistrictFilter(e.target.value);
              setPage(1);
            }}
          >
            <option value="">All Districts</option>
            {districts.map((d) => (
              <option key={String(d.district_lgd_code)} value={String(d.district_name)}>
                {String(d.district_name)} ({Number(d.market_count || 0)})
              </option>
            ))}
          </Select>
          <Select
            value={verifFilter}
            onChange={(e) => {
              setVerifFilter(e.target.value);
              setPage(1);
            }}
          >
            <option value="">All Verification Statuses</option>
            <option value="verified">Verified Coordinates (Pilot)</option>
            <option value="unverified">Unverified Coordinates (Review)</option>
          </Select>
        </div>

        {loading ? (
          <div className="py-8 text-center text-sm text-[#6e6e73]">Loading markets...</div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-sm text-left">
              <thead className="bg-[#f5f5f7] text-[#6e6e73] border-b border-[#e5e7eb]">
                <tr>
                  <th className="py-2 px-3 font-medium">Market</th>
                  <th className="py-2 px-3 font-medium">District / State</th>
                  <th className="py-2 px-3 font-medium text-right">Commodities</th>
                  <th className="py-2 px-3 font-medium text-right">Records</th>
                  <th className="py-2 px-3 font-medium">History</th>
                  <th className="py-2 px-3 font-medium">Geo Status</th>
                  <th className="py-2 px-3 font-medium text-right">Prices</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#e5e7eb]">
                {items.map((m) => (
                  <tr key={String(m.market_id)} className="hover:bg-[#f5f5f7]/60">
                    <td className="py-2 px-3 font-medium text-[#1d1d1f]">{String(m.name)}</td>
                    <td className="py-2 px-3 text-xs text-[#6e6e73]">
                      {String(m.district)}, {String(m.state)}
                    </td>
                    <td className="py-2 px-3 text-right">{Number(m.commodity_count || 0)}</td>
                    <td className="py-2 px-3 text-right font-mono text-xs">
                      {Number(m.record_count || 0).toLocaleString()}
                    </td>
                    <td className="py-2 px-3 text-xs text-[#6e6e73]">
                      {m.first_date ? `${m.first_date} → ${m.last_date}` : "—"}
                    </td>
                    <td className="py-2 px-3">
                      <Badge tone={m.verification_status === "verified" ? "success" : "neutral"}>
                        {String(m.verification_status || "unverified")}
                      </Badge>
                    </td>
                    <td className="py-2 px-3 text-right">
                      <Link
                        href={`/prices?state=${encodeURIComponent(String(m.state))}&market=${encodeURIComponent(String(m.name))}`}
                        className="text-xs font-medium text-[#0071e3] hover:underline"
                      >
                        Explore →
                      </Link>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}

        <div className="flex items-center justify-between text-xs text-[#6e6e73]">
          <span>
            Page {page} of {totalPages} ({total.toLocaleString()} markets)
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
  );
}
