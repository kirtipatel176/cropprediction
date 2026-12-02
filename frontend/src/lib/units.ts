import type { Lang } from "@/lib/i18n";

export type PriceUnit = "quintal" | "20kg" | "kg";

export const PRICE_UNIT_OPTIONS: Array<{
  value: PriceUnit;
  label_en: string;
  label_gu: string;
  label_hi: string;
  short_en: string;
}> = [
  {
    value: "quintal",
    label_en: "INR / Quintal (100 kg)",
    label_gu: "₹ / ક્વિન્ટલ (100 કિગ્રા)",
    label_hi: "₹ / क्विंटल (100 किग्रा)",
    short_en: "₹/Quintal",
  },
  {
    value: "20kg",
    label_en: "INR / 20 kg (Mann)",
    label_gu: "₹ / 20 કિગ્રા (મણ)",
    label_hi: "₹ / 20 किग्रा (मन)",
    short_en: "₹/20 kg",
  },
  {
    value: "kg",
    label_en: "INR / kg",
    label_gu: "₹ / કિગ્રા",
    label_hi: "₹ / किग्रा",
    short_en: "₹/kg",
  },
];

const QUINTAL_ALIASES = new Set([
  "rs./quintal",
  "rs/quintal",
  "inr/quintal",
  "inr per quintal",
  "quintal",
  "per quintal",
  "rs./qtl",
  "rs/qtl",
  "qtl",
  "100 kg",
  "100kg",
]);

const KG_ALIASES = new Set(["rs./kg", "rs/kg", "inr/kg", "inr per kg", "kg", "per kg", "kilogram"]);

const TWENTY_KG_ALIASES = new Set([
  "rs./20kg",
  "rs./20 kg",
  "inr/20 kg",
  "inr/20kg",
  "inr per 20 kg",
  "20kg",
  "20 kg",
  "per 20 kg",
  "per 20kg",
  "mann",
]);

export function getUnitLabel(unit: PriceUnit, lang: Lang = "en"): string {
  const opt = PRICE_UNIT_OPTIONS.find((o) => o.value === unit) || PRICE_UNIT_OPTIONS[0];
  if (lang === "gu") return opt.label_gu;
  if (lang === "hi") return opt.label_hi;
  return opt.short_en;
}

export function getSourceWeightKg(sourceUnit?: string | null): number | null {
  if (!sourceUnit) return null;
  const norm = sourceUnit.trim().toLowerCase();
  if (QUINTAL_ALIASES.has(norm)) return 100;
  if (TWENTY_KG_ALIASES.has(norm)) return 20;
  if (KG_ALIASES.has(norm)) return 1;
  return null;
}

export function getTargetWeightKg(unit: PriceUnit): number {
  if (unit === "20kg") return 20;
  if (unit === "kg") return 1;
  return 100;
}

export interface ConvertedPrice {
  value: number | null;
  displayUnit: string;
  conversionSupported: boolean;
  reason?: string;
}

export function convertPriceValue(
  value: number | null | undefined,
  sourceUnit: string | null | undefined,
  targetUnit: PriceUnit,
  lang: Lang = "en"
): ConvertedPrice {
  if (value === null || value === undefined || Number.isNaN(value)) {
    return {
      value: null,
      displayUnit: getUnitLabel(targetUnit, lang),
      conversionSupported: true,
    };
  }
  const effectiveSource = sourceUnit || "Rs./Quintal";
  const srcKg = getSourceWeightKg(effectiveSource);
  if (srcKg === null) {
    return {
      value: Number(value.toFixed(2)),
      displayUnit: effectiveSource,
      conversionSupported: false,
      reason: `Conversion from '${effectiveSource}' is unsupported without a verified weight factor.`,
    };
  }
  const factor = getTargetWeightKg(targetUnit) / srcKg;
  return {
    value: Number((value * factor).toFixed(2)),
    displayUnit: getUnitLabel(targetUnit, lang),
    conversionSupported: true,
  };
}
