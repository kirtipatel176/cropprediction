"use client";

import React, { useEffect, useState } from "react";
import { Sparkles } from "lucide-react";
import { apiClient } from "@/lib/api";
import { Lang } from "@/lib/i18n";
import { PriceUnit } from "@/lib/units";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";

export function AiMarketExplainer({
  crop,
  state,
  district,
  market,
  unit,
  lang,
}: {
  crop: string;
  state?: string;
  district?: string;
  market?: string;
  unit: PriceUnit;
  lang: Lang;
}) {
  const [question, setQuestion] = useState("");
  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState<{
    provider: string;
    model: string;
    explanation: string;
  } | null>(null);

  const runExplain = (customQ?: string) => {
    setLoading(true);
    apiClient
      .getAiSummary({
        crop,
        state: state || undefined,
        district: district || undefined,
        market: market || undefined,
        unit,
        lang,
        question: customQ?.trim() || undefined,
      })
      .then((res) => setResult(res))
      .catch(() => setResult(null))
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    runExplain();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [crop, state, district, market, unit, lang]);

  return (
    <div className="rounded-[12px] border border-[#e5e7eb] bg-[#ffffff] p-5 space-y-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <div className="h-7 w-7 rounded-lg bg-[#dbeafe] text-[#0071e3] flex items-center justify-center">
            <Sparkles className="h-4 w-4" aria-hidden="true" />
          </div>
          <div>
            <h3 className="text-[14px] font-semibold text-[#1d1d1f]">
              {lang === "gu"
                ? "AI બજાર સમજૂતી (Gemini)"
                : lang === "hi"
                ? "AI बाजार विश्लेषण (Gemini)"
                : "AI Market Explanation (Gemini)"}
            </h3>
          </div>
        </div>
        {result && (
          <Badge tone={result.provider === "gemini" ? "success" : "neutral"}>
            {result.provider === "gemini" ? `Gemini (${result.model})` : "Data Summary"}
          </Badge>
        )}
      </div>

      {loading ? (
        <p className="text-[13px] text-[#6e6e73] animate-pulse">
          {lang === "gu"
            ? "ડેટાનું વિશ્લેષણ થઈ રહ્યું છે..."
            : lang === "hi"
            ? "डेटा का विश्लेषण हो रहा है..."
            : "Analyzing real market data..."}
        </p>
      ) : result ? (
        <p className="text-[14px] leading-relaxed text-[#1d1d1f]">{result.explanation}</p>
      ) : null}

      <form
        onSubmit={(e) => {
          e.preventDefault();
          runExplain(question);
        }}
        className="flex items-center gap-2 pt-1"
      >
        <Input
          aria-label="Ask AI about this market data"
          placeholder={
            lang === "gu"
              ? "આ ભાવ વિશે પ્રશ્ન પૂછો..."
              : lang === "hi"
              ? "इस भाव के बारे में पूछें..."
              : "Ask AI about this market trend..."
          }
          value={question}
          onChange={(e) => setQuestion(e.target.value)}
          className="h-9 text-[13px] bg-[#FFFFFF] rounded-[10px]"
        />
        <Button type="submit" size="sm" disabled={loading}>
          {lang === "gu" ? "પૂછો" : lang === "hi" ? "पूछें" : "Explain"}
        </Button>
      </form>
    </div>
  );
}
