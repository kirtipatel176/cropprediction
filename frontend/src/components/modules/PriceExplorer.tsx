"use client";

import React, { useEffect, useMemo, useState } from "react";
import { ArrowUpDown, ChevronLeft, ChevronRight, Filter, Search } from "lucide-react";
import { useFarmPrice } from "@/lib/context";
import { apiClient, PriceItem } from "@/lib/api";
import { localizeCrop, localizeMarket } from "@/lib/i18n";
import { getUnitLabel } from "@/lib/units";
import { formatINR } from "@/lib/utils";
import { PageHeader } from "@/components/ds/PageHeader";
import {
  CropSelector,
  DateRangeSelector,
  LocationSelector,
  MarketSelector,
} from "@/components/ds/Selectors";
import { DataFreshnessLabel } from "@/components/ds/PricePrimitives";
import { PriceTrendChart } from "@/components/ds/Charts";
import { FilterDrawer } from "@/components/ds/MobileSheets";
import { EmptyState, ErrorState, LoadingSkeleton } from "@/components/ds/AlertAndFeedback";
import { Button } from "@/components/ui/button";
import { Input, Select } from "@/components/ui/input";

type SortKey = "date" | "modal_price" | "min_price" | "max_price";

export function PriceExplorer() {
  const {
    lang,
    t,
    selectedCrop,
    setSelectedCrop,
    selectedState,
    selectedDistrict,
    selectedMarket,
    setSelectedMarket,
    displayUnit,
    setDisplayUnit,
    crops,
    markets,
  } = useFarmPrice();

  const [marketFilter, setMarketFilter] = useState(selectedMarket || "ALL");
  const [districtFilter, setDistrictFilter] = useState(selectedDistrict || "ALL");
  const [varietyFilter, setVarietyFilter] = useState("ALL");
  const [searchQuery, setSearchQuery] = useState("");
  const [limitDays, setLimitDays] = useState(90);
  const [sortBy, setSortBy] = useState<SortKey>("date");
  const [sortAsc, setSortAsc] = useState(false);
  const [page, setPage] = useState(1);
  const pageSize = 25;
  const [mobileFiltersOpen, setMobileFiltersOpen] = useState(false);

  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [items, setItems] = useState<PriceItem[]>([]);
  const [totalRecords, setTotalRecords] = useState(0);
  const [summary, setSummary] = useState<Record<string, string | number | null>>({});
  const [reloadNonce, setReloadNonce] = useState(0);

  useEffect(() => {
    setMarketFilter(selectedMarket || "ALL");
    setPage(1);
  }, [selectedMarket]);

  useEffect(() => {
    setDistrictFilter(selectedDistrict || "ALL");
    setPage(1);
  }, [selectedDistrict]);

  useEffect(() => {
    if (
      marketFilter !== "ALL" &&
      markets.length > 0 &&
      !markets.some((m) => m.name === marketFilter)
    ) {
      setMarketFilter("ALL");
    }
  }, [markets, marketFilter]);

  const districts = useMemo(
    () => Array.from(new Set(markets.map((m) => m.district).filter(Boolean))).sort(),
    [markets]
  );

  const districtMarkets = useMemo(
    () =>
      districtFilter === "ALL"
        ? markets
        : markets.filter((m) => m.district === districtFilter),
    [markets, districtFilter]
  );

  const activeCropObj = useMemo(
    () => crops.find((c) => c.name_en.toLowerCase() === selectedCrop.toLowerCase()),
    [crops, selectedCrop]
  );

  useEffect(() => {
    let active = true;
    setLoading(true);
    setError(null);
    apiClient
      .getPriceHistory({
        crop: selectedCrop,
        state: selectedState || undefined,
        district: districtFilter === "ALL" ? undefined : districtFilter,
        market: marketFilter === "ALL" ? undefined : marketFilter,
        variety: varietyFilter === "ALL" ? undefined : varietyFilter,
        recent_days: limitDays > 0 ? limitDays : undefined,
        unit: displayUnit,
        sort_dir: "desc",
        limit: limitDays === 0 ? 1500 : 1000,
      })
      .then((res) => {
        if (!active) return;
        setItems(res.items || []);
        setTotalRecords(Number(res.total ?? (res.items || []).length));
        setSummary(res.summary || {});
        setPage(1);
      })
      .catch((err) => {
        if (!active) return;
        setError(err instanceof Error ? err.message : t.common.errorLoad);
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [
    selectedCrop,
    selectedState,
    districtFilter,
    marketFilter,
    varietyFilter,
    displayUnit,
    limitDays,
    reloadNonce,
    t.common.errorLoad,
  ]);

  const filteredAndSorted = useMemo(() => {
    const q = searchQuery.trim().toLowerCase();
    const districtMarketSet =
      districtFilter === "ALL"
        ? null
        : new Set(
            markets
              .filter((m) => m.district === districtFilter)
              .map((m) => m.name.toLowerCase())
          );

    const list = items.filter((row) => {
      if (districtMarketSet && !districtMarketSet.has(row.market.toLowerCase())) {
        return false;
      }
      if (!q) return true;
      return (
        row.market.toLowerCase().includes(q) ||
        localizeMarket(row.market, lang).toLowerCase().includes(q) ||
        (row.district || "").toLowerCase().includes(q) ||
        (row.state || "").toLowerCase().includes(q) ||
        (row.crop || "").toLowerCase().includes(q) ||
        row.variety.toLowerCase().includes(q) ||
        row.date.includes(q)
      );
    });

    const sorted = [...list].sort((a, b) => {
      if (sortBy === "date") {
        return sortAsc ? a.date.localeCompare(b.date) : b.date.localeCompare(a.date);
      }
      const av = Number(a[sortBy] ?? 0);
      const bv = Number(b[sortBy] ?? 0);
      return sortAsc ? av - bv : bv - av;
    });
    return sorted;
  }, [items, searchQuery, districtFilter, markets, lang, sortBy, sortAsc]);

  const chartSeries = useMemo(() => {
    return [...filteredAndSorted].sort((a, b) => a.date.localeCompare(b.date));
  }, [filteredAndSorted]);

  const latestDate = chartSeries[chartSeries.length - 1]?.date;

  const displaySummary = useMemo(() => {
    if (filteredAndSorted.length === 0) {
      return {
        latest: null as number | null,
        avg: null as number | null,
        min: null as number | null,
        max: null as number | null,
      };
    }
    const clientFiltered = searchQuery.trim() !== "" || districtFilter !== "ALL";
    const latestFromSeries = chartSeries[chartSeries.length - 1]?.modal_price ?? null;
    if (clientFiltered) {
      const modals = filteredAndSorted.map((r) => Number(r.modal_price)).filter((n) => !Number.isNaN(n));
      if (modals.length === 0) {
        return { latest: null, avg: null, min: null, max: null };
      }
      const sum = modals.reduce((acc, v) => acc + v, 0);
      return {
        latest: latestFromSeries,
        avg: sum / modals.length,
        min: Math.min(...modals),
        max: Math.max(...modals),
      };
    }
    const toNum = (v: string | number | null | undefined) =>
      v !== null && v !== undefined && !Number.isNaN(Number(v)) ? Number(v) : null;
    return {
      latest: toNum(summary.latest_modal_price) ?? latestFromSeries,
      avg: toNum(summary.avg_modal_price),
      min: toNum(summary.min_modal_price) ?? toNum(summary.min_price),
      max: toNum(summary.max_modal_price) ?? toNum(summary.max_price),
    };
  }, [filteredAndSorted, chartSeries, searchQuery, districtFilter, summary]);

  const hasActiveFilters =
    marketFilter !== "ALL" ||
    districtFilter !== "ALL" ||
    varietyFilter !== "ALL" ||
    searchQuery.trim() !== "";

  const resetFilters = () => {
    setSearchQuery("");
    setDistrictFilter("ALL");
    setMarketFilter("ALL");
    setVarietyFilter("ALL");
  };

  const toggleSort = (key: SortKey) => {
    setPage(1);
    if (sortBy === key) {
      setSortAsc((v) => !v);
    } else {
      setSortBy(key);
      setSortAsc(false);
    }
  };

  const totalPages = Math.max(1, Math.ceil(filteredAndSorted.length / pageSize));
  const safePage = Math.min(page, totalPages);
  const paginatedRows = useMemo(() => {
    const start = (safePage - 1) * pageSize;
    return filteredAndSorted.slice(start, start + pageSize);
  }, [filteredAndSorted, safePage, pageSize]);
  const unitLabel = getUnitLabel(displayUnit, lang);

  const filterControls = (
    <>
      <div>
        <label className="block text-[12px] font-medium text-[#6e6e73] mb-1.5">
          {t.common.searchPlaceholder}
        </label>
        <div className="relative">
          <Search
            className="h-4 w-4 text-[#6e6e73] absolute left-3 top-1/2 -translate-y-1/2 pointer-events-none"
            aria-hidden="true"
          />
          <Input
            aria-label={t.common.searchPlaceholder}
            value={searchQuery}
            onChange={(e) => {
              setSearchQuery(e.target.value);
              setPage(1);
            }}
            placeholder={t.common.searchPlaceholder}
            className="pl-9"
          />
        </div>
      </div>

      <LocationSelector
        districts={districts}
        value={districtFilter}
        onChange={(val) => {
          setDistrictFilter(val);
          if (
            val !== "ALL" &&
            marketFilter !== "ALL" &&
            !markets.some((m) => m.name === marketFilter && m.district === val)
          ) {
            setMarketFilter("ALL");
          }
        }}
        label={t.common.district}
        allLabel={t.common.all}
      />

      <MarketSelector
        markets={districtMarkets}
        value={marketFilter}
        onChange={(val) => {
          setMarketFilter(val);
          if (val !== "ALL") setSelectedMarket(val);
        }}
        lang={lang}
        label={t.common.market}
        includeAll
        allLabel={t.common.all}
      />

      <div>
        <label className="block text-[12px] font-medium text-[#6e6e73] mb-1.5">
          {t.common.variety}
        </label>
        <Select
          aria-label={t.common.variety}
          value={varietyFilter}
          onChange={(e) => setVarietyFilter(e.target.value)}
        >
          <option value="ALL">{t.common.all}</option>
          {(activeCropObj?.varieties || []).map((v) => (
            <option key={v} value={v}>
              {v}
            </option>
          ))}
        </Select>
      </div>
    </>
  );

  return (
    <div className="space-y-7">
      <PageHeader
        eyebrow={localizeCrop(selectedCrop, lang)}
        title={t.prices.title}
        subtitle={t.prices.subtitle}
        actions={
          <div className="flex items-center gap-2">
            <DataFreshnessLabel
              date={latestDate}
              freshLabel={t.common.fresh}
              staleLabel={t.common.stale}
            />
            <Button
              type="button"
              variant="outline"
              size="sm"
              className="lg:hidden"
              onClick={() => setMobileFiltersOpen(true)}
            >
              <Filter className="h-4 w-4 mr-1.5" aria-hidden="true" />
              {t.common.filters}
            </Button>
          </div>
        }
      />

      {/* Desktop Filter Controls */}
      <section aria-label="Price filters" className="hidden lg:block space-y-4 pb-5 border-b border-[#e5e7eb]">
        <div className="grid grid-cols-5 gap-3">
          <CropSelector
            crops={crops}
            value={selectedCrop}
            onChange={setSelectedCrop}
            lang={lang}
            label={t.common.crop}
          />
          {filterControls}
        </div>
        <div className="flex items-center justify-between">
          <DateRangeSelector
            value={limitDays}
            onChange={setLimitDays}
            options={[
              { days: 7, label: t.prices.range7 },
              { days: 30, label: t.prices.range30 },
              { days: 90, label: t.prices.range90 },
              { days: 365, label: t.prices.range365 },
              { days: 0, label: t.prices.rangeAll },
            ]}
          />
          <span className="text-[12px] text-[#6e6e73] tabular-nums">
            {filteredAndSorted.length.toLocaleString()}
            {totalRecords > filteredAndSorted.length ? ` of ${totalRecords.toLocaleString()}` : ""} records
            {summary.first_date && summary.last_date
              ? ` · ${String(summary.first_date)} to ${String(summary.last_date)}`
              : ""}
            {` · ${unitLabel}`}
          </span>
        </div>
      </section>

      {/* Mobile Compact Range Bar */}
      <div className="lg:hidden flex flex-wrap items-center justify-between gap-2 pb-2 border-b border-[#e5e7eb]">
        <DateRangeSelector
          value={limitDays}
          onChange={setLimitDays}
          options={[
            { days: 7, label: t.prices.range7 },
            { days: 30, label: t.prices.range30 },
            { days: 90, label: t.prices.range90 },
            { days: 365, label: t.prices.range365 },
          ]}
        />
      </div>

      {/* Unified Summary Strip */}
      <section className="grid grid-cols-2 lg:grid-cols-4 divide-y lg:divide-y-0 lg:divide-x divide-[#e5e7eb] rounded-[12px] border border-[#e5e7eb] bg-[#f5f5f7]">
        <div className="p-4">
          <div className="text-[12px] text-[#6e6e73]">{t.prices.modalPrice}</div>
          <div className="text-[22px] font-semibold tabular-nums text-[#1d1d1f] mt-0.5">
            {formatINR(displaySummary.latest)}
          </div>
        </div>
        <div className="p-4">
          <div className="text-[12px] text-[#6e6e73]">{t.prices.avgPrice}</div>
          <div className="text-[22px] font-semibold tabular-nums text-[#1d1d1f] mt-0.5">
            {formatINR(displaySummary.avg)}
          </div>
        </div>
        <div className="p-4">
          <div className="text-[12px] text-[#6e6e73]">{t.prices.minPrice}</div>
          <div className="text-[22px] font-semibold tabular-nums text-[#1d1d1f] mt-0.5">
            {formatINR(displaySummary.min)}
          </div>
        </div>
        <div className="p-4">
          <div className="text-[12px] text-[#6e6e73]">{t.prices.maxPrice}</div>
          <div className="text-[22px] font-semibold tabular-nums text-[#0071e3] mt-0.5">
            {formatINR(displaySummary.max)}
          </div>
        </div>
      </section>

      {error && (
        <ErrorState
          message={error}
          retryLabel={t.common.retry}
          onRetry={() => setReloadNonce((n) => n + 1)}
        />
      )}

      {loading ? (
        <LoadingSkeleton rows={3} height="h-28" />
      ) : filteredAndSorted.length === 0 ? (
        <div className="space-y-3">
          <EmptyState title={t.common.noData} />
          {hasActiveFilters && (
            <div className="flex justify-center">
              <Button type="button" variant="outline" size="sm" onClick={resetFilters}>
                Reset filters
              </Button>
            </div>
          )}
        </div>
      ) : (
        <>
          <section className="space-y-3 pb-4 border-b border-[#e5e7eb]">
            <h2 className="text-[17px] font-semibold text-[#1d1d1f]">
              {localizeCrop(selectedCrop, lang)} ·{" "}
              {marketFilter === "ALL" ? t.common.all : localizeMarket(marketFilter, lang)}
            </h2>
            <PriceTrendChart
              data={chartSeries.map((r) => ({
                date: r.date,
                modal_price: r.modal_price,
                min_price: r.min_price,
                max_price: r.max_price,
              }))}
              modalLabel={t.prices.modalPrice}
              minLabel={t.prices.minPrice}
              maxLabel={t.prices.maxPrice}
            />
          </section>

          {/* Desktop Sortable Table */}
          <section className="hidden md:block overflow-x-auto rounded-[12px] border border-[#e5e7eb]">
            <table className="w-full text-left text-[14px]">
              <thead className="bg-[#f5f5f7] border-b border-[#e5e7eb] sticky top-0">
                <tr className="text-[12px] font-medium text-[#6e6e73]">
                  <th className="py-3 pl-4 pr-3">
                    <button
                      type="button"
                      onClick={() => toggleSort("date")}
                      className="inline-flex items-center gap-1 hover:text-[#1d1d1f]"
                    >
                      <span>{t.prices.date}</span>
                      <ArrowUpDown className="h-3 w-3" />
                    </button>
                  </th>
                  <th className="py-3 pr-3">{t.common.market}</th>
                  <th className="py-3 pr-3">{t.common.variety}</th>
                  <th className="py-3 pr-3 text-right">
                    <button
                      type="button"
                      onClick={() => toggleSort("min_price")}
                      className="inline-flex items-center gap-1 hover:text-[#1d1d1f]"
                    >
                      <span>{t.prices.minPrice}</span>
                      <ArrowUpDown className="h-3 w-3" />
                    </button>
                  </th>
                  <th className="py-3 pr-3 text-right">
                    <button
                      type="button"
                      onClick={() => toggleSort("max_price")}
                      className="inline-flex items-center gap-1 hover:text-[#1d1d1f]"
                    >
                      <span>{t.prices.maxPrice}</span>
                      <ArrowUpDown className="h-3 w-3" />
                    </button>
                  </th>
                  <th className="py-3 pr-4 text-right">
                    <button
                      type="button"
                      onClick={() => toggleSort("modal_price")}
                      className="inline-flex items-center gap-1 hover:text-[#1d1d1f]"
                    >
                      <span>{t.prices.modalPrice}</span>
                      <ArrowUpDown className="h-3 w-3" />
                    </button>
                  </th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#e5e7eb] bg-[#FFFFFF]">
                {paginatedRows.map((row, i) => (
                  <tr key={`${row.date}-${row.market}-${row.variety}-${i}`} className="hover:bg-[#f5f5f7]/70">
                    <td className="py-2.5 pl-4 pr-3 tabular-nums text-[#6e6e73]">{row.date}</td>
                    <td className="py-2.5 pr-3 font-medium text-[#1d1d1f]">
                      <div>{localizeMarket(row.market, lang)}</div>
                      {row.district ? (
                        <div className="text-[11px] font-normal text-[#6e6e73]">
                          {row.district}{row.state ? `, ${row.state}` : ""}
                        </div>
                      ) : null}
                    </td>
                    <td className="py-2.5 pr-3 text-[#6e6e73]">{row.variety}</td>
                    <td className="py-2.5 pr-3 text-right tabular-nums text-[#6e6e73]">
                      {formatINR(row.min_price)}
                    </td>
                    <td className="py-2.5 pr-3 text-right tabular-nums text-[#6e6e73]">
                      {formatINR(row.max_price)}
                    </td>
                    <td className="py-2.5 pr-4 text-right font-semibold tabular-nums text-[#0071e3]">
                      {formatINR(row.modal_price)}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </section>

          {/* Mobile Stacked Compact Market Rows */}
          <section className="md:hidden divide-y divide-[#e5e7eb] border-t border-b border-[#e5e7eb]">
            {paginatedRows.map((row, i) => (
              <div
                key={`${row.date}-${row.market}-${row.variety}-${i}`}
                className="py-3.5 flex items-center justify-between gap-3"
              >
                <div className="min-w-0">
                  <div className="text-[15px] font-medium text-[#1d1d1f] truncate">
                    {localizeMarket(row.market, lang)}
                  </div>
                  <div className="text-[12px] text-[#6e6e73] tabular-nums">
                    {row.date} · {row.variety}
                  </div>
                </div>
                <div className="text-right tabular-nums shrink-0">
                  <div className="text-[16px] font-semibold text-[#0071e3]">
                    {formatINR(row.modal_price)}
                  </div>
                  <div className="text-[11px] text-[#6e6e73]">
                    {formatINR(row.min_price)}–{formatINR(row.max_price)}
                  </div>
                </div>
              </div>
            ))}
          </section>

          {/* Pagination Controls */}
          <div className="flex items-center justify-between text-xs text-[#6e6e73] pt-1">
            <span className="tabular-nums">
              Page {safePage} of {totalPages} ({filteredAndSorted.length.toLocaleString()} records · {unitLabel})
            </span>
            <div className="flex items-center gap-2">
              <Button
                type="button"
                variant="outline"
                size="sm"
                disabled={safePage <= 1}
                onClick={() => setPage((p) => Math.max(1, p - 1))}
              >
                <ChevronLeft className="h-4 w-4 mr-1" /> Prev
              </Button>
              <Button
                type="button"
                variant="outline"
                size="sm"
                disabled={safePage >= totalPages}
                onClick={() => setPage((p) => Math.min(totalPages, p + 1))}
              >
                Next <ChevronRight className="h-4 w-4 ml-1" />
              </Button>
            </div>
          </div>
        </>
      )}

      {/* Mobile Filter Drawer */}
      <FilterDrawer
        open={mobileFiltersOpen}
        title={t.common.filters}
        onClose={() => setMobileFiltersOpen(false)}
      >
        <CropSelector
          crops={crops}
          value={selectedCrop}
          onChange={setSelectedCrop}
          lang={lang}
          label={t.common.crop}
        />
        {filterControls}
        <Button type="button" className="w-full" onClick={() => setMobileFiltersOpen(false)}>
          {t.common.close}
        </Button>
      </FilterDrawer>
    </div>
  );
}
