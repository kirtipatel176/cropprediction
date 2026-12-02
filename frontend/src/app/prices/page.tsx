"use client";

import React, { useEffect, useState } from "react";
import { Database, TrendingUp } from "lucide-react";
import { PriceExplorer } from "@/components/modules/PriceExplorer";
import { NationwidePriceArchive } from "@/components/modules/NationwidePriceArchive";

type PriceTab = "explorer" | "archive";

export default function PricesPage() {
  const [tab, setTab] = useState<PriceTab>("explorer");

  useEffect(() => {
    if (typeof window !== "undefined") {
      const sp = new URLSearchParams(window.location.search);
      if (sp.get("state") || sp.get("commodity") || sp.get("market") || sp.get("tab") === "archive") {
        setTab("archive");
      }
    }
  }, []);

  return (
    <div className="space-y-6">
      <div
        role="tablist"
        aria-label="Market Prices views"
        className="inline-flex flex-wrap items-center gap-1 rounded-[10px] border border-[#e5e7eb] bg-[#f5f5f7] p-1"
      >
        <button
          type="button"
          role="tab"
          aria-selected={tab === "explorer"}
          onClick={() => setTab("explorer")}
          className={`inline-flex items-center gap-2 rounded-[8px] px-3.5 py-2 text-xs font-medium transition-colors ${
            tab === "explorer"
              ? "bg-[#FFFFFF] text-[#1d1d1f] shadow-xs border border-[#e5e7eb]"
              : "text-[#6e6e73] hover:text-[#1d1d1f]"
          }`}
        >
          <TrendingUp className="h-3.5 w-3.5 text-[#0071e3]" />
          Crop Price Explorer
        </button>
        <button
          type="button"
          role="tab"
          aria-selected={tab === "archive"}
          onClick={() => setTab("archive")}
          className={`inline-flex items-center gap-2 rounded-[8px] px-3.5 py-2 text-xs font-medium transition-colors ${
            tab === "archive"
              ? "bg-[#FFFFFF] text-[#1d1d1f] shadow-xs border border-[#e5e7eb]"
              : "text-[#6e6e73] hover:text-[#1d1d1f]"
          }`}
        >
          <Database className="h-3.5 w-3.5 text-[#0071e3]" />
          All-India Historical Archive (2001–2026)
        </button>
      </div>

      {tab === "explorer" ? <PriceExplorer /> : <NationwidePriceArchive />}
    </div>
  );
}
