"use client";

import React from "react";
import { AlertCircle, Bell, CheckCircle2, Info } from "lucide-react";
import { cn } from "@/lib/utils";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";

export function AlertItem({
  title,
  message,
  date,
  severity = "medium",
  unread = false,
  onToggleRead,
}: {
  title: string;
  message: string;
  date?: string;
  severity?: string;
  unread?: boolean;
  onToggleRead?: () => void;
}) {
  const tone =
    severity === "high" || severity === "critical"
      ? "danger"
      : severity === "medium"
      ? "warning"
      : "neutral";

  return (
    <div
      className={cn(
        "py-3.5 px-4 flex items-start justify-between gap-3 border-b border-[#e5e7eb] last:border-b-0",
        unread ? "bg-[#f5f5f7]" : "bg-[#FFFFFF]"
      )}
    >
      <div className="flex items-start gap-3 min-w-0">
        <Bell
          className={cn(
            "h-4 w-4 mt-1 shrink-0",
            tone === "danger"
              ? "text-[#d92d20]"
              : tone === "warning"
              ? "text-[#B77B24]"
              : "text-[#0071e3]"
          )}
          aria-hidden="true"
        />
        <div className="min-w-0">
          <div className="flex flex-wrap items-center gap-2">
            <span className="text-[14px] font-semibold text-[#1d1d1f]">{title}</span>
            <Badge tone={tone}>{severity}</Badge>
            {unread && (
              <span className="h-2 w-2 rounded-full bg-[#0071e3]" aria-label="Unread alert" />
            )}
          </div>
          <p className="text-[14px] text-[#6e6e73] mt-1 leading-[20px]">{message}</p>
          {date && <p className="text-[12px] text-[#6e6e73] mt-1 tabular-nums">{date}</p>}
        </div>
      </div>
      {onToggleRead && (
        <button
          type="button"
          onClick={onToggleRead}
          className="text-[12px] font-medium text-[#0071e3] hover:underline shrink-0 py-1 px-2"
        >
          {unread ? "Mark read" : "Read"}
        </button>
      )}
    </div>
  );
}

export function EmptyState({
  title,
  description,
  action,
}: {
  title: string;
  description?: string;
  action?: React.ReactNode;
}) {
  return (
    <div className="rounded-[12px] bg-[#f5f5f7] border border-[#e5e7eb] py-10 px-6 text-center">
      <Info className="h-6 w-6 text-[#6e6e73] mx-auto mb-2" aria-hidden="true" />
      <div className="text-[15px] font-medium text-[#1d1d1f]">{title}</div>
      {description && <p className="text-[13px] text-[#6e6e73] mt-1 max-w-md mx-auto">{description}</p>}
      {action && <div className="mt-4">{action}</div>}
    </div>
  );
}

export function LoadingSkeleton({ rows = 3, height = "h-24" }: { rows?: number; height?: string }) {
  return (
    <div className="space-y-3" aria-busy="true" aria-label="Loading">
      {Array.from({ length: rows }).map((_, i) => (
        <div key={i} className={cn("w-full rounded-[12px] bg-[#f5f5f7] animate-pulse", height)} />
      ))}
    </div>
  );
}

export function ErrorState({
  message,
  retryLabel = "Try again",
  onRetry,
}: {
  message: string;
  retryLabel?: string;
  onRetry?: () => void;
}) {
  return (
    <div
      role="alert"
      className="rounded-[12px] border border-[#d92d20]/30 bg-[#fef3f2] p-4 flex flex-wrap items-center justify-between gap-3"
    >
      <div className="flex items-center gap-2.5 text-[14px] text-[#d92d20]">
        <AlertCircle className="h-4 w-4 shrink-0" aria-hidden="true" />
        <span>{message}</span>
      </div>
      {onRetry && (
        <Button variant="outline" size="sm" onClick={onRetry}>
          {retryLabel}
        </Button>
      )}
    </div>
  );
}

export function ConfirmationDialog({
  open,
  title,
  description,
  confirmLabel = "Confirm",
  cancelLabel = "Cancel",
  destructive = false,
  onConfirm,
  onCancel,
}: {
  open: boolean;
  title: string;
  description: string;
  confirmLabel?: string;
  cancelLabel?: string;
  destructive?: boolean;
  onConfirm: () => void;
  onCancel: () => void;
}) {
  if (!open) return null;
  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-labelledby="confirm-dialog-title"
      className="fixed inset-0 z-50 flex items-center justify-center bg-[#1d1d1f]/40 p-4"
    >
      <div className="w-full max-w-md rounded-[12px] border border-[#e5e7eb] bg-[#FFFFFF] p-6 shadow-lg">
        <div className="flex items-start gap-3">
          <CheckCircle2
            className={cn("h-5 w-5 mt-0.5 shrink-0", destructive ? "text-[#d92d20]" : "text-[#0071e3]")}
          />
          <div>
            <h3 id="confirm-dialog-title" className="text-[17px] font-semibold text-[#1d1d1f]">
              {title}
            </h3>
            <p className="text-[14px] text-[#6e6e73] mt-1.5 leading-[20px]">{description}</p>
          </div>
        </div>
        <div className="mt-6 flex justify-end gap-2.5">
          <Button type="button" variant="outline" size="sm" onClick={onCancel}>
            {cancelLabel}
          </Button>
          <Button
            type="button"
            variant={destructive ? "destructive" : "default"}
            size="sm"
            onClick={onConfirm}
          >
            {confirmLabel}
          </Button>
        </div>
      </div>
    </div>
  );
}

