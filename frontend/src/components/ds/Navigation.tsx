"use client";

import React from "react";
import Link from "next/link";
import {
  BarChart3,
  Bell,
  ChevronLeft,
  ChevronRight,
  Compass,
  Database,
  Globe,
  Home,
  LayoutDashboard,
  LineChart,
  MapPin,
  Menu,
  MessageSquare,
  Package,
  Scale,
  Settings,
  Sprout,
  TrendingUp,
  User,
} from "lucide-react";
import { Lang, localizeMarket, TRANSLATIONS } from "@/lib/i18n";
import { cn } from "@/lib/utils";

export interface NavLinkItem {
  href: string;
  label: string;
  icon: React.ComponentType<{ className?: string }>;
}

export function getNavGroups(t: (typeof TRANSLATIONS)[Lang]) {
  const primary: NavLinkItem[] = [
    { href: "/", label: t.nav.dashboard, icon: LayoutDashboard },
    { href: "/prices", label: t.nav.prices, icon: LineChart },
    { href: "/commodities", label: "Commodities (All India)", icon: Package },
    { href: "/geography", label: "States & Districts", icon: Globe },
    { href: "/mandis", label: t.nav.mandis, icon: MapPin },
    { href: "/forecast", label: t.nav.forecast, icon: TrendingUp },
    { href: "/coverage", label: "Dataset Coverage", icon: BarChart3 },
    { href: "/intelligence", label: t.nav.intelligence, icon: Compass },
    { href: "/advice", label: t.nav.advice, icon: Scale },
    { href: "/assistant", label: t.nav.assistant, icon: MessageSquare },
    { href: "/alerts", label: t.nav.alerts, icon: Bell },
  ];
  const account: NavLinkItem[] = [
    { href: "/admin", label: "Data Admin", icon: Database },
    { href: "/profile", label: t.nav.profile, icon: User },
    { href: "/onboarding", label: t.nav.onboarding, icon: Settings },
    { href: "/welcome", label: t.nav.welcome, icon: Home },
  ];
  return { primary, account };
}

export function AppSidebar({
  pathname,
  collapsed,
  onToggleCollapse,
  lang,
  setLang,
  t,
}: {
  pathname: string;
  collapsed: boolean;
  onToggleCollapse: () => void;
  lang: Lang;
  setLang: (lang: Lang) => void;
  t: (typeof TRANSLATIONS)[Lang];
}) {
  const { primary, account } = getNavGroups(t);

  return (
    <aside
      aria-label="Desktop sidebar navigation"
      className={cn(
        "hidden lg:flex flex-col sticky top-0 h-screen border-r border-[#e5e7eb] bg-[#f5f5f7] transition-all duration-200 shrink-0",
        collapsed ? "w-[76px]" : "w-[252px]"
      )}
    >
      {/* Brand Header */}
      <div className="h-16 px-4 flex items-center justify-between border-b border-[#e5e7eb]">
        <Link href="/" className="flex items-center gap-2.5 min-w-0">
          <div className="h-9 w-9 rounded-[10px] bg-[#0071e3] text-[#ffffff] flex items-center justify-center shrink-0">
            <Sprout className="h-5 w-5" aria-hidden="true" />
          </div>
          {!collapsed && (
            <div className="min-w-0">
              <div className="text-[14px] font-semibold text-[#1d1d1f] truncate">{t.brand}</div>
              <div className="text-[11px] text-[#6e6e73] truncate">India Mandi Intel</div>
            </div>
          )}
        </Link>
        <button
          type="button"
          aria-label={collapsed ? "Expand sidebar" : "Collapse sidebar"}
          onClick={onToggleCollapse}
          className="h-8 w-8 rounded-[8px] flex items-center justify-center text-[#6e6e73] hover:bg-[#dbeafe] hover:text-[#0066cc]"
        >
          {collapsed ? <ChevronRight className="h-4 w-4" /> : <ChevronLeft className="h-4 w-4" />}
        </button>
      </div>

      {/* Primary Links */}
      <nav className="flex-1 overflow-y-auto px-3 py-4 space-y-1">
        {primary.map((item) => {
          const Icon = item.icon;
          const active = pathname === item.href;
          return (
            <Link
              key={item.href}
              href={item.href}
              title={collapsed ? item.label : undefined}
              className={cn(
                "flex items-center gap-3 px-3 py-2 rounded-[8px] text-[13px] font-medium transition-colors",
                active
                  ? "bg-[#dbeafe] text-[#0066cc]"
                  : "text-[#6e6e73] hover:bg-[#ffffff] hover:text-[#1d1d1f]"
              )}
            >
              <Icon className={cn("h-4 w-4 shrink-0", active ? "text-[#0071e3]" : "")} aria-hidden="true" />
              {!collapsed && <span className="truncate">{item.label}</span>}
            </Link>
          );
        })}

        <div className="pt-4 mt-4 border-t border-[#e5e7eb] space-y-1">
          {account.map((item) => {
            const Icon = item.icon;
            const active = pathname === item.href;
            return (
              <Link
                key={item.href}
                href={item.href}
                title={collapsed ? item.label : undefined}
                className={cn(
                  "flex items-center gap-3 px-3 py-2 rounded-[8px] text-[13px] font-medium transition-colors",
                  active
                    ? "bg-[#dbeafe] text-[#0066cc]"
                    : "text-[#6e6e73] hover:bg-[#ffffff] hover:text-[#1d1d1f]"
                )}
              >
                <Icon className={cn("h-4 w-4 shrink-0", active ? "text-[#0071e3]" : "")} aria-hidden="true" />
                {!collapsed && <span className="truncate">{item.label}</span>}
              </Link>
            );
          })}
        </div>
      </nav>

      {/* Bottom Language Switcher */}
      <div className="p-3 border-t border-[#e5e7eb]">
        {!collapsed && (
          <div
            role="group"
            aria-label="Language selector"
            className="grid grid-cols-3 rounded-[8px] border border-[#e5e7eb] bg-[#ffffff] p-0.5"
          >
            {(
              [
                { code: "gu", label: "ગુજરાતી" },
                { code: "hi", label: "हिन्दी" },
                { code: "en", label: "EN" },
              ] as const
            ).map((opt) => (
              <button
                key={opt.code}
                type="button"
                onClick={() => setLang(opt.code as Lang)}
                className={cn(
                  "py-1.5 text-[12px] font-medium rounded-[6px] transition-colors",
                  lang === opt.code
                    ? "bg-[#0071e3] text-[#ffffff]"
                    : "text-[#6e6e73] hover:text-[#1d1d1f]"
                )}
              >
                {opt.label}
              </button>
            ))}
          </div>
        )}
      </div>
    </aside>
  );
}

export function MobileHeader({
  lang,
  setLang,
  selectedMarket,
  t,
  onOpenMore,
}: {
  lang: Lang;
  setLang: (lang: Lang) => void;
  selectedMarket: string;
  t: (typeof TRANSLATIONS)[Lang];
  onOpenMore: () => void;
}) {
  return (
    <header className="lg:hidden sticky top-0 z-30 bg-[#ffffff]/95 backdrop-blur border-b border-[#e5e7eb]">
      <div className="px-4 h-14 flex items-center justify-between gap-2">
        <Link href="/" className="flex items-center gap-2 min-w-0">
          <div className="h-8 w-8 rounded-[8px] bg-[#0071e3] text-[#ffffff] flex items-center justify-center shrink-0">
            <Sprout className="h-4 w-4" aria-hidden="true" />
          </div>
          <div className="min-w-0">
            <div className="text-[14px] font-semibold text-[#1d1d1f] truncate">{t.brand}</div>
            <div className="text-[11px] text-[#6e6e73] truncate">
              {selectedMarket === "ALL" ? t.common.all : localizeMarket(selectedMarket, lang)}
            </div>
          </div>
        </Link>

        <div className="flex items-center gap-1.5 shrink-0">
          <div
            role="group"
            aria-label="Language selector"
            className="inline-flex rounded-[8px] border border-[#e5e7eb] bg-[#f5f5f7] p-0.5"
          >
            {(
              [
                { code: "gu", label: "ગુજ" },
                { code: "hi", label: "हि" },
                { code: "en", label: "EN" },
              ] as const
            ).map((opt) => (
              <button
                key={opt.code}
                type="button"
                aria-label={
                  opt.code === "gu" ? "ગુજરાતી" : opt.code === "hi" ? "हिन्दी" : "EN"
                }
                onClick={() => setLang(opt.code as Lang)}
                className={cn(
                  "px-2 py-1 text-[11px] font-medium rounded-[6px]",
                  lang === opt.code ? "bg-[#0071e3] text-[#ffffff]" : "text-[#6e6e73]"
                )}
              >
                {opt.label}
              </button>
            ))}
          </div>

          <button
            type="button"
            aria-label={t.nav.more}
            onClick={onOpenMore}
            className="min-h-[40px] min-w-[40px] rounded-[8px] border border-[#e5e7eb] bg-[#ffffff] flex items-center justify-center text-[#1d1d1f]"
          >
            <Menu className="h-4 w-4" />
          </button>
        </div>
      </div>
    </header>
  );
}

export function BottomNavigation({
  pathname,
  t,
}: {
  pathname: string;
  t: (typeof TRANSLATIONS)[Lang];
}) {
  const items: NavLinkItem[] = [
    { href: "/", label: t.nav.home, icon: Home },
    { href: "/prices", label: t.nav.prices, icon: LineChart },
    { href: "/forecast", label: t.nav.forecast, icon: TrendingUp },
    { href: "/mandis", label: t.nav.markets, icon: MapPin },
    { href: "/profile", label: t.nav.profile, icon: User },
  ];

  return (
    <nav
      aria-label="Mobile bottom navigation"
      className="lg:hidden fixed bottom-0 inset-x-0 z-30 border-t border-[#e5e7eb] bg-[#ffffff]/95 backdrop-blur pb-[env(safe-area-inset-bottom)]"
    >
      <div className="grid grid-cols-5 h-16">
        {items.map((item) => {
          const Icon = item.icon;
          const active = pathname === item.href;
          return (
            <Link
              key={item.href}
              href={item.href}
              className={cn(
                "flex flex-col items-center justify-center gap-0.5 px-1 text-[11px] font-medium min-h-[44px]",
                active ? "text-[#0071e3]" : "text-[#6e6e73]"
              )}
            >
              <Icon className="h-4 w-4" aria-hidden="true" />
              <span className="truncate max-w-[68px]">{item.label}</span>
            </Link>
          );
        })}
      </div>
    </nav>
  );
}

