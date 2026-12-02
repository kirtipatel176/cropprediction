"use client";

import React, { useState } from "react";
import { useRouter } from "next/navigation";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { apiClient } from "@/lib/api";
import { useFarmPrice } from "@/lib/context";
import { Lang, localizeCrop, localizeMarket } from "@/lib/i18n";
import { PageHeader } from "@/components/ds/PageHeader";
import { ErrorState } from "@/components/ds/AlertAndFeedback";
import { Button } from "@/components/ui/button";
import { Input, Select } from "@/components/ui/input";

const onboardingSchema = z.object({
  user_id: z.string().min(2),
  display_name: z.string().min(2),
  preferred_language: z.enum(["gu", "hi", "en"]),
  district: z.string().min(1),
  primary_market: z.string().min(1),
  primary_crop: z.string().min(1),
  enable_notifications: z.boolean(),
  notification_channel: z.enum(["telegram", "whatsapp"]),
  channel_target: z.string().optional(),
  consent_given: z.boolean().refine((v) => v === true, {
    message: "Explicit consent is required",
  }),
});

type OnboardingFormValues = z.infer<typeof onboardingSchema>;

export function OnboardingFlow() {
  const router = useRouter();
  const {
    lang,
    setLang,
    t,
    crops,
    markets,
    userId,
    setUserId,
    setSelectedCrop,
    setSelectedMarket,
  } = useFarmPrice();
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState(false);

  const districts = Array.from(new Set(markets.map((m) => m.district))).sort();

  const form = useForm<OnboardingFormValues>({
    resolver: zodResolver(onboardingSchema),
    defaultValues: {
      user_id: userId,
      display_name: "",
      preferred_language: lang,
      district: districts[0] || "Surat",
      primary_market: markets[0]?.name || "Surat",
      primary_crop: crops[0]?.name_en || "Onion",
      enable_notifications: false,
      notification_channel: "telegram",
      channel_target: "",
      consent_given: false,
    },
  });

  const onSubmit = async (values: OnboardingFormValues) => {
    setSubmitting(true);
    setError(null);
    try {
      await apiClient.registerFarmer({
        user_id: values.user_id,
        display_name: values.display_name,
        preferred_language: values.preferred_language,
        district: values.district,
        preferred_markets: [values.primary_market],
        crops_grown: [values.primary_crop],
        consent_given: values.consent_given,
        enable_notifications: values.enable_notifications,
        notification_channel: values.notification_channel,
        channel_target: values.channel_target,
      });
      setLang(values.preferred_language as Lang);
      setUserId(values.user_id);
      setSelectedCrop(values.primary_crop);
      setSelectedMarket(values.primary_market);
      setSuccess(true);
      setTimeout(() => router.push("/"), 700);
    } catch (err) {
      setError(err instanceof Error ? err.message : t.common.errorLoad);
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="max-w-2xl mx-auto space-y-8">
      <PageHeader
        title={t.onboarding.title}
        subtitle={t.onboarding.subtitle}
      />

      <section className="rounded-[12px] border border-[#e5e7eb] bg-[#FFFFFF] p-5 sm:p-6">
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
                {t.onboarding.name}
              </label>
              <Input
                aria-label={t.onboarding.name}
                placeholder="e.g. Rameshbhai Patel"
                {...form.register("display_name")}
              />
            </div>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <div>
              <label className="block text-[12px] font-medium text-[#6e6e73] mb-1.5">
                Language
              </label>
              <Select aria-label="Language" {...form.register("preferred_language")}>
                <option value="gu">ગુજરાતી (Gujarati)</option>
                <option value="hi">हिन्दी (Hindi)</option>
                <option value="en">English</option>
              </Select>
            </div>
            <div>
              <label className="block text-[12px] font-medium text-[#6e6e73] mb-1.5">
                {t.onboarding.district}
              </label>
              <Select aria-label={t.onboarding.district} {...form.register("district")}>
                {districts.map((d) => (
                  <option key={d} value={d}>
                    {d}
                  </option>
                ))}
              </Select>
            </div>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <div>
              <label className="block text-[12px] font-medium text-[#6e6e73] mb-1.5">
                {t.onboarding.preferredMarkets}
              </label>
              <Select aria-label={t.onboarding.preferredMarkets} {...form.register("primary_market")}>
                {markets.map((m) => (
                  <option key={m.market_id} value={m.name}>
                    {localizeMarket(m.name, lang)}
                  </option>
                ))}
              </Select>
            </div>
            <div>
              <label className="block text-[12px] font-medium text-[#6e6e73] mb-1.5">
                {t.onboarding.cropsGrown}
              </label>
              <Select aria-label={t.onboarding.cropsGrown} {...form.register("primary_crop")}>
                {crops.map((c) => (
                  <option key={c.id} value={c.name_en}>
                    {localizeCrop(c.name_en, lang)}
                  </option>
                ))}
              </Select>
            </div>
          </div>

          <div className="rounded-[10px] border border-[#e5e7eb] bg-[#f5f5f7] p-4 space-y-3">
            <label className="flex items-center gap-2.5 text-[14px] text-[#1d1d1f] cursor-pointer">
              <input
                type="checkbox"
                className="h-4 w-4 accent-[#0071e3]"
                {...form.register("enable_notifications")}
              />
              <span>{t.onboarding.enableAlerts}</span>
            </label>
            {form.watch("enable_notifications") && (
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                <Select aria-label={t.alerts.channel} {...form.register("notification_channel")}>
                  <option value="telegram">Telegram</option>
                  <option value="whatsapp">WhatsApp</option>
                </Select>
                <Input
                  aria-label={t.alerts.target}
                  placeholder={t.alerts.target}
                  {...form.register("channel_target")}
                />
              </div>
            )}
          </div>

          <label className="flex items-start gap-2.5 text-[14px] text-[#1d1d1f] pt-1 cursor-pointer">
            <input
              type="checkbox"
              className="mt-1 h-4 w-4 accent-[#0071e3]"
              {...form.register("consent_given")}
            />
            <span>{t.onboarding.consent}</span>
          </label>
          {form.formState.errors.consent_given && (
            <p className="text-[13px] text-[#d92d20]">
              {form.formState.errors.consent_given.message}
            </p>
          )}

          {error && <ErrorState message={error} />}
          {success && (
            <div className="rounded-[8px] bg-[#dbeafe] border border-[#0071e3]/30 px-3.5 py-2.5 text-[13px] font-medium text-[#0066cc]">
              Profile saved. Redirecting...
            </div>
          )}

          <Button type="submit" className="w-full" disabled={submitting}>
            {submitting ? t.common.loading : t.onboarding.completeBtn}
          </Button>
        </form>
      </section>
    </div>
  );
}
