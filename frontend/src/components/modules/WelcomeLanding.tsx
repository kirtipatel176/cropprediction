"use client";

import React from "react";
import Link from "next/link";
import { ArrowRight, LineChart, MapPin, Scale } from "lucide-react";
import { useFarmPrice } from "@/lib/context";
import { Button } from "@/components/ui/button";

export function WelcomeLanding() {
  const { t } = useFarmPrice();

  const pillars = [
    {
      icon: LineChart,
      title: t.nav.prices,
      body: t.prices.subtitle,
      href: "/prices",
    },
    {
      icon: Scale,
      title: t.nav.forecast,
      body: t.forecast.subtitle,
      href: "/forecast",
    },
    {
      icon: MapPin,
      title: t.nav.mandis,
      body: t.mandis.subtitle,
      href: "/mandis",
    },
  ];

  return (
    <div className="space-y-12 py-4 sm:py-8">
      {/* Editorial Hero */}
      <section className="max-w-3xl space-y-5 pb-10 border-b border-[#e5e7eb]">
        <p className="text-[12px] font-semibold uppercase tracking-wider text-[#0071e3]">
          {t.brand} · {t.brandSub}
        </p>
        <h1 className="text-[30px] sm:text-[40px] font-semibold leading-[1.15] tracking-tight text-[#1d1d1f]">
          {t.welcome.headline}
        </h1>
        <p className="text-[16px] sm:text-[18px] leading-[26px] text-[#6e6e73]">
          {t.welcome.subhead}
        </p>
        <div className="flex flex-wrap items-center gap-3 pt-2">
          <Link href="/onboarding">
            <Button size="lg">
              <span>{t.welcome.ctaStart}</span>
              <ArrowRight className="h-4 w-4 ml-1.5" aria-hidden="true" />
            </Button>
          </Link>
          <Link href="/">
            <Button variant="outline" size="lg">
              {t.welcome.ctaExplore}
            </Button>
          </Link>
        </div>
      </section>

      {/* Three Clear Capabilities */}
      <section className="grid grid-cols-1 md:grid-cols-3 gap-6">
        {pillars.map((item) => {
          const Icon = item.icon;
          return (
            <Link
              key={item.href}
              href={item.href}
              className="group rounded-[12px] border border-[#e5e7eb] bg-[#FFFFFF] p-6 space-y-3 hover:border-[#0071e3]/40 transition-colors"
            >
              <div className="h-10 w-10 rounded-[10px] bg-[#dbeafe] text-[#0071e3] flex items-center justify-center">
                <Icon className="h-5 w-5" aria-hidden="true" />
              </div>
              <h2 className="text-[18px] font-semibold text-[#1d1d1f] group-hover:text-[#0066cc]">
                {item.title}
              </h2>
              <p className="text-[14px] text-[#6e6e73] leading-[21px]">{item.body}</p>
            </Link>
          );
        })}
      </section>
    </div>
  );
}

