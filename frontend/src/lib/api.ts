export interface CropItem {
  id: string;
  name_en: string;
  name_gu: string;
  name_hi: string;
  perishability: string;
  spoilage_rate_per_week: number;
  storage_cost_per_quintal_per_week: number;
  max_safe_holding_days: number;
  varieties: string[];
  forecast_available?: boolean;
}

export interface MarketItem {
  market_id: string;
  name: string;
  name_gu: string;
  name_hi: string;
  district: string;
  state: string;
  latitude: number | null;
  longitude: number | null;
  verification_status: string;
}

export interface PriceItem {
  date: string;
  market_id: string;
  market: string;
  state?: string;
  district?: string;
  crop?: string;
  commodity?: string;
  variety: string;
  grade?: string;
  min_price: number | null;
  max_price: number | null;
  modal_price: number;
  previous_modal_price?: number | null;
  price_change_pct?: number | null;
  raw_min_price?: number | null;
  raw_max_price?: number | null;
  raw_modal_price?: number | null;
  source_price_unit?: string;
  display_unit?: string;
  conversion_supported?: boolean;
  conversion_reason?: string;
  source_name?: string;
  days_since_update?: number;
  freshness_status?: string;
  rain_mm: number | null;
  temperature_max: number | null;
}

export interface ForecastResponse {
  crop: string;
  market: string;
  forecast_horizon_days: number;
  current_price: number;
  predicted_price: number;
  expected_change: number;
  expected_change_pct: number;
  lower_prediction_bound: number;
  upper_prediction_bound: number;
  interval_width: number;
  interval_width_pct: number;
  nominal_coverage: number;
  empirical_coverage: number | null;
  historical_model_error: Record<string, number>;
  reliability: string;
  risk_level: string;
  is_stale: boolean;
  days_since_update: number;
  data_date: string;
  last_updated_timestamp: string;
  model_version: string;
  uncertainty_disclaimer: string;
  uncertainty_disclaimer_gu?: string;
  uncertainty_disclaimer_hi?: string;
  warnings: string[];
  horizons?: Record<string, ForecastResponse>;
}

export interface MandiComparisonEntry {
  market_id: string;
  market_name: string;
  district: string;
  distance_km: number | null;
  road_distance_km: number | null;
  current_price: number | null;
  estimated_expenses: number | null;
  estimated_net_value: number | null;
  estimated_net_lot_value: number | null;
  expense_breakdown: Record<string, number>;
  price_update_date: string | null;
  days_since_update: number | null;
  ranking: number | null;
  data_reliability_status: string;
  notes?: string | null;
}

export interface MandiComparisonResponse {
  crop: string;
  as_of_date: string;
  quantity_quintals: number;
  vehicle_type: string;
  best_market: string | null;
  best_net_value: number | null;
  comparisons: MandiComparisonEntry[];
  limitations: string[];
}

export interface RecommendationResponse {
  decision: {
    recommendation: string;
    crop: string;
    current_market: string;
    horizon_days: number;
    quantity_quintals: number | null;
    current_estimated_net_value: number | null;
    current_estimated_net_lot_value: number | null;
    expected_future_net_value: number | null;
    expected_future_net_lot_value: number | null;
    estimated_incremental_value: number | null;
    estimated_incremental_lot_value: number | null;
    downside_scenario: Record<string, number> | null;
    expected_scenario: Record<string, number> | null;
    upside_scenario: Record<string, number> | null;
    alternative_mandi: Record<string, unknown> | null;
    risk_level: string;
    forecast_reliability: string;
    explanation: string;
    explanation_gu: string;
    important_limitations: string[];
    model_version: string | null;
  };
  risk_analysis: ForecastResponse | null;
  explanation: {
    farmer_summary_en: string;
    farmer_summary_gu: string;
    causality_note: string;
  };
}

export interface AnomalyItem {
  market: string;
  crop: string;
  detection_date: string;
  observed_price: number;
  expected_price_range: { low: number; high: number };
  deviation_percentage: number;
  anomaly_type: string;
  severity: string;
  classification: string;
  explanation: string;
}

const API_BASE = process.env.NEXT_PUBLIC_API_URL || "";

async function requestJson<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, {
    ...init,
    headers: {
      "Content-Type": "application/json",
      ...(init?.headers || {}),
    },
  });
  if (!res.ok) {
    let detail = `Request failed (${res.status})`;
    try {
      const body = await res.json();
      if (body?.detail) {
        detail = typeof body.detail === "string" ? body.detail : JSON.stringify(body.detail);
      }
    } catch {
      // ignore json parse errors
    }
    throw new Error(detail);
  }
  return res.json() as Promise<T>;
}

export const apiClient = {
  getCrops: () => requestJson<{ total: number; items: CropItem[] }>("/api/v1/crops"),
  getMarkets: (district?: string, state?: string, limit?: number) => {
    const qs = new URLSearchParams();
    if (district) qs.set("district", district);
    if (state) qs.set("state", state);
    if (limit) qs.set("limit", String(limit));
    const query = qs.toString();
    return requestJson<{ total: number; items: MarketItem[] }>(
      `/api/v1/markets${query ? `?${query}` : ""}`
    );
  },
  getLatestPrices: (
    cropOrParams?:
      | string
      | {
          crop?: string;
          commodity?: string;
          state?: string;
          state_id?: string;
          district?: string;
          district_id?: string;
          market?: string;
          market_id?: string;
          variety?: string;
          unit?: string;
          page?: number;
          page_size?: number;
        },
    market?: string
  ) => {
    const qs = new URLSearchParams();
    if (typeof cropOrParams === "string") {
      if (cropOrParams) qs.set("crop", cropOrParams);
      if (market) qs.set("market", market);
    } else if (cropOrParams) {
      if (cropOrParams.crop) qs.set("crop", cropOrParams.crop);
      if (cropOrParams.commodity) qs.set("commodity", cropOrParams.commodity);
      if (cropOrParams.state) qs.set("state", cropOrParams.state);
      if (cropOrParams.state_id) qs.set("state_id", cropOrParams.state_id);
      if (cropOrParams.district) qs.set("district", cropOrParams.district);
      if (cropOrParams.district_id) qs.set("district_id", cropOrParams.district_id);
      if (cropOrParams.market) qs.set("market", cropOrParams.market);
      if (cropOrParams.market_id) qs.set("market_id", cropOrParams.market_id);
      if (cropOrParams.variety) qs.set("variety", cropOrParams.variety);
      if (cropOrParams.unit) qs.set("unit", cropOrParams.unit);
      if (cropOrParams.page) qs.set("page", String(cropOrParams.page));
      if (cropOrParams.page_size) qs.set("page_size", String(cropOrParams.page_size));
    } else if (market) {
      qs.set("market", market);
    }
    return requestJson<{ total: number; unit?: string; items: PriceItem[] }>(
      `/api/v1/prices?${qs.toString()}`
    );
  },
  getPriceHistory: (params: {
    crop: string;
    state?: string;
    state_id?: string;
    district?: string;
    district_id?: string;
    market?: string;
    market_id?: string;
    variety?: string;
    start_date?: string;
    end_date?: string;
    recent_days?: number;
    unit?: string;
    sort_by?: string;
    sort_dir?: "asc" | "desc";
    limit?: number;
    page?: number;
    page_size?: number;
  }) => {
    const qs = new URLSearchParams({ crop: params.crop });
    if (params.state) qs.set("state", params.state);
    if (params.state_id) qs.set("state_id", params.state_id);
    if (params.district) qs.set("district", params.district);
    if (params.district_id) qs.set("district_id", params.district_id);
    if (params.market) qs.set("market", params.market);
    if (params.market_id) qs.set("market_id", params.market_id);
    if (params.variety) qs.set("variety", params.variety);
    if (params.start_date) qs.set("start_date", params.start_date);
    if (params.end_date) qs.set("end_date", params.end_date);
    if (params.recent_days) qs.set("recent_days", String(params.recent_days));
    if (params.unit) qs.set("unit", params.unit);
    if (params.sort_by) qs.set("sort_by", params.sort_by);
    if (params.sort_dir) qs.set("sort_dir", params.sort_dir);
    if (params.limit) qs.set("limit", String(params.limit));
    if (params.page) qs.set("page", String(params.page));
    if (params.page_size) qs.set("page_size", String(params.page_size));
    return requestJson<{
      total: number;
      page?: number;
      page_size?: number;
      unit?: string;
      summary: Record<string, string | number | null>;
      items: PriceItem[];
    }>(`/api/v1/prices/history?${qs.toString()}`);
  },
  getForecast: (params: {
    crop: string;
    market: string;
    horizon_days?: number;
    include_all_horizons?: boolean;
    unit?: string;
  }) => {
    const qs = new URLSearchParams({
      crop: params.crop,
      market: params.market,
      horizon_days: String(params.horizon_days ?? 7),
      include_all_horizons: String(params.include_all_horizons ?? false),
    });
    if (params.unit) qs.set("unit", params.unit);
    return requestJson<ForecastResponse>(`/api/v1/forecast?${qs.toString()}`);
  },
  getExplanation: (crop: string, market: string, horizon_days = 7) => {
    const qs = new URLSearchParams({ crop, market, horizon_days: String(horizon_days) });
    return requestJson<{
      farmer_summary_en: string;
      farmer_summary_gu: string;
      causality_note: string;
      positive_drivers: Array<{ label_en: string; label_gu: string; contribution: number }>;
      negative_drivers: Array<{ label_en: string; label_gu: string; contribution: number }>;
    }>(`/api/v1/intelligence/explanation?${qs.toString()}`);
  },
  compareMandis: (params: {
    crop: string;
    origin_market: string;
    quantity_quintals: number;
    vehicle_type: string;
  }) => {
    const qs = new URLSearchParams({
      crop: params.crop,
      origin_market: params.origin_market,
      quantity_quintals: String(params.quantity_quintals),
      vehicle_type: params.vehicle_type,
    });
    return requestJson<MandiComparisonResponse>(
      `/api/v1/intelligence/mandi-comparison?${qs.toString()}`
    );
  },
  getMarketTrends: (crop?: string, market?: string) => {
    const qs = new URLSearchParams();
    if (crop) qs.set("crop", crop);
    if (market) qs.set("market", market);
    return requestJson<{
      as_of_date: string;
      crops: Record<string, Record<string, unknown>>;
      recent_anomalies: AnomalyItem[];
      disclaimer: string;
    }>(`/api/v1/intelligence/market-trends?${qs.toString()}`);
  },
  getAnomalies: (crop?: string, market?: string, lookback_days = 90) => {
    const qs = new URLSearchParams({ lookback_days: String(lookback_days) });
    if (crop) qs.set("crop", crop);
    if (market) qs.set("market", market);
    return requestJson<{ count: number; anomalies: AnomalyItem[] }>(
      `/api/v1/intelligence/anomalies?${qs.toString()}`
    );
  },
  getAiSummary: (payload: {
    crop: string;
    state?: string;
    district?: string;
    market?: string;
    unit?: string;
    lang?: string;
    question?: string;
  }) =>
    requestJson<{
      provider: string;
      model: string;
      explanation: string;
      grounded_data: Record<string, unknown>;
    }>("/api/v1/intelligence/ai-summary", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  postRecommendation: (payload: Record<string, unknown>) =>
    requestJson<RecommendationResponse>("/api/v1/advice/recommendation", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  getAdviceHistory: (userId: string) =>
    requestJson<{ count: number; history: Array<Record<string, unknown>> }>(
      `/api/v1/advice/history?user_id=${encodeURIComponent(userId)}`
    ),
  registerFarmer: (payload: Record<string, unknown>) =>
    requestJson<{ status: string; access_token: string; profile: Record<string, unknown> }>(
      "/api/v1/farmer/register",
      { method: "POST", body: JSON.stringify(payload) }
    ),
  getFarmerProfile: (userId: string) =>
    requestJson<Record<string, unknown>>(
      `/api/v1/farmer/profile?user_id=${encodeURIComponent(userId)}`
    ),
  updateFarmerProfile: (userId: string, payload: Record<string, unknown>) =>
    requestJson<{ status: string; profile: Record<string, unknown> }>(
      `/api/v1/farmer/profile?user_id=${encodeURIComponent(userId)}`,
      { method: "PUT", body: JSON.stringify(payload) }
    ),
  saveConsent: (userId: string, consented: boolean, lang: string) =>
    requestJson<{ status: string; user_id: string; consented: boolean }>("/consent", {
      method: "POST",
      body: JSON.stringify({ user_id: userId, consented, lang }),
    }),
  subscribeNotifications: (payload: Record<string, unknown>) =>
    requestJson<Record<string, unknown>>("/api/v1/notifications/subscribe", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  updateNotificationPreferences: (payload: Record<string, unknown>) =>
    requestJson<Record<string, unknown>>("/api/v1/notifications/preferences", {
      method: "PUT",
      body: JSON.stringify(payload),
    }),
  getNotificationPreferences: (userId: string) =>
    requestJson<Record<string, unknown>>(
      `/api/v1/notifications/preferences?user_id=${encodeURIComponent(userId)}`
    ),
  getNotificationHistory: (userId: string) =>
    requestJson<{ total: number; items: Array<Record<string, unknown>> }>(
      `/api/v1/notifications/history?user_id=${encodeURIComponent(userId)}`
    ),

  // --- Nationwide Complete Dataset APIs ---
  getCommodities: (params?: {
    search?: string;
    category?: string;
    state?: string;
    market_id?: string;
    forecast_eligible?: boolean;
    sort_by?: string;
    sort_dir?: string;
    page?: number;
    page_size?: number;
  }) => {
    const qs = new URLSearchParams();
    if (params?.search) qs.set("search", params.search);
    if (params?.category) qs.set("category", params.category);
    if (params?.state) qs.set("state", params.state);
    if (params?.market_id) qs.set("market_id", params.market_id);
    if (params?.forecast_eligible !== undefined)
      qs.set("forecast_eligible", String(params.forecast_eligible));
    if (params?.sort_by) qs.set("sort_by", params.sort_by);
    if (params?.sort_dir) qs.set("sort_dir", params.sort_dir);
    qs.set("page", String(params?.page ?? 1));
    qs.set("page_size", String(params?.page_size ?? 50));
    return requestJson<{
      total: number;
      page: number;
      page_size: number;
      items: Array<Record<string, unknown>>;
    }>(`/api/v1/commodities?${qs.toString()}`);
  },
  getCommodityCategories: () =>
    requestJson<{
      total: number;
      items: Array<{ category: string; commodity_count: number; total_records: number }>;
    }>("/api/v1/commodities/categories"),
  getGeoStates: (hasPriceData?: boolean) => {
    const qs = new URLSearchParams();
    if (hasPriceData !== undefined) qs.set("has_price_data", String(hasPriceData));
    return requestJson<{
      total: number;
      states_count: number;
      ut_count: number;
      with_price_data_count: number;
      items: Array<Record<string, unknown>>;
    }>(`/api/v1/geography/states?${qs.toString()}`);
  },
  getGeoDistricts: (params?: {
    state?: string;
    state_code?: string;
    state_id?: string;
    has_price_data?: boolean;
    search?: string;
    page?: number;
    page_size?: number;
  }) => {
    const qs = new URLSearchParams();
    if (params?.state) qs.set("state", params.state);
    if (params?.state_code) qs.set("state_code", params.state_code);
    if (params?.state_id) qs.set("state_id", params.state_id);
    if (params?.has_price_data !== undefined)
      qs.set("has_price_data", String(params.has_price_data));
    if (params?.search) qs.set("search", params.search);
    qs.set("page", String(params?.page ?? 1));
    qs.set("page_size", String(params?.page_size ?? 100));
    return requestJson<{
      total: number;
      page: number;
      page_size: number;
      items: Array<Record<string, unknown>>;
    }>(`/api/v1/geography/districts?${qs.toString()}`);
  },
  getMarketsPaginated: (params?: {
    search?: string;
    state?: string;
    state_id?: string;
    district?: string;
    district_id?: string;
    verification_status?: string;
    page?: number;
    page_size?: number;
  }) => {
    const qs = new URLSearchParams();
    if (params?.search) qs.set("search", params.search);
    if (params?.state) qs.set("state", params.state);
    if (params?.state_id) qs.set("state_id", params.state_id);
    if (params?.district) qs.set("district", params.district);
    if (params?.district_id) qs.set("district_id", params.district_id);
    if (params?.verification_status) qs.set("verification_status", params.verification_status);
    qs.set("page", String(params?.page ?? 1));
    qs.set("page_size", String(params?.page_size ?? 50));
    return requestJson<{
      total: number;
      page: number;
      page_size: number;
      items: Array<Record<string, unknown>>;
    }>(`/api/v1/markets?${qs.toString()}`);
  },
  getNationwidePriceHistory: (params?: {
    state?: string;
    district?: string;
    market?: string;
    commodity?: string;
    variety?: string;
    grade?: string;
    start_date?: string;
    end_date?: string;
    unit?: string;
    sort_by?: string;
    sort_dir?: string;
    page?: number;
    page_size?: number;
  }) => {
    const qs = new URLSearchParams();
    if (params?.state) qs.set("state", params.state);
    if (params?.district) qs.set("district", params.district);
    if (params?.market) qs.set("market", params.market);
    if (params?.commodity) qs.set("commodity", params.commodity);
    if (params?.variety) qs.set("variety", params.variety);
    if (params?.grade) qs.set("grade", params.grade);
    if (params?.start_date) qs.set("start_date", params.start_date);
    if (params?.end_date) qs.set("end_date", params.end_date);
    if (params?.unit) qs.set("unit", params.unit);
    if (params?.sort_by) qs.set("sort_by", params.sort_by);
    if (params?.sort_dir) qs.set("sort_dir", params.sort_dir);
    qs.set("page", String(params?.page ?? 1));
    qs.set("page_size", String(params?.page_size ?? 50));
    return requestJson<{
      total: number;
      page: number;
      page_size: number;
      items: Array<Record<string, unknown>>;
      summary?: Record<string, unknown>;
    }>(`/api/v1/prices/history?${qs.toString()}`);
  },
  getCoverageIndia: () => requestJson<Record<string, unknown>>("/api/v1/coverage/india"),
  getAnalyticsTrends: (params: {
    commodity: string;
    state?: string;
    market?: string;
    granularity?: "daily" | "monthly" | "yearly";
    start_date?: string;
    end_date?: string;
  }) => {
    const qs = new URLSearchParams({ commodity: params.commodity });
    if (params.state) qs.set("state", params.state);
    if (params.market) qs.set("market", params.market);
    if (params.granularity) qs.set("granularity", params.granularity);
    if (params.start_date) qs.set("start_date", params.start_date);
    if (params.end_date) qs.set("end_date", params.end_date);
    return requestJson<{ points: Array<Record<string, unknown>> }>(
      `/api/v1/analytics/trends?${qs.toString()}`
    );
  },
  getAnalyticsSeasonal: (params: { commodity: string; state?: string; market?: string }) => {
    const qs = new URLSearchParams({ commodity: params.commodity });
    if (params.state) qs.set("state", params.state);
    if (params.market) qs.set("market", params.market);
    return requestJson<{ months: Array<Record<string, unknown>> }>(
      `/api/v1/analytics/seasonal?${qs.toString()}`
    );
  },
  getMlEligibility: (params?: {
    commodity?: string;
    state?: string;
    eligible_only?: boolean;
    page?: number;
    page_size?: number;
  }) => {
    const qs = new URLSearchParams();
    if (params?.commodity) qs.set("commodity", params.commodity);
    if (params?.state) qs.set("state", params.state);
    if (params?.eligible_only !== undefined)
      qs.set("eligible_only", String(params.eligible_only));
    qs.set("page", String(params?.page ?? 1));
    qs.set("page_size", String(params?.page_size ?? 50));
    return requestJson<{
      total: number;
      page: number;
      page_size: number;
      items: Array<Record<string, unknown>>;
    }>(`/api/v1/ml/eligibility?${qs.toString()}`);
  },
  getAdminOverview: () => requestJson<Record<string, unknown>>("/api/v1/admin/overview"),
  getAdminSources: () =>
    requestJson<{ total: number; items: Array<Record<string, unknown>> }>("/api/v1/admin/sources"),
  getAdminReconciliation: () =>
    requestJson<Record<string, Array<Record<string, unknown>>>>("/api/v1/admin/reconciliation"),
};
