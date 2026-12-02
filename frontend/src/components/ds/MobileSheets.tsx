"use client";

import React from "react";
import { X } from "lucide-react";

export function MobileBottomSheet({
  open,
  title,
  onClose,
  children,
}: {
  open: boolean;
  title: string;
  onClose: () => void;
  children: React.ReactNode;
}) {
  if (!open) return null;
  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-label={title}
      className="fixed inset-0 z-50 flex items-end md:items-center justify-center bg-[#1d1d1f]/40"
    >
      <div className="w-full md:max-w-lg rounded-t-[16px] md:rounded-[12px] bg-[#FFFFFF] border-t md:border border-[#e5e7eb] max-h-[85vh] overflow-y-auto p-5 pb-8">
        <div className="flex items-center justify-between pb-3 mb-4 border-b border-[#e5e7eb]">
          <h3 className="text-[17px] font-semibold text-[#1d1d1f]">{title}</h3>
          <button
            type="button"
            aria-label="Close"
            onClick={onClose}
            className="min-h-[40px] min-w-[40px] flex items-center justify-center rounded-[8px] text-[#6e6e73] hover:bg-[#f5f5f7]"
          >
            <X className="h-5 w-5" />
          </button>
        </div>
        {children}
      </div>
    </div>
  );
}

export function FilterDrawer({
  open,
  title,
  onClose,
  children,
}: {
  open: boolean;
  title: string;
  onClose: () => void;
  children: React.ReactNode;
}) {
  return (
    <MobileBottomSheet open={open} title={title} onClose={onClose}>
      <div className="space-y-4">{children}</div>
    </MobileBottomSheet>
  );
}

