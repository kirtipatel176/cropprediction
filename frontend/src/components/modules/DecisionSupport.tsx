"use client";

import React, { useEffect, useState } from "react";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { apiClient, RecommendationResponse } from "@/lib/api";
import { useFarmPrice } from "@/lib/context";
import { ACTION_LABELS, localizeCrop, localizeMarket } from "@/lib/i18n";
import { formatINR } from "@/lib/utils";
import { PageHeader } from "@/components/ds/PageHeader";
import {
  RecommendationScenario,
  RecommendationSummary,
} from "@/components/ds/RecommendationBlocks";
import { EmptyState, ErrorState } from "@/components/ds/AlertAndFeedback";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input, Select } from "@/components/ui/input";

const decisionSchema = z.object({
  crop: z.string().min(1),
  current_market: z.string().min(1),
  harvest_quantity_quintals: z.coerce.number().positive(),
  horizon_days: z.coerce.number().int().min(1).max(90),
  storage_available: z.boolean(),
  storage_cost_per_quintal_per_week: z.coerce.number().min(0),
  transport_cost_per_quintal: z.coerce.number().min(0),
  immediate_cash_required: z.boolean(),
  max_waiting_days: z.coerce.number().int().min(1).max(180),
  consent_given: z.boolean(),
});

type DecisionFormValues = z.infer<typeof decisionSchema>;

export function DecisionSupport() {
  const { lang, t, selectedCrop, selectedMarket, userId, crops, markets } = useFarmPrice();
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<RecommendationResponse | null>(null);
  const [history, setHistory] = useState<Array<Record<string, unknown>>>([]);

  const form = useForm<DecisionFormValues>({
    resolver: zodResolver(decisionSchema),
    defaultValues: {
      crop: selectedCrop,
      current_market: selectedMarket,
      harvest_quantity_quintals: 25,
      horizon_days: 7,
      storage_available: true,
      storage_cost_per_quintal_per_week: 25,
      transport_cost_per_quintal: 45,
      immediate_cash_required: false,
      max_waiting_days: 14,
      consent_given: true,
    },
  });

  useEffect(() => {
    form.setValue("crop", selectedCrop);
    form.setValue("current_market", selectedMarket);
  }, [selectedCrop, selectedMarket, form]);

  useEffect(() => {
    apiClient
      .getAdviceHistory(userId)
      .then((res) => setHistory(res.history || []))
      .catch(() => setHistory([]));
  }, [userId, result]);

  const onSubmit = async (values: DecisionFormValues) => {
    setSubmitting(true);
    setError(null);
    try {
      const res = await apiClient.postRecommendation({
        user_id: userId,
        ...values,
        lang,
        include_nearby_mandis: true,
      });
      setResult(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : t.common.errorLoad);
    } finally {
      setSubmitting(false);
    }
  };

  const dec = result?.decision;
  const actionLabel = dec ? ACTION_LABELS[dec.recommendation]?.[lang] ?? dec.recommendation : "";
  const expScenario = dec?.expected_scenario || null;

  return (
    <div className="space-y-8">
      <PageHeader
        eyebrow={`${localizeCrop(selectedCrop, lang)} · ${localizeMarket(selectedMarket, lang)}`}
        title={t.advice.title}
        subtitle={t.advice.subtitle}
      />

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-8 items-start">
        {/* Form */}
        <section className="lg:col-span-5 rounded-[12px] border border-[#e5e7eb] bg-[#FFFFFF] p-5 sm:p-6">
          <form onSubmit={form.handleSubmit(onSubmit)} className="space-y-4">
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
                <Select aria-label={t.common.market} {...form.register("current_market")}>
                  {markets.map((m) => (
                    <option key={m.market_id} value={m.name}>
                      {localizeMarket(m.name, lang)}
                    </option>
                  ))}
                </Select>
              </div>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
              <div>
                <label className="block text-[12px] font-medium text-[#6e6e73] mb-1.5">
                  {t.advice.harvestQty}
                </label>
                <Input
                  type="number"
                  step="0.5"
                  aria-label={t.advice.harvestQty}
                  {...form.register("harvest_quantity_quintals")}
                />
              </div>
              <div>
                <label className="block text-[12px] font-medium text-[#6e6e73] mb-1.5">
                  {t.advice.horizon}
                </label>
                <Select aria-label={t.advice.horizon} {...form.register("horizon_days")}>
                  <option value={7}>{t.forecast.horizon7}</option>
                  <option value={14}>{t.forecast.horizon14}</option>
                  <option value={30}>{t.forecast.horizon30}</option>
                </Select>
              </div>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
              <div>
                <label className="block text-[12px] font-medium text-[#6e6e73] mb-1.5">
                  {t.advice.storageCost}
                </label>
                <Input
                  type="number"
                  aria-label={t.advice.storageCost}
                  {...form.register("storage_cost_per_quintal_per_week")}
                />
              </div>
              <div>
                <label className="block text-[12px] font-medium text-[#6e6e73] mb-1.5">
                  {t.advice.transportCost}
                </label>
                <Input
                  type="number"
                  aria-label={t.advice.transportCost}
                  {...form.register("transport_cost_per_quintal")}
                />
              </div>
            </div>

            <div>
              <label className="block text-[12px] font-medium text-[#6e6e73] mb-1.5">
                {t.advice.maxWait}
              </label>
              <Input
                type="number"
                aria-label={t.advice.maxWait}
                {...form.register("max_waiting_days")}
              />
            </div>

            <div className="space-y-2.5 pt-2 border-t border-[#e5e7eb]">
              <label className="flex items-center gap-2.5 text-[14px] text-[#1d1d1f] min-h-[36px] cursor-pointer">
                <input
                  type="checkbox"
                  className="h-4 w-4 accent-[#0071e3]"
                  {...form.register("storage_available")}
                />
                <span>{t.advice.storageAvail}</span>
              </label>
              <label className="flex items-center gap-2.5 text-[14px] text-[#1d1d1f] min-h-[36px] cursor-pointer">
                <input
                  type="checkbox"
                  className="h-4 w-4 accent-[#0071e3]"
                  {...form.register("immediate_cash_required")}
                />
                <span>{t.advice.immediateCash}</span>
              </label>
              <label className="flex items-center gap-2.5 text-[14px] text-[#1d1d1f] min-h-[36px] cursor-pointer">
                <input
                  type="checkbox"
                  className="h-4 w-4 accent-[#0071e3]"
                  {...form.register("consent_given")}
                />
                <span>{t.advice.consentLabel}</span>
              </label>
            </div>

            {error && <ErrorState message={error} />}

            <Button type="submit" className="w-full" disabled={submitting}>
              {submitting ? t.common.loading : t.common.submit}
            </Button>
          </form>
        </section>

        {/* Recommendation Results */}
        <section className="lg:col-span-7 space-y-6">
          {!dec ? (
            <EmptyState
              title={t.advice.suggestedAction}
              description={t.advice.subtitle}
            />
          ) : (
            <>
              <RecommendationSummary
                actionLabel={actionLabel}
                explanation={lang === "gu" ? dec.explanation_gu : dec.explanation}
                driverSummary={
                  lang === "gu"
                    ? result?.explanation?.farmer_summary_gu
                    : result?.explanation?.farmer_summary_en
                }
                riskLevel={dec.risk_level}
                riskLabel={t.advice.riskLevel}
                limitations={dec.important_limitations}
              />

              {/* Sell Now vs Expected Wait Comparison */}
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                <div className="rounded-[12px] border border-[#e5e7eb] bg-[#FFFFFF] p-4 space-y-1">
                  <div className="text-[12px] text-[#6e6e73]">{t.advice.currentNet}</div>
                  <div className="text-[26px] font-semibold tabular-nums text-[#1d1d1f]">
                    {formatINR(dec.current_estimated_net_lot_value)}
                  </div>
                  <div className="text-[12px] text-[#6e6e73] tabular-nums">
                    {formatINR(dec.current_estimated_net_value)} / {t.common.quintal}
                  </div>
                </div>
                <div className="rounded-[12px] border border-[#e5e7eb] bg-[#FFFFFF] p-4 space-y-1">
                  <div className="text-[12px] text-[#6e6e73]">
                    {t.advice.expectedOutcome} (+{dec.horizon_days}d)
                  </div>
                  <div className="text-[26px] font-semibold tabular-nums text-[#0071e3]">
                    {formatINR(dec.expected_future_net_lot_value)}
                  </div>
                  <div className="text-[12px] text-[#6e6e73] tabular-nums">
                    {formatINR(dec.expected_future_net_value)} / {t.common.quintal}
                  </div>
                </div>
              </div>

              {/* Explicit Net Value Calculation Breakdown */}
              {expScenario && (
                <div className="rounded-[12px] border border-[#e5e7eb] bg-[#f5f5f7] p-4 space-y-2.5">
                  <div className="text-[13px] font-semibold text-[#1d1d1f]">
                    {t.advice.calculationTitle}
                  </div>
                  <p className="text-[13px] text-[#6e6e73] leading-[20px]">
                    {t.calculation.formula}
                  </p>
                  <div className="grid grid-cols-2 sm:grid-cols-5 gap-3 pt-2 border-t border-[#e5e7eb] text-[13px] tabular-nums">
                    <div>
                      <div className="text-[11px] text-[#6e6e73]">{t.calculation.saleValue}</div>
                      <div className="font-semibold text-[#1d1d1f]">
                        {formatINR(expScenario.gross_selling_value_lot)}
                      </div>
                    </div>
                    <div>
                      <div className="text-[11px] text-[#6e6e73]">{t.calculation.storage}</div>
                      <div className="font-medium text-[#d92d20]">
                        −{formatINR(expScenario.storage_expenses_lot)}
                      </div>
                    </div>
                    <div>
                      <div className="text-[11px] text-[#6e6e73]">{t.calculation.marketCharges}</div>
                      <div className="font-medium text-[#d92d20]">
                        −{formatINR(expScenario.future_selling_expenses_lot)}
                      </div>
                    </div>
                    <div>
                      <div className="text-[11px] text-[#6e6e73]">{t.calculation.spoilage}</div>
                      <div className="font-medium text-[#d92d20]">
                        −{formatINR(expScenario.expected_spoilage_loss_lot)}
                      </div>
                    </div>
                    <div>
                      <div className="text-[11px] text-[#6e6e73]">{t.calculation.netValue}</div>
                      <div className="font-semibold text-[#0071e3]">
                        {formatINR(expScenario.future_net_value_lot)}
                      </div>
                    </div>
                  </div>
                </div>
              )}

              {/* Scenario Cards */}
              <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
                <RecommendationScenario
                  title={t.advice.downside}
                  scenario={dec.downside_scenario}
                  accent="negative"
                />
                <RecommendationScenario
                  title={t.advice.expectedOutcome}
                  scenario={dec.expected_scenario}
                  accent="neutral"
                />
                <RecommendationScenario
                  title={t.advice.upside}
                  scenario={dec.upside_scenario}
                  accent="positive"
                />
              </div>
            </>
          )}
        </section>
      </div>

      {/* Saved Recommendation History */}
      <section className="pt-6 border-t border-[#e5e7eb] space-y-3">
        <h2 className="text-[18px] font-semibold text-[#1d1d1f]">{t.advice.historyTitle}</h2>
        {history.length === 0 ? (
          <p className="text-[14px] text-[#6e6e73]">{t.common.noData}</p>
        ) : (
          <div className="divide-y divide-[#e5e7eb] border-t border-b border-[#e5e7eb]">
            {history.slice(0, 6).map((item, idx) => (
              <div
                key={idx}
                className="py-3 flex flex-wrap items-center justify-between gap-3 text-[14px]"
              >
                <div>
                  <span className="font-medium text-[#1d1d1f]">
                    {localizeCrop(String(item.crop || selectedCrop), lang)} ·{" "}
                    {localizeMarket(String(item.market || selectedMarket), lang)}
                  </span>
                  <div className="text-[12px] text-[#6e6e73]">
                    {String(item.created_at || item.date || "")}
                  </div>
                </div>
                <Badge tone="neutral">
                  {ACTION_LABELS[String(item.recommendation || "")]?.[lang] ||
                    String(item.recommendation || "—")}
                </Badge>
              </div>
            ))}
          </div>
        )}
      </section>
    </div>
  );
}
