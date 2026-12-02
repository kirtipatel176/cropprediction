"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { ShieldCheck } from "lucide-react";
import { apiClient } from "@/lib/api";
import { useFarmPrice } from "@/lib/context";
import { Lang, localizeCrop, localizeMarket } from "@/lib/i18n";
import { PageHeader } from "@/components/ds/PageHeader";
import { ConfirmationDialog, ErrorState } from "@/components/ds/AlertAndFeedback";
import { Button } from "@/components/ui/button";
import { Input, Select } from "@/components/ui/input";

export function ProfileSettings() {
  const {
    lang,
    setLang,
    t,
    crops,
    markets,
    userId,
    setUserId,
    selectedCrop,
    setSelectedCrop,
    selectedMarket,
    setSelectedMarket,
  } = useFarmPrice();

  const [displayName, setDisplayName] = useState("");
  const [district, setDistrict] = useState("Surat");
  const [storageCapacity, setStorageCapacity] = useState("25");
  const [defaultVehicle, setDefaultVehicle] = useState("pickup");
  const [saving, setSaving] = useState(false);
  const [statusMsg, setStatusMsg] = useState<string | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [confirmRevoke, setConfirmRevoke] = useState(false);

  const districts = Array.from(new Set(markets.map((m) => m.district).filter(Boolean))).sort();

  useEffect(() => {
    apiClient
      .getFarmerProfile(userId)
      .then((profile) => {
        if (profile.display_name) setDisplayName(String(profile.display_name));
        if (profile.district) setDistrict(String(profile.district));
        if (Array.isArray(profile.crops_grown) && profile.crops_grown[0]) {
          setSelectedCrop(String(profile.crops_grown[0]));
        }
        if (Array.isArray(profile.preferred_markets) && profile.preferred_markets[0]) {
          setSelectedMarket(String(profile.preferred_markets[0]));
        }
      })
      .catch(() => {
        // Profile may not be registered yet; keep workspace selections
      });
  }, [userId, setSelectedCrop, setSelectedMarket]);

  const handleSaveProfile = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    setStatusMsg(null);
    setErrorMsg(null);
    try {
      await apiClient.updateFarmerProfile(userId, {
        display_name: displayName || userId,
        preferred_language: lang,
        district,
        preferred_markets: [selectedMarket],
        crops_grown: [selectedCrop],
      });
      if (typeof window !== "undefined") {
        window.localStorage.setItem(
          "farmprice_storage_prefs",
          JSON.stringify({ storageCapacity, defaultVehicle })
        );
      }
      setStatusMsg("Profile saved.");
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : t.common.errorLoad);
    } finally {
      setSaving(false);
    }
  };

  const handleRevokeConsent = async () => {
    setConfirmRevoke(false);
    setStatusMsg(null);
    setErrorMsg(null);
    try {
      await apiClient.saveConsent(userId, false, lang);
      await apiClient
        .updateNotificationPreferences({ user_id: userId, enabled: false, consent_given: false })
        .catch(() => null);
      setStatusMsg("Consent revoked and automated alerts disabled.");
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : t.common.errorLoad);
    }
  };

  return (
    <div className="space-y-8 max-w-3xl">
      <PageHeader
        eyebrow={`${userId}`}
        title={t.profile.title}
        subtitle={t.profile.subtitle}
        actions={
          <Link href="/alerts">
            <Button variant="outline" size="sm">
              {t.nav.alerts}
            </Button>
          </Link>
        }
      />

      <form onSubmit={handleSaveProfile} className="space-y-6">
        <section className="rounded-[12px] border border-[#e5e7eb] bg-[#FFFFFF] p-5 sm:p-6 space-y-4">
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div>
              <label className="block text-[12px] font-medium text-[#6e6e73] mb-1.5">
                {t.alerts.userId}
              </label>
              <Input
                aria-label={t.alerts.userId}
                value={userId}
                onChange={(e) => setUserId(e.target.value)}
              />
            </div>
            <div>
              <label className="block text-[12px] font-medium text-[#6e6e73] mb-1.5">
                {t.onboarding.name}
              </label>
              <Input
                aria-label={t.onboarding.name}
                value={displayName}
                onChange={(e) => setDisplayName(e.target.value)}
                placeholder="e.g. Rameshbhai Patel"
              />
            </div>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div>
              <label className="block text-[12px] font-medium text-[#6e6e73] mb-1.5">
                Language
              </label>
              <Select
                aria-label="Preferred language"
                value={lang}
                onChange={(e) => setLang(e.target.value as Lang)}
              >
                <option value="gu">ગુજરાતી (Gujarati)</option>
                <option value="hi">हिन्दी (Hindi)</option>
                <option value="en">English</option>
              </Select>
            </div>
            <div>
              <label className="block text-[12px] font-medium text-[#6e6e73] mb-1.5">
                {t.onboarding.district}
              </label>
              <Select
                aria-label={t.onboarding.district}
                value={district}
                onChange={(e) => setDistrict(e.target.value)}
              >
                {districts.map((d) => (
                  <option key={d} value={d}>
                    {d}
                  </option>
                ))}
              </Select>
            </div>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div>
              <label className="block text-[12px] font-medium text-[#6e6e73] mb-1.5">
                {t.onboarding.cropsGrown}
              </label>
              <Select
                aria-label={t.onboarding.cropsGrown}
                value={selectedCrop}
                onChange={(e) => setSelectedCrop(e.target.value)}
              >
                {crops.map((c) => (
                  <option key={c.id} value={c.name_en}>
                    {localizeCrop(c.name_en, lang)}
                  </option>
                ))}
              </Select>
            </div>
            <div>
              <label className="block text-[12px] font-medium text-[#6e6e73] mb-1.5">
                {t.onboarding.preferredMarkets}
              </label>
              <Select
                aria-label={t.onboarding.preferredMarkets}
                value={selectedMarket}
                onChange={(e) => setSelectedMarket(e.target.value)}
              >
                {markets.map((m) => (
                  <option key={m.market_id} value={m.name}>
                    {localizeMarket(m.name, lang)}
                  </option>
                ))}
              </Select>
            </div>
          </div>
        </section>

        <section className="rounded-[12px] border border-[#e5e7eb] bg-[#f5f5f7] p-5 sm:p-6 space-y-4">
          <h2 className="text-[16px] font-semibold text-[#1d1d1f]">
            {t.profile.storageSection}
          </h2>
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div>
              <label className="block text-[12px] font-medium text-[#6e6e73] mb-1.5">
                {t.advice.harvestQty}
              </label>
              <Input
                type="number"
                value={storageCapacity}
                onChange={(e) => setStorageCapacity(e.target.value)}
              />
            </div>
            <div>
              <label className="block text-[12px] font-medium text-[#6e6e73] mb-1.5">
                {t.mandis.vehicle}
              </label>
              <Select
                value={defaultVehicle}
                onChange={(e) => setDefaultVehicle(e.target.value)}
              >
                <option value="tractor">{t.mandis.tractor}</option>
                <option value="pickup">{t.mandis.pickup}</option>
                <option value="truck">{t.mandis.truck}</option>
              </Select>
            </div>
          </div>
        </section>

        {errorMsg && <ErrorState message={errorMsg} />}
        {statusMsg && (
          <div className="rounded-[8px] bg-[#dbeafe] border border-[#0071e3]/30 px-3.5 py-2.5 text-[13px] font-medium text-[#0066cc]">
            {statusMsg}
          </div>
        )}

        <Button type="submit" disabled={saving}>
          {saving ? t.common.loading : t.common.save}
        </Button>
      </form>

      {/* Privacy & Consent Control */}
      <section className="rounded-[12px] border border-[#e5e7eb] bg-[#FFFFFF] p-5 sm:p-6 space-y-3">
        <div className="flex items-center gap-2 text-[16px] font-semibold text-[#1d1d1f]">
          <ShieldCheck className="h-5 w-5 text-[#0071e3]" aria-hidden="true" />
          <span>{t.profile.privacySection}</span>
        </div>
        <p className="text-[13px] text-[#6e6e73] leading-[20px]">
          {t.common.disclaimer}
        </p>
        <div>
          <Button
            type="button"
            variant="destructive"
            size="sm"
            onClick={() => setConfirmRevoke(true)}
          >
            {t.profile.revokeConsent}
          </Button>
        </div>
      </section>

      <ConfirmationDialog
        open={confirmRevoke}
        title={t.profile.revokeConsent}
        description={t.profile.revokeConfirm}
        confirmLabel={t.profile.revokeConsent}
        cancelLabel={t.common.close}
        destructive
        onConfirm={handleRevokeConsent}
        onCancel={() => setConfirmRevoke(false)}
      />
    </div>
  );
}

