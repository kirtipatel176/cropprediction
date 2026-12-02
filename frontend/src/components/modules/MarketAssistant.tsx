"use client";

import React, { useMemo, useState } from "react";
import { Send } from "lucide-react";
import { useFarmPrice } from "@/lib/context";
import { apiClient } from "@/lib/api";
import { localizeCrop, localizeMarket } from "@/lib/i18n";
import { formatINR, formatPct } from "@/lib/utils";
import { getUnitLabel } from "@/lib/units";
import { PageHeader } from "@/components/ds/PageHeader";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";

function escapeRegExp(s: string): string {
  return s.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
}

function containsWholeWord(haystack: string, needle: string): boolean {
  const trimmed = needle.trim();
  if (!trimmed) return false;
  return new RegExp(`\\b${escapeRegExp(trimmed)}\\b`, "i").test(haystack);
}

interface AssistantMessage {
  id: string;
  role: "user" | "assistant";
  text: string;
  facts?: string[];
  forecasts?: string[];
  disclaimer?: string;
}

export function MarketAssistant() {
  const {
    lang,
    t,
    selectedCrop,
    selectedState,
    selectedDistrict,
    selectedMarket,
    displayUnit,
    crops,
    markets,
  } = useFarmPrice();
  const [input, setInput] = useState("");
  const [busy, setBusy] = useState(false);

  const activeUnitLabel = getUnitLabel(displayUnit, lang);
  const locationLabel = selectedMarket
    ? localizeMarket(selectedMarket, lang)
    : selectedDistrict
    ? `${selectedDistrict}${selectedState ? `, ${selectedState}` : ""}`
    : selectedState || "India";

  const starterPrompts = useMemo(() => {
    const c = localizeCrop(selectedCrop, lang);
    const m = locationLabel;
    if (lang === "gu") {
      return [
        `${m}માં ${c}નો હાલનો ભાવ અને ૭ દિવસનો અંદાજ શું છે?`,
        `${m}માં ${c}નો સૌથી વધુ ભાવ ક્યારે અને ક્યાં નોંધાયો?`,
        `શું ${c} માટે કોઈ અસામાન્ય બજાર ફેરફાર નોંધાયો છે?`,
      ];
    }
    if (lang === "hi") {
      return [
        `${m} में ${c} का वर्तमान भाव और 7-दिन का अनुमान क्या है?`,
        `${m} में ${c} का सबसे अधिक भाव कब और कहाँ दर्ज हुआ?`,
        `क्या ${c} के लिए कोई असामान्य बाजार बदलाव दर्ज हुआ है?`,
      ];
    }
    return [
      `What is the latest ${c} price in ${m}?`,
      `What is the highest ${c} price in ${m} with date and market?`,
      `Are there any recent market anomalies for ${c}?`,
    ];
  }, [lang, selectedCrop, locationLabel]);

  const [messages, setMessages] = useState<AssistantMessage[]>([
    {
      id: "welcome",
      role: "assistant",
      text: t.assistant.subtitle,
    },
  ]);

  const resolveTargets = async (query: string) => {
    const q = query.toLowerCase();
    // Sort by name length descending so specific names match first, and use whole-word
    // matching for English so "price" never falsely matches "Rice".
    const sortedCrops = [...crops].sort((a, b) => b.name_en.length - a.name_en.length);
    const matchedCropObj = sortedCrops.find(
      (c) =>
        containsWholeWord(query, c.name_en) ||
        (c.name_gu && c.name_gu !== c.name_en && q.includes(c.name_gu)) ||
        (c.name_hi && c.name_hi !== c.name_en && q.includes(c.name_hi))
    );
    const matchedCrop = matchedCropObj?.name_en || selectedCrop;

    // 1. Check if the query mentions a specific market in current context or across all India
    const sortedMarkets = [...markets].sort((a, b) => b.name.length - a.name.length);
    let matchedMarket =
      sortedMarkets.find(
        (m) =>
          containsWholeWord(query, m.name) ||
          (m.name_gu && m.name_gu !== m.name && q.includes(m.name_gu)) ||
          (m.name_hi && m.name_hi !== m.name && q.includes(m.name_hi))
      )?.name || "";
    let effState = selectedState;
    let effDistrict = selectedDistrict;

    // Extract place phrase like "in kapadvanj" / "at rajkot" / "from deesa"
    const placeMatch = query.match(/\b(?:in|at|from|of)\s+([a-zA-Z\s]{3,30})/i);
    if (!matchedMarket && placeMatch?.[1]) {
      const placeCandidate = placeMatch[1]
        .replace(/\b(gujarat|india|with|price|prices|today|latest|market|mandi|apmc)\b/gi, "")
        .trim();
      if (placeCandidate.length >= 3) {
        try {
          const mRes = await apiClient.getMarketsPaginated({
            search: placeCandidate,
            page: 1,
            page_size: 5,
          });
          const best = mRes.items?.[0];
          if (best?.name) {
            matchedMarket = String(best.name);
            effState = String(best.state || "");
            effDistrict = String(best.district || "");
          }
        } catch {
          // ignore lookup failure
        }
      }
    }

    // If user explicitly asked about a state (e.g. "in gujarat") without a market, clear district lock
    if (!matchedMarket && /\bgujarat\b/i.test(query)) {
      effState = "Gujarat";
      effDistrict = "";
    }
    if (!matchedMarket && !placeMatch) {
      matchedMarket = selectedMarket;
    }

    const wantsHighest = /\b(highest|max|maximum|peak|top)\b/i.test(query);
    const wantsLowest = /\b(lowest|min|minimum|cheapest)\b/i.test(query);

    const isForecastEligible =
      matchedCropObj?.forecast_available ??
      ["onion", "potato", "tomato"].includes(matchedCrop.toLowerCase());

    return {
      crop: matchedCrop,
      market: matchedMarket,
      state: effState,
      district: effDistrict,
      wantsHighest,
      wantsLowest,
      isForecastEligible,
    };
  };

  const handleAsk = async (questionText?: string) => {
    const prompt = (questionText ?? input).trim();
    if (!prompt || busy) return;

    const userMsg: AssistantMessage = {
      id: `u-${Date.now()}`,
      role: "user",
      text: prompt,
    };
    setMessages((prev) => [...prev, userMsg]);
    if (!questionText) setInput("");

    if (/^(hi|hello|hey|namaste|નમસ્તે|नमस्ते)[!.\s]*$/i.test(prompt)) {
      setMessages((prev) => [
        ...prev,
        {
          id: `a-${Date.now()}`,
          role: "assistant",
          text:
            lang === "gu"
              ? "નમસ્તે! તમે કોઈપણ પાક અને મંડી (જેમ કે 'કપડવંજમાં કપાસનો ભાવ' અથવા 'ગુજરાતમાં ડુંગળીનો સૌથી વધુ ભાવ') વિશે પૂછી શકો છો."
              : lang === "hi"
              ? "नमस्ते! आप किसी भी फसल और मंडी (जैसे 'कपड़वंज में कपास का भाव') के बारे में पूछ सकते हैं।"
              : "Hello! Ask me about any commodity and market — for example, 'Cotton price in Kapadvanj' or 'Highest Onion price in Gujarat'.",
        },
      ]);
      return;
    }

    setBusy(true);

    try {
      const {
        crop,
        market,
        state,
        district,
        wantsHighest,
        wantsLowest,
        isForecastEligible,
      } = await resolveTargets(prompt);

      const [pricesRes, extremeRes, aiRes, forecastRes, explanationRes, compareRes, anomalyRes] =
        await Promise.all([
          apiClient
            .getLatestPrices({
              crop,
              state: state || undefined,
              district: district || undefined,
              market: market || undefined,
              unit: displayUnit,
              page: 1,
              page_size: 5,
            })
            .catch(() => ({ total: 0, items: [] })),
          wantsHighest || wantsLowest
            ? apiClient
                .getPriceHistory({
                  crop,
                  state: state || undefined,
                  district: district || undefined,
                  market: market || undefined,
                  unit: displayUnit,
                  sort_dir: "desc",
                  limit: 2000,
                })
                .catch(() => ({ total: 0, items: [] }))
            : Promise.resolve({ total: 0, items: [] }),
          apiClient
            .getAiSummary({
              crop,
              state: state || undefined,
              district: district || undefined,
              market: market || undefined,
              unit: displayUnit,
              lang,
              question: prompt,
            })
            .catch(() => null),
          market && isForecastEligible
            ? apiClient.getForecast({ crop, market, horizon_days: 7, unit: displayUnit }).catch(() => null)
            : Promise.resolve(null),
          market && isForecastEligible
            ? apiClient.getExplanation(crop, market, 7).catch(() => null)
            : Promise.resolve(null),
          market && isForecastEligible
            ? apiClient
                .compareMandis({
                  crop,
                  origin_market: market,
                  quantity_quintals: 25,
                  vehicle_type: "pickup_mini_truck",
                })
                .catch(() => null)
            : Promise.resolve(null),
          apiClient.getAnomalies(crop, market || undefined, 60).catch(() => ({ count: 0, anomalies: [] })),
        ]);

      const latest = pricesRes.items?.[0];
      const bestMandi = compareRes?.comparisons?.[0];
      const facts: string[] = [];
      const forecasts: string[] = [];

      if ((wantsHighest || wantsLowest) && extremeRes.items?.length > 0) {
        const sorted = [...extremeRes.items].sort((a, b) =>
          wantsHighest ? b.modal_price - a.modal_price : a.modal_price - b.modal_price
        );
        const topExtreme = sorted[0];
        const tag = wantsHighest ? "Highest observed" : "Lowest observed";
        facts.push(
          `${tag}: ${localizeCrop(crop, lang)} · ${topExtreme.market}${
            topExtreme.district ? ` (${topExtreme.district}, ${topExtreme.state || state})` : ""
          } on ${topExtreme.date}: ${formatINR(topExtreme.modal_price)} ${
            topExtreme.display_unit || activeUnitLabel
          } (${formatINR(topExtreme.min_price)}–${formatINR(topExtreme.max_price)})`
        );
      }

      if (latest) {
        facts.push(
          `Latest: ${localizeCrop(crop, lang)} · ${localizeMarket(latest.market, lang)}${
            latest.district ? ` (${latest.district})` : ""
          } (${latest.date}): ${formatINR(latest.modal_price)} ${
            latest.display_unit || activeUnitLabel
          } (${formatINR(latest.min_price)}–${formatINR(latest.max_price)})`
        );
      } else if (forecastRes) {
        facts.push(
          `${localizeCrop(crop, lang)} · ${localizeMarket(market, lang)} (${forecastRes.data_date}): ${formatINR(forecastRes.current_price)} ${activeUnitLabel}`
        );
      }

      if (bestMandi) {
        facts.push(
          `${t.mandis.bestOption}: ${localizeMarket(bestMandi.market_name, lang)} — ${formatINR(bestMandi.estimated_net_value)} / ${t.common.quintal}`
        );
      }

      if (anomalyRes.anomalies?.length > 0) {
        const a = anomalyRes.anomalies[0];
        facts.push(`${a.detection_date}: ${a.explanation}`);
      }

      if (forecastRes) {
        forecasts.push(
          `${t.forecast.horizon7}: ${formatINR(forecastRes.predicted_price)} ${activeUnitLabel} (${formatPct(forecastRes.expected_change_pct)}), ${t.dashboard.predictedRange}: ${formatINR(forecastRes.lower_prediction_bound)}–${formatINR(forecastRes.upper_prediction_bound)}`
        );
      }
      if (explanationRes) {
        forecasts.push(
          lang === "gu" ? explanationRes.farmer_summary_gu : explanationRes.farmer_summary_en
        );
      }

      const locText = market
        ? localizeMarket(market, lang)
        : district
        ? `${district}${state ? `, ${state}` : ""}`
        : state || "India";

      const replyText =
        aiRes?.explanation ||
        (facts.length === 0 && forecasts.length === 0
          ? t.common.noData
          : `${localizeCrop(crop, lang)} · ${locText}`);

      setMessages((prev) => [
        ...prev,
        {
          id: `a-${Date.now()}`,
          role: "assistant",
          text: replyText,
          facts,
          forecasts,
          disclaimer: t.forecast.notGuaranteed,
        },
      ]);
    } catch {
      setMessages((prev) => [
        ...prev,
        {
          id: `e-${Date.now()}`,
          role: "assistant",
          text: t.common.errorLoad,
        },
      ]);
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="space-y-6 flex flex-col min-h-[70vh]">
      <PageHeader
        eyebrow={`${localizeCrop(selectedCrop, lang)} · ${locationLabel} · ${activeUnitLabel}`}
        title={t.assistant.title}
        subtitle={t.assistant.subtitle}
      />

      {/* Quick Prompt Chips */}
      <div className="flex flex-wrap gap-2">
        {starterPrompts.map((prompt) => (
          <button
            key={prompt}
            type="button"
            onClick={() => handleAsk(prompt)}
            className="min-h-[38px] rounded-full border border-[#e5e7eb] bg-[#f5f5f7] px-3.5 py-1.5 text-[13px] text-[#1d1d1f] hover:border-[#0071e3]/40 hover:bg-[#dbeafe] text-left transition-colors"
          >
            {prompt}
          </button>
        ))}
      </div>

      {/* Conversation Thread */}
      <div className="flex-1 space-y-4 pb-4">
        {messages.map((msg) => (
          <div
            key={msg.id}
            className={
              msg.role === "user"
                ? "ml-auto max-w-2xl rounded-[12px] bg-[#dbeafe] text-[#1d1d1f] px-4 py-3 text-[14px]"
                : "mr-auto max-w-3xl rounded-[12px] border border-[#e5e7eb] bg-[#FFFFFF] p-4 sm:p-5 space-y-3"
            }
          >
            <div className="text-[14px] font-medium text-[#1d1d1f]">{msg.text}</div>

            {msg.facts && msg.facts.length > 0 && (
              <div className="space-y-1.5 pt-2 border-t border-[#e5e7eb]">
                <Badge tone="neutral">{t.assistant.factLabel}</Badge>
                <ul className="space-y-1 text-[13px] text-[#1d1d1f] leading-[20px]">
                  {msg.facts.map((fact, idx) => (
                    <li key={idx}>{fact}</li>
                  ))}
                </ul>
              </div>
            )}

            {msg.forecasts && msg.forecasts.length > 0 && (
              <div className="space-y-1.5 pt-2 border-t border-[#e5e7eb]">
                <Badge tone="success">{t.assistant.forecastLabel}</Badge>
                <ul className="space-y-1 text-[13px] text-[#1d1d1f] leading-[20px]">
                  {msg.forecasts.map((item, idx) => (
                    <li key={idx}>{item}</li>
                  ))}
                </ul>
              </div>
            )}

            {msg.disclaimer && (
              <p className="text-[12px] text-[#6e6e73] pt-1">{msg.disclaimer}</p>
            )}
          </div>
        ))}
        {busy && (
          <div className="text-[13px] text-[#6e6e73] py-2">{t.common.loading}</div>
        )}
      </div>

      {/* Keyboard-Safe Input Bar */}
      <form
        onSubmit={(e) => {
          e.preventDefault();
          handleAsk();
        }}
        className="sticky bottom-16 lg:bottom-4 z-10 rounded-[12px] border border-[#e5e7eb] bg-[#FFFFFF] p-2.5 flex items-center gap-2 shadow-sm"
      >
        <Input
          aria-label={t.assistant.placeholder}
          value={input}
          onChange={(e) => setInput(e.target.value)}
          placeholder={t.assistant.placeholder}
          className="border-0 focus-visible:ring-0"
        />
        <Button type="submit" disabled={busy || !input.trim()} size="sm">
          <Send className="h-4 w-4 mr-1.5" aria-hidden="true" />
          <span>{t.assistant.send}</span>
        </Button>
      </form>
    </div>
  );
}

