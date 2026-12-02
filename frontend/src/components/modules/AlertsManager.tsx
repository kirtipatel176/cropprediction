"use client";

import React, { useEffect, useState } from "react";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { AnomalyItem, apiClient } from "@/lib/api";
import { useFarmPrice } from "@/lib/context";
import { localizeCrop, localizeMarket } from "@/lib/i18n";
import { formatPct } from "@/lib/utils";
import { PageHeader } from "@/components/ds/PageHeader";
import { AlertItem, EmptyState, ErrorState } from "@/components/ds/AlertAndFeedback";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input, Select } from "@/components/ui/input";

const alertSchema = z.object({
  user_id: z.string().min(2),
  crop: z.string().min(1),
  market: z.string().min(1),
  channel: z.enum(["telegram", "whatsapp"]),
  channel_target: z.string().optional(),
  price_increase_pct: z.coerce.number().min(0.5).max(100),
  price_decrease_pct: z.coerce.number().min(-100).max(-0.5),
  better_mandi_net_gain_pct: z.coerce.number().min(0.5).max(100),
  cooldown_hours: z.coerce.number().int().min(1).max(168),
  enabled: z.boolean(),
  consent_given: z.boolean(),
});

type AlertFormValues = z.infer<typeof alertSchema>;

export function AlertsManager() {
  const { lang, t, selectedCrop, selectedMarket, userId, setUserId, crops, markets } =
    useFarmPrice();
  const [statusMsg, setStatusMsg] = useState<string | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [history, setHistory] = useState<Array<Record<string, unknown>>>([]);
  const [anomalies, setAnomalies] = useState<AnomalyItem[]>([]);
  const [readIds, setReadIds] = useState<Record<string, boolean>>({});

  const form = useForm<AlertFormValues>({
    resolver: zodResolver(alertSchema),
    defaultValues: {
      user_id: userId,
      crop: selectedCrop,
      market: selectedMarket,
      channel: "telegram",
      channel_target: "",
      price_increase_pct: 8,
      price_decrease_pct: -6,
      better_mandi_net_gain_pct: 5,
      cooldown_hours: 24,
      enabled: true,
      consent_given: true,
    },
  });

  const loadHistory = (uid: string) => {
    apiClient
      .getNotificationHistory(uid)
      .then((res) => setHistory(res.items || []))
      .catch(() => setHistory([]));
  };

  useEffect(() => {
    loadHistory(userId);
    apiClient
      .getAnomalies(selectedCrop, undefined, 60)
      .then((res) => setAnomalies(res.anomalies || []))
      .catch(() => setAnomalies([]));
  }, [userId, selectedCrop]);

  const onSubmit = async (values: AlertFormValues) => {
    setStatusMsg(null);
    setErrorMsg(null);
    try {
      setUserId(values.user_id);
      await apiClient.subscribeNotifications({
        ...values,
        lang,
      });
      setStatusMsg("Subscription saved.");
      loadHistory(values.user_id);
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : t.common.errorLoad);
    }
  };

  return (
    <div className="space-y-8">
      <PageHeader
        eyebrow={`${localizeCrop(selectedCrop, lang)} · ${localizeMarket(selectedMarket, lang)}`}
        title={t.alerts.title}
        subtitle={t.alerts.subtitle}
      />

      {/* Market Signal Feed */}
      <section className="space-y-3">
        <h2 className="text-[18px] font-semibold text-[#1d1d1f]">
          {t.dashboard.importantAlerts}
        </h2>
        {anomalies.length === 0 ? (
          <EmptyState title={t.dashboard.noAlerts} />
        ) : (
          <div className="rounded-[12px] border border-[#e5e7eb] overflow-hidden">
            {anomalies.slice(0, 6).map((anom, idx) => {
              const id = `${anom.market}-${anom.detection_date}-${idx}`;
              const isRead = Boolean(readIds[id]);
              return (
                <AlertItem
                  key={id}
                  title={`${localizeMarket(anom.market, lang)} · ${formatPct(anom.deviation_percentage)}`}
                  message={anom.explanation}
                  date={anom.detection_date}
                  severity={anom.severity}
                  unread={!isRead}
                  onToggleRead={() =>
                    setReadIds((prev) => ({ ...prev, [id]: !prev[id] }))
                  }
                />
              );
            })}
          </div>
        )}
      </section>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-8 items-start">
        {/* Subscription Form */}
        <section className="lg:col-span-6 rounded-[12px] border border-[#e5e7eb] bg-[#FFFFFF] p-5 sm:p-6">
          <form onSubmit={form.handleSubmit(onSubmit)} className="space-y-4">
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
              <div>
                <label className="block text-[12px] font-medium text-[#6e6e73] mb-1.5">
                  {t.alerts.userId}
                </label>
                <Input aria-label={t.alerts.userId} {...form.register("user_id")} />
              </div>
              <div>
                <label className="block text-[12px] font-medium text-[#6e6e73] mb-1.5">
                  {t.alerts.channel}
                </label>
                <Select aria-label={t.alerts.channel} {...form.register("channel")}>
                  <option value="telegram">Telegram</option>
                  <option value="whatsapp">WhatsApp</option>
                </Select>
              </div>
            </div>

            <div>
              <label className="block text-[12px] font-medium text-[#6e6e73] mb-1.5">
                {t.alerts.target}
              </label>
              <Input
                aria-label={t.alerts.target}
                placeholder="+91... or Telegram chat ID"
                {...form.register("channel_target")}
              />
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
              <div>
                <label className="block text-[12px] font-medium text-[#6e6e73] mb-1.5">
                  {t.common.crop}
                </label>
                <Select aria-label={t.common.crop} {...form.register("crop")}>
                  {crops.map((c) => (
                    <option key={c.id} value={c.name_en}>
                      {localizeCrop(c.name_en, lang)}
                    </option>
                  ))}
                </Select>
              </div>
              <div>
                <label className="block text-[12px] font-medium text-[#6e6e73] mb-1.5">
                  {t.common.market}
                </label>
                <Select aria-label={t.common.market} {...form.register("market")}>
                  {markets.map((m) => (
                    <option key={m.market_id} value={m.name}>
                      {localizeMarket(m.name, lang)}
                    </option>
                  ))}
                </Select>
              </div>
            </div>

            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="block text-[12px] font-medium text-[#6e6e73] mb-1.5">
                  {t.alerts.incPct}
                </label>
                <Input
                  type="number"
                  step="0.5"
                  aria-label={t.alerts.incPct}
                  {...form.register("price_increase_pct")}
                />
              </div>
              <div>
                <label className="block text-[12px] font-medium text-[#6e6e73] mb-1.5">
                  {t.alerts.decPct}
                </label>
                <Input
                  type="number"
                  step="0.5"
                  aria-label={t.alerts.decPct}
                  {...form.register("price_decrease_pct")}
                />
              </div>
            </div>

            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="block text-[12px] font-medium text-[#6e6e73] mb-1.5">
                  {t.alerts.mandiGainPct}
                </label>
                <Input
                  type="number"
                  step="0.5"
                  aria-label={t.alerts.mandiGainPct}
                  {...form.register("better_mandi_net_gain_pct")}
                />
              </div>
              <div>
                <label className="block text-[12px] font-medium text-[#6e6e73] mb-1.5">
                  {t.alerts.cooldown}
                </label>
                <Input
                  type="number"
                  aria-label={t.alerts.cooldown}
                  {...form.register("cooldown_hours")}
                />
              </div>
            </div>

            <label className="flex items-center gap-2.5 text-[14px] text-[#1d1d1f] min-h-[36px] cursor-pointer">
              <input
                type="checkbox"
                className="h-4 w-4 accent-[#0071e3]"
                {...form.register("consent_given")}
              />
              <span>{t.alerts.consent}</span>
            </label>

            {errorMsg && <ErrorState message={errorMsg} />}
            {statusMsg && (
              <div className="rounded-[8px] bg-[#dbeafe] border border-[#0071e3]/30 px-3.5 py-2.5 text-[13px] font-medium text-[#0066cc]">
                {statusMsg}
              </div>
            )}

            <Button type="submit" className="w-full">
              {t.alerts.subscribeBtn}
            </Button>
          </form>
        </section>

        {/* Delivery History */}
        <section className="lg:col-span-6 space-y-3">
          <h2 className="text-[18px] font-semibold text-[#1d1d1f]">
            {t.alerts.historyTitle}
          </h2>
          {history.length === 0 ? (
            <EmptyState title={t.common.noData} />
          ) : (
            <div className="divide-y divide-[#e5e7eb] border-t border-b border-[#e5e7eb]">
              {history.map((item, idx) => (
                <div key={idx} className="py-3 flex items-start justify-between gap-3 text-[14px]">
                  <div className="space-y-1">
                    <div className="font-medium text-[#1d1d1f]">
                      {String(item.alert_type || "Market Alert")}
                    </div>
                    <p className="text-[13px] text-[#6e6e73]">
                      {String(item.message || "")}
                    </p>
                    <div className="text-[12px] text-[#6e6e73] tabular-nums">
                      {String(item.sent_at || item.created_at || "")}
                    </div>
                  </div>
                  <Badge tone="neutral">{String(item.channel || "telegram")}</Badge>
                </div>
              ))}
            </div>
          )}
        </section>
      </div>
    </div>
  );
}
