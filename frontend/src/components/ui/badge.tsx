import * as React from "react";
import { cn } from "@/lib/utils";

type BadgeTone = "neutral" | "success" | "warning" | "danger" | "info";

const TONE_CLASSES: Record<BadgeTone, string> = {
  neutral: "bg-[#f5f5f7] text-[#1d1d1f] border border-[#e5e7eb]",
  success: "bg-[#eef7f2] text-[#1d7a47] border border-[#1d7a47]/20",
  warning: "bg-[#fef9ee] text-[#b45309] border border-[#b45309]/20",
  danger: "bg-[#fef3f2] text-[#d92d20] border border-[#d92d20]/20",
  info: "bg-[#dbeafe] text-[#0066cc] border border-[#0071e3]/20",
};

export function Badge({
  tone = "neutral",
  className,
  ...props
}: React.HTMLAttributes<HTMLSpanElement> & { tone?: BadgeTone }) {
  return (
    <span
      className={cn(
        "inline-flex items-center gap-1 rounded-full px-2.5 py-0.5 text-[12px] font-medium leading-[16px]",
        TONE_CLASSES[tone],
        className
      )}
      {...props}
    />
  );
}
