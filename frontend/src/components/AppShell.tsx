"use client";

import React, { useState } from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { Bell, User } from "lucide-react";
import { useFarmPrice } from "@/lib/context";
import {
  CascadingGeoSelector,
  SearchableCommoditySelector,
  SegmentedUnitControl,
} from "@/components/ds/Selectors";
import {
  AppSidebar,
  BottomNavigation,
  MobileHeader,
  getNavGroups,
} from "@/components/ds/Navigation";
import { MobileBottomSheet } from "@/components/ds/MobileSheets";
import { cn } from "@/lib/utils";

export function AppShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname() || "/";
  const {
    lang,
    setLang,
    t,
    selectedCrop,
    setSelectedCrop,
    selectedState,
    selectedStateId,
    setGeoState,
    selectedDistrict,
    setGeoDistrict,
    selectedMarket,
    selectedMarketId,
    setSelectedMarket,
    displayUnit,
    setDisplayUnit,
    crops,
  } = useFarmPrice();

  const [collapsed, setCollapsed] = useState(false);
  const [moreOpen, setMoreOpen] = useState(false);
  const { primary, account } = getNavGroups(t);
  const secondaryMobileLinks = [
    ...primary.filter((item) => !["/", "/prices", "/forecast", "/mandis"].includes(item.href)),
    ...account,
  ];

  const activeNav = [...primary, ...account].find((item) => item.href === pathname);

  return (
    <div className="min-h-screen bg-[#ffffff] text-[#1d1d1f] flex flex-col lg:flex-row">
      {/* Desktop Sticky Collapsible Sidebar */}
      <AppSidebar
        pathname={pathname}
        collapsed={collapsed}
        onToggleCollapse={() => setCollapsed((v) => !v)}
        lang={lang}
        setLang={setLang}
        t={t}
      />

      {/* Main Column */}
      <div className="flex-1 min-w-0 flex flex-col min-h-screen">
        {/* Mobile & Tablet Header */}
        <MobileHeader
          lang={lang}
          setLang={setLang}
          selectedMarket={selectedMarket}
          t={t}
          onOpenMore={() => setMoreOpen(true)}
        />

        {/* Apple Minimal Light Sticky Filter Navbar */}
        <div className="sticky top-14 lg:top-0 z-20 bg-[#ffffff]/90 backdrop-blur-xl border-b border-[#e5e7eb]">
          <div className="mx-auto max-w-[1280px] px-4 sm:px-6 lg:px-8 py-2.5 flex flex-wrap items-center justify-between gap-2.5">
            <div className="flex flex-wrap items-center gap-2 flex-1 min-w-0">
              {activeNav && (
                <nav aria-label="Breadcrumb" className="hidden xl:flex items-center gap-1.5 text-[12px] text-[#6e6e73] pr-2 mr-1 border-r border-[#e5e7eb] shrink-0">
                  <Link href="/" className="hover:text-[#1d1d1f] transition-colors">
                    {t.brand}
                  </Link>
                  <span>/</span>
                  <span className="font-medium text-[#1d1d1f]">{activeNav.label}</span>
                </nav>
              )}
              <div className="w-44 sm:w-52 shrink-0">
                <SearchableCommoditySelector
                  value={selectedCrop}
                  onChange={setSelectedCrop}
                  lang={lang}
                  marketId={selectedMarketId || undefined}
                  fallbackCrops={crops}
                  compact
                />
              </div>
              <div className="flex-1 min-w-[260px] max-w-[540px]">
                <CascadingGeoSelector
                  stateName={selectedState}
                  stateId={selectedStateId}
                  districtName={selectedDistrict}
                  marketName={selectedMarket}
                  onStateChange={setGeoState}
                  onDistrictChange={setGeoDistrict}
                  onMarketChange={setSelectedMarket}
                  lang={lang}
                  compact
                />
              </div>
              <SegmentedUnitControl
                value={displayUnit}
                onChange={setDisplayUnit}
                className="shrink-0"
              />
            </div>

            {/* Desktop quick utility icons */}
            <div className="hidden lg:flex items-center gap-2 shrink-0">
              <Link
                href="/alerts"
                aria-label={t.nav.alerts}
                className={cn(
                  "h-9 w-9 rounded-[8px] border border-[#e5e7eb] flex items-center justify-center transition-colors",
                  pathname === "/alerts"
                    ? "bg-[#dbeafe] text-[#0066cc] border-[#0071e3]/30"
                    : "bg-[#ffffff] text-[#6e6e73] hover:bg-[#f5f5f7] hover:text-[#1d1d1f]"
                )}
              >
                <Bell className="h-4 w-4" aria-hidden="true" />
              </Link>
              <Link
                href="/profile"
                aria-label={t.nav.profile}
                className={cn(
                  "h-9 w-9 rounded-[8px] border border-[#e5e7eb] flex items-center justify-center transition-colors",
                  pathname === "/profile"
                    ? "bg-[#dbeafe] text-[#0066cc] border-[#0071e3]/30"
                    : "bg-[#ffffff] text-[#6e6e73] hover:bg-[#f5f5f7] hover:text-[#1d1d1f]"
                )}
              >
                <User className="h-4 w-4" aria-hidden="true" />
              </Link>
            </div>
          </div>
        </div>

        {/* Main Workspace Container */}
        <main className="flex-1 w-full mx-auto max-w-[1280px] px-4 sm:px-6 lg:px-8 py-6 sm:py-8 pb-24 lg:pb-12">
          {children}
        </main>

        {/* Restrained Footer */}
        <footer className="border-t border-[#e5e7eb] bg-[#f5f5f7] pb-20 lg:pb-0">
          <div className="mx-auto max-w-[1280px] px-4 sm:px-6 lg:px-8 py-5 flex flex-col sm:flex-row sm:items-center sm:justify-between gap-2 text-[12px] text-[#6e6e73]">
            <p className="max-w-3xl">{t.common.disclaimer}</p>
            <span className="shrink-0 font-medium text-[#1d1d1f]">FarmPrice Advisor · India APMC</span>
          </div>
        </footer>
      </div>

      {/* Mobile Bottom Navigation */}
      <BottomNavigation pathname={pathname} t={t} />

      {/* Mobile More Navigation Sheet */}
      <MobileBottomSheet
        open={moreOpen}
        title={t.nav.more}
        onClose={() => setMoreOpen(false)}
      >
        <div className="space-y-1.5">
          {secondaryMobileLinks.map((item) => {
            const Icon = item.icon;
            const active = pathname === item.href;
            return (
              <Link
                key={item.href}
                href={item.href}
                onClick={() => setMoreOpen(false)}
                className={cn(
                  "flex items-center gap-3 px-3.5 py-3 rounded-[10px] text-[15px] font-medium min-h-[44px]",
                  active
                    ? "bg-[#dbeafe] text-[#0066cc]"
                    : "text-[#1d1d1f] hover:bg-[#f5f5f7]"
                )}
              >
                <Icon className="h-4 w-4 shrink-0 text-[#0071e3]" aria-hidden="true" />
                <span>{item.label}</span>
              </Link>
            );
          })}
        </div>
      </MobileBottomSheet>
    </div>
  );
}
