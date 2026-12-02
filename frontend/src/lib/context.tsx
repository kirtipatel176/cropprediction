"use client";

import React, { createContext, useCallback, useContext, useEffect, useMemo, useState } from "react";
import { apiClient, CropItem, MarketItem } from "@/lib/api";
import { Lang, TRANSLATIONS } from "@/lib/i18n";
import { PriceUnit } from "@/lib/units";

interface FarmPriceContextValue {
  lang: Lang;
  setLang: (lang: Lang) => void;
  t: (typeof TRANSLATIONS)[Lang];
  selectedCrop: string;
  setSelectedCrop: (crop: string) => void;
  selectedState: string;
  selectedStateId: string;
  setGeoState: (stateName: string, stateId?: string) => void;
  selectedDistrict: string;
  selectedDistrictId: string;
  setGeoDistrict: (districtName: string, districtId?: string) => void;
  selectedMarket: string;
  selectedMarketId: string;
  setSelectedMarket: (market: string, marketId?: string) => void;
  displayUnit: PriceUnit;
  setDisplayUnit: (unit: PriceUnit) => void;
  userId: string;
  setUserId: (id: string) => void;
  crops: CropItem[];
  markets: MarketItem[];
  catalogLoading: boolean;
}

const FarmPriceContext = createContext<FarmPriceContextValue | undefined>(undefined);

const FALLBACK_CROPS: CropItem[] = [
  {
    id: "onion",
    name_en: "Onion",
    name_gu: "ડુંગળી",
    name_hi: "प्याज़",
    perishability: "medium",
    spoilage_rate_per_week: 0.015,
    storage_cost_per_quintal_per_week: 25,
    max_safe_holding_days: 45,
    varieties: ["Other", "Onion"],
  },
  {
    id: "potato",
    name_en: "Potato",
    name_gu: "બટાકા",
    name_hi: "आलू",
    perishability: "low",
    spoilage_rate_per_week: 0.01,
    storage_cost_per_quintal_per_week: 30,
    max_safe_holding_days: 60,
    varieties: ["Other", "Potato"],
  },
  {
    id: "tomato",
    name_en: "Tomato",
    name_gu: "ટામેટા",
    name_hi: "टमाटर",
    perishability: "high",
    spoilage_rate_per_week: 0.08,
    storage_cost_per_quintal_per_week: 40,
    max_safe_holding_days: 7,
    varieties: ["Other", "Tomato"],
  },
];

const FALLBACK_MARKETS: MarketItem[] = [
  { market_id: "gj_surat_apmc", name: "Surat", name_gu: "સુરત APMC", name_hi: "सूरत APMC", district: "Surat", state: "Gujarat", latitude: 21.19594, longitude: 72.83023, verification_status: "verified" },
  { market_id: "gj_padra_apmc", name: "Padra", name_gu: "પાદરા APMC", name_hi: "पादरा APMC", district: "Vadodara", state: "Gujarat", latitude: 22.2398, longitude: 73.08451, verification_status: "verified" },
  { market_id: "gj_rajkot_veg_sub_yard_apmc", name: "Rajkot (Veg.Sub Yard)", name_gu: "રાજકોટ (શાકભાજી સબ યાર્ડ) APMC", name_hi: "राजकोट (सब्जी सब यार्ड) APMC", district: "Rajkot", state: "Gujarat", latitude: 22.29161, longitude: 70.79322, verification_status: "verified" },
  { market_id: "gj_dahod_veg_market_apmc", name: "Dahod (Veg. Market)", name_gu: "દાહોદ (શાકભાજી માર્કેટ) APMC", name_hi: "दाहोद (सब्जी मंडी) APMC", district: "Dahod", state: "Gujarat", latitude: 22.83283, longitude: 74.25986, verification_status: "verified" },
  { market_id: "gj_mehsana_veg_apmc", name: "Mehsana (Mehsana Veg)", name_gu: "મહેસાણા (શાકભાજી) APMC", name_hi: "मेहसाणा (सब्जी) APMC", district: "Mehsana", state: "Gujarat", latitude: 23.59864, longitude: 72.38472, verification_status: "verified" },
  { market_id: "gj_deesa_veg_yard_apmc", name: "Deesa (Deesa Veg Yard)", name_gu: "ડીસા (શાકભાજી યાર્ડ) APMC", name_hi: "डीसा (सब्जी यार्ड) APMC", district: "Banaskantha", state: "Gujarat", latitude: 24.25612, longitude: 72.17928, verification_status: "verified" },
  { market_id: "gj_kapadvanj_apmc", name: "Kapadvanj", name_gu: "કપડવંજ APMC", name_hi: "कपड़वंज APMC", district: "Kheda", state: "Gujarat", latitude: 23.02302, longitude: 73.07113, verification_status: "verified" },
  { market_id: "gj_porbandar_apmc", name: "Porbandar", name_gu: "પોરબંદર APMC", name_hi: "पोरबंदर APMC", district: "Porbandar", state: "Gujarat", latitude: 21.64219, longitude: 69.60929, verification_status: "verified" },
];

export function FarmPriceProvider({ children }: { children: React.ReactNode }) {
  const [lang, setLangState] = useState<Lang>("gu");
  const [selectedCrop, setSelectedCropState] = useState<string>("Onion");
  const [selectedState, setSelectedState] = useState<string>("");
  const [selectedStateId, setSelectedStateId] = useState<string>("");
  const [selectedDistrict, setSelectedDistrict] = useState<string>("");
  const [selectedDistrictId, setSelectedDistrictId] = useState<string>("");
  const [selectedMarket, setSelectedMarketState] = useState<string>("Surat");
  const [selectedMarketId, setSelectedMarketId] = useState<string>("gj_surat_apmc");
  const [displayUnit, setDisplayUnitState] = useState<PriceUnit>("quintal");
  const [userId, setUserIdState] = useState<string>("farmer_gujarat_1");
  const [crops, setCrops] = useState<CropItem[]>(FALLBACK_CROPS);
  const [markets, setMarkets] = useState<MarketItem[]>(FALLBACK_MARKETS);
  const [catalogLoading, setCatalogLoading] = useState<boolean>(false);

  useEffect(() => {
    try {
      const savedLang = window.localStorage.getItem("fp_lang") as Lang | null;
      if (savedLang && (savedLang === "gu" || savedLang === "hi" || savedLang === "en")) {
        setLangState(savedLang);
      }
      const savedUser = window.localStorage.getItem("fp_user_id");
      if (savedUser) setUserIdState(savedUser);
      const savedCrop = window.localStorage.getItem("fp_crop");
      if (savedCrop) setSelectedCropState(savedCrop);
      const savedState = window.localStorage.getItem("fp_state");
      if (savedState !== null) setSelectedState(savedState);
      const savedStateId = window.localStorage.getItem("fp_state_id");
      if (savedStateId !== null) setSelectedStateId(savedStateId);
      const savedDist = window.localStorage.getItem("fp_district");
      if (savedDist !== null) setSelectedDistrict(savedDist);
      const savedDistId = window.localStorage.getItem("fp_district_id");
      if (savedDistId !== null) setSelectedDistrictId(savedDistId);
      const savedMkt = window.localStorage.getItem("fp_market");
      if (savedMkt !== null) setSelectedMarketState(savedMkt);
      const savedMktId = window.localStorage.getItem("fp_market_id");
      if (savedMktId !== null) setSelectedMarketId(savedMktId);
      const savedUnit = window.localStorage.getItem("fp_unit") as PriceUnit | null;
      if (savedUnit && (savedUnit === "quintal" || savedUnit === "20kg" || savedUnit === "kg")) {
        setDisplayUnitState(savedUnit);
      }
    } catch {
      // ignore storage errors
    }
  }, []);

  useEffect(() => {
    let active = true;
    setCatalogLoading(true);
    Promise.all([
      apiClient
        .getCommodities({ page: 1, page_size: 500, sort_by: "total_records", sort_dir: "desc" })
        .catch(() => null),
      apiClient.getCrops().catch(() => null),
      apiClient
        .getMarketsPaginated({
          state: selectedState || undefined,
          district: selectedDistrict || undefined,
          page: 1,
          page_size: 200,
        })
        .catch(() => apiClient.getMarkets(selectedDistrict || undefined, selectedState || undefined, 200).catch(() => null)),
    ])
      .then(([commRes, cropRes, mRes]) => {
        if (!active) return;
        if (commRes?.items?.length) {
          const mapped: CropItem[] = commRes.items.map((c) => ({
            id: String(c.id || ""),
            name_en: String(c.name_en || c.canonical_name || ""),
            name_gu: String(c.name_gu || c.name_en || ""),
            name_hi: String(c.name_hi || c.name_en || ""),
            perishability: "medium",
            spoilage_rate_per_week: 0.015,
            storage_cost_per_quintal_per_week: 25,
            max_safe_holding_days: 30,
            varieties: Array.isArray(c.varieties) ? (c.varieties as string[]) : [],
            forecast_available: Boolean(c.forecast_available ?? c.forecast_eligible ?? c.is_pilot_crop),
          }));
          setCrops(mapped);
        } else if (cropRes?.items?.length) {
          setCrops(cropRes.items);
        }
        if (mRes?.items?.length) {
          setMarkets(mRes.items as unknown as MarketItem[]);
        }
      })
      .catch(() => {
        // Keep fallback metadata if backend is starting up
      })
      .finally(() => {
        if (active) setCatalogLoading(false);
      });
    return () => {
      active = false;
    };
  }, [selectedState, selectedDistrict]);

  const setLang = (next: Lang) => {
    setLangState(next);
    try {
      window.localStorage.setItem("fp_lang", next);
    } catch {
      // ignore
    }
  };

  const setUserId = (id: string) => {
    setUserIdState(id);
    try {
      window.localStorage.setItem("fp_user_id", id);
    } catch {
      // ignore
    }
  };

  const setDisplayUnit = useCallback((u: PriceUnit) => {
    setDisplayUnitState(u);
    try {
      window.localStorage.setItem("fp_unit", u);
    } catch {
      // ignore
    }
  }, []);

  const setGeoState = useCallback((stateName: string, stateId = "") => {
    setSelectedState(stateName);
    setSelectedStateId(stateId);
    setSelectedDistrict("");
    setSelectedDistrictId("");
    setSelectedMarketState("");
    setSelectedMarketId("");
    try {
      window.localStorage.setItem("fp_state", stateName);
      window.localStorage.setItem("fp_state_id", stateId);
      window.localStorage.setItem("fp_district", "");
      window.localStorage.setItem("fp_district_id", "");
      window.localStorage.setItem("fp_market", "");
      window.localStorage.setItem("fp_market_id", "");
    } catch {
      // ignore
    }
  }, []);

  const setGeoDistrict = useCallback((districtName: string, districtId = "") => {
    setSelectedDistrict(districtName);
    setSelectedDistrictId(districtId);
    setSelectedMarketState("");
    setSelectedMarketId("");
    try {
      window.localStorage.setItem("fp_district", districtName);
      window.localStorage.setItem("fp_district_id", districtId);
      window.localStorage.setItem("fp_market", "");
      window.localStorage.setItem("fp_market_id", "");
    } catch {
      // ignore
    }
  }, []);

  const setSelectedMarket = useCallback((m: string, marketId = "") => {
    setSelectedMarketState(m);
    setSelectedMarketId(marketId);
    try {
      window.localStorage.setItem("fp_market", m);
      window.localStorage.setItem("fp_market_id", marketId);
    } catch {
      // ignore
    }
  }, []);

  const value = useMemo<FarmPriceContextValue>(
    () => ({
      lang,
      setLang,
      t: TRANSLATIONS[lang],
      selectedCrop,
      setSelectedCrop: (c: string) => {
        setSelectedCropState(c);
        try {
          window.localStorage.setItem("fp_crop", c);
        } catch {
          // ignore
        }
      },
      selectedState,
      selectedStateId,
      setGeoState,
      selectedDistrict,
      selectedDistrictId,
      setGeoDistrict,
      selectedMarket,
      selectedMarketId,
      setSelectedMarket,
      displayUnit,
      setDisplayUnit,
      userId,
      setUserId,
      crops,
      markets,
      catalogLoading,
    }),
    [
      lang,
      selectedCrop,
      selectedState,
      selectedStateId,
      setGeoState,
      selectedDistrict,
      selectedDistrictId,
      setGeoDistrict,
      selectedMarket,
      selectedMarketId,
      setSelectedMarket,
      displayUnit,
      setDisplayUnit,
      userId,
      crops,
      markets,
      catalogLoading,
    ]
  );

  return <FarmPriceContext.Provider value={value}>{children}</FarmPriceContext.Provider>;
}

export function useFarmPrice() {
  const ctx = useContext(FarmPriceContext);
  if (!ctx) {
    throw new Error("useFarmPrice must be used inside FarmPriceProvider");
  }
  return ctx;
}
