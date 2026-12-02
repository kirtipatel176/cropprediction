"use client";

import React, { useEffect, useState } from "react";
import { Globe, MapPin, Search, ChevronLeft, ChevronRight } from "lucide-react";
import { apiClient as api } from "@/lib/api";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input, Select } from "@/components/ui/input";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";

export function GeographyDirectory() {
  const [states, setStates] = useState<Array<Record<string, unknown>>>([]);
  const [stateStats, setStateStats] = useState({
    total: 0,
    states_count: 28,
    ut_count: 8,
    with_price_data_count: 0,
  });
  const [districts, setDistricts] = useState<Array<Record<string, unknown>>>([]);
  const [distTotal, setDistTotal] = useState(0);
  const [selectedState, setSelectedState] = useState("");
  const [distSearch, setDistSearch] = useState("");
  const [coverageFilter, setCoverageFilter] = useState("all");
  const [page, setPage] = useState(1);
  const pageSize = 50;

  useEffect(() => {
    api
      .getGeoStates()
      .then((res) => {
        setStates(res.items || []);
        setStateStats({
          total: res.total || 0,
          states_count: res.states_count || 28,
          ut_count: res.ut_count || 8,
          with_price_data_count: res.with_price_data_count || 0,
        });
      })
      .catch(() => {});
  }, []);

  useEffect(() => {
    api
      .getGeoDistricts({
        state: selectedState || undefined,
        search: distSearch || undefined,
        has_price_data:
          coverageFilter === "yes" ? true : coverageFilter === "no" ? false : undefined,
        page,
        page_size: pageSize,
      })
      .then((res) => {
        setDistricts(res.items || []);
        setDistTotal(res.total || 0);
      })
      .catch(() => {});
  }, [selectedState, distSearch, coverageFilter, page]);

  const totalPages = Math.max(1, Math.ceil(distTotal / pageSize));

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-[#1d1d1f]">
            Nationwide State & District Directory (LGD Master)
          </h1>
          <p className="text-sm text-[#6e6e73]">
            Complete official directory of {stateStats.states_count} States & {stateStats.ut_count} Union Territories ({stateStats.total} total), distinguishing administrative coverage from agricultural price-data coverage.
          </p>
        </div>
        <div className="flex gap-2">
          <Badge tone="success">
            {stateStats.with_price_data_count} / {stateStats.total} With Price Data
          </Badge>
          <Badge tone="neutral">
            {stateStats.total - stateStats.with_price_data_count} Admin Only (No Mandi Data)
          </Badge>
        </div>
      </div>

      {/* States & UTs Table */}
      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2 text-base">
            <Globe className="h-4 w-4 text-[#0071e3]" />
            All {stateStats.total} Indian States & Union Territories
          </CardTitle>
        </CardHeader>
        <CardContent>
          <div className="overflow-x-auto max-h-[420px] overflow-y-auto">
            <table className="w-full text-sm text-left">
              <thead className="bg-[#f5f5f7] text-[#6e6e73] border-b border-[#e5e7eb] sticky top-0">
                <tr>
                  <th className="py-2.5 px-3 font-medium">LGD</th>
                  <th className="py-2.5 px-3 font-medium">State / UT</th>
                  <th className="py-2.5 px-3 font-medium">Type</th>
                  <th className="py-2.5 px-3 font-medium text-right">Districts</th>
                  <th className="py-2.5 px-3 font-medium text-right">Markets</th>
                  <th className="py-2.5 px-3 font-medium text-right">Commodities</th>
                  <th className="py-2.5 px-3 font-medium text-right">Price Records</th>
                  <th className="py-2.5 px-3 font-medium">Price Coverage</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#e5e7eb]">
                {states.map((s) => (
                  <tr
                    key={String(s.lgd_code)}
                    className="hover:bg-[#f5f5f7]/80 cursor-pointer"
                    onClick={() => {
                      setSelectedState(String(s.name));
                      setPage(1);
                    }}
                  >
                    <td className="py-2 px-3 font-mono text-xs text-[#6e6e73]">
                      {String(s.lgd_code)}
                    </td>
                    <td className="py-2 px-3 font-medium text-[#1d1d1f]">{String(s.name)}</td>
                    <td className="py-2 px-3 text-xs text-[#6e6e73]">{String(s.type)}</td>
                    <td className="py-2 px-3 text-right">
                      {Number(s.price_district_count || 0)} / {Number(s.district_count || 0)}
                    </td>
                    <td className="py-2 px-3 text-right">
                      {Number(s.market_count || 0).toLocaleString()}
                    </td>
                    <td className="py-2 px-3 text-right">
                      {Number(s.commodity_count || 0)}
                    </td>
                    <td className="py-2 px-3 text-right font-mono">
                      {Number(s.record_count || 0).toLocaleString()}
                    </td>
                    <td className="py-2 px-3">
                      <Badge tone={s.has_price_data ? "success" : "neutral"}>
                        {s.has_price_data ? "Reporting Mandi Data" : "No Mandi Records"}
                      </Badge>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </CardContent>
      </Card>

      {/* Districts Directory */}
      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2 text-base">
            <MapPin className="h-4 w-4 text-[#0071e3]" />
            District Directory ({distTotal.toLocaleString()} districts)
          </CardTitle>
        </CardHeader>
        <CardContent className="space-y-4">
          <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
            <div className="relative">
              <Search className="h-4 w-4 text-[#6e6e73] absolute left-3 top-3" />
              <Input
                placeholder="Search district..."
                value={distSearch}
                onChange={(e) => {
                  setDistSearch(e.target.value);
                  setPage(1);
                }}
                className="pl-9"
              />
            </div>
            <Select
              value={selectedState}
              onChange={(e) => {
                setSelectedState(e.target.value);
                setPage(1);
              }}
            >
              <option value="">All 36 States & UTs</option>
              {states.map((s) => (
                <option key={String(s.lgd_code)} value={String(s.name)}>
                  {String(s.name)}
                </option>
              ))}
            </Select>
            <Select
              value={coverageFilter}
              onChange={(e) => {
                setCoverageFilter(e.target.value);
                setPage(1);
              }}
            >
              <option value="all">All Districts (Admin + Price)</option>
              <option value="yes">With Mandi Price Data</option>
              <option value="no">Admin Only (No Price Data)</option>
            </Select>
          </div>

          <div className="overflow-x-auto">
            <table className="w-full text-sm text-left">
              <thead className="bg-[#f5f5f7] text-[#6e6e73] border-b border-[#e5e7eb]">
                <tr>
                  <th className="py-2 px-3 font-medium">District</th>
                  <th className="py-2 px-3 font-medium">State / UT</th>
                  <th className="py-2 px-3 font-medium text-right">Markets</th>
                  <th className="py-2 px-3 font-medium text-right">Commodities</th>
                  <th className="py-2 px-3 font-medium text-right">Records</th>
                  <th className="py-2 px-3 font-medium">Date Range</th>
                  <th className="py-2 px-3 font-medium">Coverage</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#e5e7eb]">
                {districts.map((d) => (
                  <tr key={String(d.district_lgd_code)} className="hover:bg-[#f5f5f7]/60">
                    <td className="py-2 px-3 font-medium text-[#1d1d1f]">
                      {String(d.district_name)}
                    </td>
                    <td className="py-2 px-3 text-[#6e6e73]">{String(d.state_name)}</td>
                    <td className="py-2 px-3 text-right">{Number(d.market_count || 0)}</td>
                    <td className="py-2 px-3 text-right">{Number(d.commodity_count || 0)}</td>
                    <td className="py-2 px-3 text-right font-mono">
                      {Number(d.record_count || 0).toLocaleString()}
                    </td>
                    <td className="py-2 px-3 text-xs text-[#6e6e73]">
                      {d.first_date ? `${d.first_date} → ${d.last_date}` : "—"}
                    </td>
                    <td className="py-2 px-3">
                      <Badge tone={d.has_price_data ? "success" : "neutral"}>
                        {d.has_price_data ? "Has Price Data" : "No Mandi Data"}
                      </Badge>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          <div className="flex items-center justify-between text-xs text-[#6e6e73]">
            <span>
              Page {page} of {totalPages} ({distTotal.toLocaleString()} districts)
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
