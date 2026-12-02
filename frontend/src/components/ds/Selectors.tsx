"use client";

import React, { useEffect, useRef, useState } from "react";
import { Check, ChevronDown, Search } from "lucide-react";
import { apiClient, CropItem, MarketItem } from "@/lib/api";
import { Lang, localizeCrop, localizeMarket } from "@/lib/i18n";
import { PRICE_UNIT_OPTIONS, PriceUnit } from "@/lib/units";
import { cn } from "@/lib/utils";
import { Input, Select } from "@/components/ui/input";

export function CropSelector({
  crops,
  value,
  onChange,
  lang,
  label,
  className,
}: {
  crops: CropItem[];
  value: string;
  onChange: (value: string) => void;
  lang: Lang;
  label?: string;
  className?: string;
}) {
  return (
    <div className={className}>
      {label && (
        <label className="block text-[12px] font-medium text-[#6e6e73] mb-1.5">{label}</label>
      )}
      <Select aria-label={label || "Crop"} value={value} onChange={(e) => onChange(e.target.value)}>
        {crops.map((c) => (
          <option key={c.id} value={c.name_en}>
            {localizeCrop(c.name_en, lang)}
          </option>
        ))}
      </Select>
    </div>
  );
}

export function MarketSelector({
  markets,
  value,
  onChange,
  lang,
  label,
  includeAll = false,
  allLabel = "All",
  className,
}: {
  markets: MarketItem[];
  value: string;
  onChange: (value: string) => void;
  lang: Lang;
  label?: string;
  includeAll?: boolean;
  allLabel?: string;
  className?: string;
}) {
  return (
    <div className={className}>
      {label && (
        <label className="block text-[12px] font-medium text-[#6e6e73] mb-1.5">{label}</label>
      )}
      <Select
        aria-label={label || "Market"}
        value={value}
        onChange={(e) => onChange(e.target.value)}
      >
        {includeAll && <option value="ALL">{allLabel}</option>}
        {markets.map((m) => (
          <option key={m.market_id} value={m.name}>
            {localizeMarket(m.name, lang)}
          </option>
        ))}
      </Select>
    </div>
  );
}

export function LocationSelector({
  districts,
  value,
  onChange,
  label,
  includeAll = true,
  allLabel = "All Districts",
  className,
}: {
  districts: string[];
  value: string;
  onChange: (value: string) => void;
  label?: string;
  includeAll?: boolean;
  allLabel?: string;
  className?: string;
}) {
  return (
    <div className={className}>
      {label && (
        <label className="block text-[12px] font-medium text-[#6e6e73] mb-1.5">{label}</label>
      )}
      <Select
        aria-label={label || "District"}
        value={value}
        onChange={(e) => onChange(e.target.value)}
      >
        {includeAll && <option value="ALL">{allLabel}</option>}
        {districts.map((d) => (
          <option key={d} value={d}>
            {d}
          </option>
        ))}
      </Select>
    </div>
  );
}

export function DateRangeSelector({
  options,
  value,
  onChange,
  className,
}: {
  options: Array<{ days: number; label: string }>;
  value: number;
  onChange: (days: number) => void;
  className?: string;
}) {
  return (
    <div
      role="group"
      aria-label="Date range"
      className={cn(
        "inline-flex flex-wrap items-center gap-0.5 rounded-[10px] bg-[#F2F4F2] p-1 border border-[#e5e7eb]",
        className
      )}
    >
      {options.map((opt) => {
        const active = value === opt.days;
        return (
          <button
            key={opt.days}
            type="button"
            onClick={() => onChange(opt.days)}
            className={cn(
              "min-h-[30px] px-3 py-1 rounded-[7px] text-[12px] font-medium transition-all",
              active
                ? "bg-[#FFFFFF] text-[#1d1d1f] shadow-[0_1px_2px_rgba(0,0,0,0.08)]"
                : "text-[#6e6e73] hover:text-[#1d1d1f]"
            )}
          >
            {opt.label}
          </button>
        );
      })}
    </div>
  );
}

export function SegmentedUnitControl({
  value,
  onChange,
  className,
}: {
  value: PriceUnit;
  onChange: (unit: PriceUnit) => void;
  className?: string;
}) {
  const opts: Array<{ value: PriceUnit; label: string }> = [
    { value: "quintal", label: "₹/Qtl" },
    { value: "20kg", label: "₹/20kg" },
    { value: "kg", label: "₹/kg" },
  ];
  return (
    <div
      role="group"
      aria-label="Price Unit"
      className={cn(
        "inline-flex items-center rounded-[10px] bg-[#F2F4F2] p-0.5 border border-[#e5e7eb]",
        className
      )}
    >
      {opts.map((opt) => {
        const active = value === opt.value;
        return (
          <button
            key={opt.value}
            type="button"
            onClick={() => onChange(opt.value)}
            className={cn(
              "px-2.5 py-1 rounded-[8px] text-[12px] font-medium transition-all whitespace-nowrap",
              active
                ? "bg-[#FFFFFF] text-[#0071e3] shadow-[0_1px_2px_rgba(0,0,0,0.08)]"
                : "text-[#6e6e73] hover:text-[#1d1d1f]"
            )}
          >
            {opt.label}
          </button>
        );
      })}
    </div>
  );
}

export function UnitSelector({
  value,
  onChange,
  lang,
  label,
  className,
}: {
  value: PriceUnit;
  onChange: (unit: PriceUnit) => void;
  lang: Lang;
  label?: string;
  className?: string;
}) {
  return (
    <div className={className}>
      {label && (
        <label className="block text-[12px] font-medium text-[#6e6e73] mb-1.5">{label}</label>
      )}
      <Select
        aria-label={label || "Price Unit"}
        value={value}
        onChange={(e) => onChange(e.target.value as PriceUnit)}
      >
        {PRICE_UNIT_OPTIONS.map((opt) => (
          <option key={opt.value} value={opt.value}>
            {lang === "gu" ? opt.label_gu : lang === "hi" ? opt.label_hi : opt.label_en}
          </option>
        ))}
      </Select>
    </div>
  );
}

export function SearchableCommoditySelector({
  value,
  onChange,
  lang,
  marketId,
  label,
  fallbackCrops = [],
  compact = false,
  className,
}: {
  value: string;
  onChange: (commodity: string) => void;
  lang: Lang;
  marketId?: string;
  label?: string;
  fallbackCrops?: CropItem[];
  compact?: boolean;
  className?: string;
}) {
  const [open, setOpen] = useState(false);
  const [search, setSearch] = useState("");
  const [items, setItems] = useState<Array<Record<string, unknown>>>([]);
  const [total, setTotal] = useState(0);
  const containerRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const onDocClick = (e: MouseEvent) => {
      if (containerRef.current && !containerRef.current.contains(e.target as Node)) {
        setOpen(false);
      }
    };
    document.addEventListener("mousedown", onDocClick);
    return () => document.removeEventListener("mousedown", onDocClick);
  }, []);

  useEffect(() => {
    let active = true;
    const timer = setTimeout(() => {
      apiClient
        .getCommodities({
          search: search.trim() || undefined,
          market_id: marketId || undefined,
          page: 1,
          page_size: 200,
          sort_by: "total_records",
          sort_dir: "desc",
        })
        .then((res) => {
          if (!active) return;
          setItems(res.items || []);
          setTotal(res.total || 0);
        })
        .catch(() => {
          if (!active) return;
          setItems([]);
        });
    }, 150);
    return () => {
      active = false;
      clearTimeout(timer);
    };
  }, [search, marketId]);

  const options =
    items.length > 0
      ? items.map((c) => ({
          name: String(c.canonical_name || c.name_en || ""),
          category: String(c.category || ""),
          hasMarket: c.has_market_data !== false,
          fcAvail: Boolean(c.forecast_available),
        }))
      : fallbackCrops.map((c) => ({
          name: c.name_en,
          category: "",
          hasMarket: true,
          fcAvail: true,
        }));

  if (value && !options.some((o) => o.name.toLowerCase() === value.toLowerCase())) {
    options.unshift({ name: value, category: "", hasMarket: true, fcAvail: false });
  }

  return (
    <div ref={containerRef} className={cn("relative", className)}>
      {label && !compact && (
        <label className="block text-[12px] font-medium text-[#6e6e73] mb-1.5">{label}</label>
      )}
      <button
        type="button"
        aria-label={label || "Commodity"}
        onClick={() => setOpen((o) => !o)}
        className={cn(
          "w-full flex items-center justify-between gap-2 rounded-[10px] border border-[#e5e7eb] bg-[#FFFFFF] text-[#1d1d1f] hover:border-[#0071e3]/50 transition-colors text-left",
          compact ? "h-9 px-3 text-[13px]" : "h-10 px-3 text-[14px]"
        )}
      >
        <span className="truncate font-medium">{localizeCrop(value, lang)}</span>
        <ChevronDown className="h-3.5 w-3.5 text-[#6e6e73] shrink-0" />
      </button>

      {open && (
        <div className="absolute left-0 mt-1.5 w-72 sm:w-80 z-50 rounded-[14px] border border-[#e5e7eb] bg-[#FFFFFF]/95 backdrop-blur-xl shadow-[0_12px_32px_rgba(0,0,0,0.12)] p-2 space-y-2">
          <div className="relative">
            <Search className="h-3.5 w-3.5 text-[#6e6e73] absolute left-2.5 top-2.5" />
            <Input
              aria-label="Search commodity"
              placeholder={`Search ${total || 389} commodities...`}
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              className="h-8 pl-8 text-[12px] rounded-[8px] bg-[#f5f5f7]"
              autoFocus
            />
          </div>
          <div className="max-h-64 overflow-y-auto divide-y divide-[#F2F4F2]">
            {options.map((o) => {
              const selected = o.name.toLowerCase() === value.toLowerCase();
              return (
                <button
                  key={o.name}
                  type="button"
                  onClick={() => {
                    onChange(o.name);
                    setOpen(false);
                  }}
                  className={cn(
                    "w-full px-2.5 py-2 text-left rounded-[8px] flex items-center justify-between gap-2 text-[13px] transition-colors",
                    selected ? "bg-[#dbeafe] text-[#0066cc] font-medium" : "hover:bg-[#f5f5f7]"
                  )}
                >
                  <div className="min-w-0">
                    <div className="truncate">{localizeCrop(o.name, lang)}</div>
                    {o.category && (
                      <div className="text-[11px] text-[#6e6e73] truncate">
                        {o.category}
                        {o.fcAvail ? " · ML Forecast" : ""}
                      </div>
                    )}
                  </div>
                  {selected && <Check className="h-3.5 w-3.5 text-[#0071e3] shrink-0" />}
                </button>
              );
            })}
          </div>
        </div>
      )}
    </div>
  );
}

export function CascadingGeoSelector({
  stateName,
  stateId,
  districtName,
  marketName,
  onStateChange,
  onDistrictChange,
  onMarketChange,
  lang,
  compact = false,
  className,
}: {
  stateName: string;
  stateId?: string;
  districtName: string;
  marketName: string;
  onStateChange: (name: string, id?: string) => void;
  onDistrictChange: (name: string, id?: string) => void;
  onMarketChange: (name: string, id?: string) => void;
  lang: Lang;
  compact?: boolean;
  className?: string;
}) {
  const [states, setStates] = useState<Array<{ lgd_code: string; name: string; market_count: number }>>([]);
  const [districts, setDistricts] = useState<Array<{ district_lgd_code: string; district_name: string; market_count: number }>>([]);
  const [markets, setMarkets] = useState<Array<{ market_id: string; name: string; district: string; state: string }>>([]);

  useEffect(() => {
    let active = true;
    apiClient
      .getGeoStates(true)
      .then((res) => {
        if (!active) return;
        setStates(
          (res.items || []).map((s) => ({
            lgd_code: String(s.lgd_code || ""),
            name: String(s.name || ""),
            market_count: Number(s.market_count || 0),
          }))
        );
      })
      .catch(() => {});
    return () => {
      active = false;
    };
  }, []);

  useEffect(() => {
    let active = true;
    if (!stateName && !stateId) {
      setDistricts([]);
      return;
    }
    apiClient
      .getGeoDistricts({
        state: stateName || undefined,
        state_id: stateId || undefined,
        has_price_data: true,
        page: 1,
        page_size: 200,
      })
      .then((res) => {
        if (!active) return;
        setDistricts(
          (res.items || []).map((d) => ({
            district_lgd_code: String(d.district_lgd_code || ""),
            district_name: String(d.district_name || ""),
            market_count: Number(d.market_count || 0),
          }))
        );
      })
      .catch(() => {
        if (active) setDistricts([]);
      });
    return () => {
      active = false;
    };
  }, [stateName, stateId]);

  useEffect(() => {
    let active = true;
    apiClient
      .getMarketsPaginated({
        state: stateName || undefined,
        district: districtName || undefined,
        page: 1,
        page_size: 200,
      })
      .then((res) => {
        if (!active) return;
        setMarkets(
          (res.items || []).map((m) => ({
            market_id: String(m.market_id || ""),
            name: String(m.name || ""),
            district: String(m.district || ""),
            state: String(m.state || ""),
          }))
        );
      })
      .catch(() => {
        if (active) setMarkets([]);
      });
    return () => {
      active = false;
    };
  }, [stateName, districtName]);

  const selectCls = compact
    ? "h-9 min-h-[36px] py-1 text-[13px] rounded-[10px] border-[#e5e7eb] bg-[#FFFFFF]"
    : "h-10 rounded-[10px] border-[#e5e7eb] bg-[#FFFFFF]";

  return (
    <div className={cn("grid grid-cols-1 sm:grid-cols-3 gap-2", className)}>
      <div>
        {!compact && (
          <label className="block text-[12px] font-medium text-[#6e6e73] mb-1">
            State / UT
          </label>
        )}
        <Select
          aria-label="State"
          value={stateName}
          className={selectCls}
          onChange={(e) => {
            const val = e.target.value;
            const found = states.find((s) => s.name === val);
            onStateChange(val, found?.lgd_code || "");
          }}
        >
          <option value="">All India</option>
          {states.map((s) => (
            <option key={s.lgd_code} value={s.name}>
              {s.name} ({s.market_count})
            </option>
          ))}
        </Select>
      </div>

      <div>
        {!compact && (
          <label className="block text-[12px] font-medium text-[#6e6e73] mb-1">
            District
          </label>
        )}
        <Select
          aria-label="District"
          value={districtName}
          disabled={!stateName}
          className={selectCls}
          onChange={(e) => {
            const val = e.target.value;
            const found = districts.find((d) => d.district_name === val);
            onDistrictChange(val, found?.district_lgd_code || "");
          }}
        >
          <option value="">All Districts</option>
          {districts.map((d) => (
            <option key={d.district_lgd_code} value={d.district_name}>
              {d.district_name} ({d.market_count})
            </option>
          ))}
        </Select>
      </div>

      <div>
        {!compact && (
          <label className="block text-[12px] font-medium text-[#6e6e73] mb-1">
            Market / APMC
          </label>
        )}
        <Select
          aria-label="Market"
          value={marketName}
          className={selectCls}
          onChange={(e) => {
            const val = e.target.value;
            const found = markets.find((m) => m.name === val);
            onMarketChange(val, found?.market_id || "");
          }}
        >
          <option value="">All Markets</option>
          {marketName && !markets.some((m) => m.name === marketName) && (
            <option value={marketName}>{localizeMarket(marketName, lang)}</option>
          )}
          {markets.map((m) => (
            <option key={m.market_id} value={m.name}>
              {localizeMarket(m.name, lang)}
            </option>
          ))}
        </Select>
      </div>
    </div>
  );
}

