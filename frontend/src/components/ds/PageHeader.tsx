"use client";

import React from "react";
import { cn } from "@/lib/utils";

interface PageHeaderProps {
  eyebrow?: string;
  title: string;
  subtitle?: string;
  actions?: React.ReactNode;
  className?: string;
}

export function PageHeader({ eyebrow, title, subtitle, actions, className }: PageHeaderProps) {
  return (
    <header
      className={cn(
        "flex flex-col sm:flex-row sm:items-end sm:justify-between gap-4 pb-5 border-b border-[#e5e7eb]",
        className
      )}
    >
      <div className="min-w-0 max-w-2xl">
        {eyebrow && (
          <p className="text-[12px] font-medium leading-[16px] text-[#0071e3] mb-1">{eyebrow}</p>
        )}
        <h1 className="text-[26px] sm:text-[30px] lg:text-[33px] font-semibold leading-tight tracking-tight text-[#1d1d1f]">
          {title}
        </h1>
        {subtitle && (
          <p className="text-[14px] sm:text-[15px] leading-[22px] text-[#6e6e73] mt-1.5">
            {subtitle}
          </p>
        )}
      </div>
      {actions && <div className="shrink-0 flex flex-wrap items-center gap-2">{actions}</div>}
    </header>
  );
}
