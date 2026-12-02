import React from "react";
import { describe, expect, it, vi, beforeEach } from "vitest";
import { render, screen, waitFor, fireEvent } from "@testing-library/react";
import { FarmPriceProvider } from "@/lib/context";
import { AppShell } from "@/components/AppShell";
import { FarmerDashboard } from "@/components/modules/FarmerDashboard";
import { PriceExplorer } from "@/components/modules/PriceExplorer";
import { ForecastDashboard } from "@/components/modules/ForecastDashboard";
import { MandiComparison } from "@/components/modules/MandiComparison";
import { DecisionSupport } from "@/components/modules/DecisionSupport";
import { MarketIntelligence } from "@/components/modules/MarketIntelligence";
import { AlertsManager } from "@/components/modules/AlertsManager";
import { OnboardingFlow } from "@/components/modules/OnboardingFlow";
import { MarketAssistant } from "@/components/modules/MarketAssistant";
import { ProfileSettings } from "@/components/modules/ProfileSettings";
import { WelcomeLanding } from "@/components/modules/WelcomeLanding";

function mockFetchSuccess() {
  return vi.spyOn(globalThis, "fetch").mockImplementation(async (input) => {
    const url = String(input);
    if (url.includes("/api/v1/crops")) {
      return new Response(
        JSON.stringify({
          total: 1,
          items: [
            {
              id: "onion",
              name_en: "Onion",
              name_gu: "ડુંગળી",
              name_hi: "प्याज़",
              perishability: "medium",
              spoilage_rate_per_week: 0.015,
              storage_cost_per_quintal_per_week: 25,
              max_safe_holding_days: 45,
              varieties: ["Other"],
            },
          ],
        }),
        { status: 200 }
      );
    }
    if (url.includes("/api/v1/markets")) {
      return new Response(
        JSON.stringify({
          total: 1,
          items: [
            {
              market_id: "gj_surat_apmc",
              name: "Surat",
              name_gu: "સુરત APMC",
              name_hi: "सूरत APMC",
              district: "Surat",
              state: "Gujarat",
              latitude: 21.19,
              longitude: 72.83,
              verification_status: "verified",
            },
          ],
        }),
        { status: 200 }
      );
    }
    if (url.includes("/api/v1/prices/history")) {
      return new Response(
        JSON.stringify({
          total: 2,
          summary: {
            latest_modal_price: 1950,
            avg_modal_price: 1850,
            min_price: 1700,
            max_price: 2100,
          },
          items: [
            {
              date: "2026-11-30",
              market_id: "gj_surat_apmc",
              market: "Surat",
              variety: "Other",
              min_price: 1700,
              max_price: 2000,
              modal_price: 1850,
              rain_mm: 0,
              temperature_max: 31,
            },
            {
              date: "2026-12-01",
              market_id: "gj_surat_apmc",
              market: "Surat",
              variety: "Other",
              min_price: 1800,
              max_price: 2100,
              modal_price: 1950,
              rain_mm: 0,
              temperature_max: 32,
            },
          ],
        }),
        { status: 200 }
      );
    }
    if (url.includes("/api/v1/prices?")) {
      return new Response(
        JSON.stringify({
          total: 1,
          items: [
            {
              date: "2026-12-01",
              market_id: "gj_surat_apmc",
              market: "Surat",
              variety: "Other",
              min_price: 1700,
              max_price: 2100,
              modal_price: 1950,
              rain_mm: 0,
              temperature_max: 32,
            },
          ],
        }),
        { status: 200 }
      );
    }
    if (url.includes("/api/v1/forecast")) {
      return new Response(
        JSON.stringify({
          crop: "Onion",
          market: "Surat",
          forecast_horizon_days: 7,
          current_price: 1950,
          predicted_price: 2120,
          expected_change: 170,
          expected_change_pct: 8.72,
          lower_prediction_bound: 1980,
          upper_prediction_bound: 2260,
          interval_width: 280,
          interval_width_pct: 14.3,
          nominal_coverage: 0.8,
          empirical_coverage: 0.82,
          historical_model_error: { mae: 120, smape: 6.5 },
          reliability: "high",
          risk_level: "low",
          is_stale: false,
          days_since_update: 1,
          data_date: "2026-12-01",
          last_updated_timestamp: "2026-12-01T10:00:00Z",
          model_version: "lgbm_h7_artifact",
          uncertainty_disclaimer: "Not a price guarantee",
          uncertainty_disclaimer_gu: "ભાવની ગેરંટી નથી.",
          warnings: [],
          horizons: {
            "7": {
              crop: "Onion",
              market: "Surat",
              forecast_horizon_days: 7,
              current_price: 1950,
              predicted_price: 2120,
              lower_prediction_bound: 1980,
              upper_prediction_bound: 2260,
              expected_change_pct: 8.72,
              reliability: "high",
            },
          },
        }),
        { status: 200 }
      );
    }
    if (url.includes("/api/v1/intelligence/explanation")) {
      return new Response(
        JSON.stringify({
          farmer_summary_en: "Recent prices moved upward.",
          farmer_summary_gu: "તાજેતરના ભાવ વધ્યા છે.",
          causality_note: "Statistical association only.",
          positive_drivers: [],
          negative_drivers: [],
        }),
        { status: 200 }
      );
    }
    if (url.includes("/api/v1/intelligence/mandi-comparison")) {
      return new Response(
        JSON.stringify({
          crop: "Onion",
          as_of_date: "2026-12-01",
          quantity_quintals: 20,
          vehicle_type: "pickup_mini_truck",
          best_market: "Padra",
          best_net_value: 2150,
          comparisons: [
            {
              market_id: "gj_padra_apmc",
              market_name: "Padra",
              district: "Vadodara",
              distance_km: 90,
              road_distance_km: 112,
              current_price: 2300,
              estimated_expenses: 150,
              estimated_net_value: 2150,
              estimated_net_lot_value: 43000,
              expense_breakdown: {},
              price_update_date: "2026-12-01",
              days_since_update: 0,
              ranking: 1,
              data_reliability_status: "fresh",
            },
          ],
          limitations: ["Guidance only."],
        }),
        { status: 200 }
      );
    }
    if (url.includes("/api/v1/advice/recommendation")) {
      return new Response(
        JSON.stringify({
          decision: {
            recommendation: "CONSIDER_WAITING",
            crop: "Onion",
            current_market: "Surat",
            horizon_days: 7,
            quantity_quintals: 25,
            current_estimated_net_value: 1870,
            current_estimated_net_lot_value: 46750,
            expected_future_net_value: 2010,
            expected_future_net_lot_value: 50250,
            estimated_incremental_value: 140,
            estimated_incremental_lot_value: 3500,
            downside_scenario: { future_net_value_lot: 47000 },
            expected_scenario: { future_net_value_lot: 50250 },
            upside_scenario: { future_net_value_lot: 53000 },
            alternative_mandi: null,
            risk_level: "low",
            forecast_reliability: "high",
            explanation: "Consider waiting 7 days.",
            explanation_gu: "૭ દિવસ રાહ જોવાનું વિચારો.",
            important_limitations: ["Guidance only."],
            model_version: "lgbm_h7_artifact",
          },
          risk_analysis: null,
          explanation: {
            farmer_summary_en: "Recent prices moved upward.",
            farmer_summary_gu: "તાજેતરના ભાવ વધ્યા છે.",
            causality_note: "Statistical association only.",
          },
        }),
        { status: 200 }
      );
    }
    if (url.includes("/api/v1/intelligence/market-trends")) {
      return new Response(
        JSON.stringify({
          as_of_date: "2026-12-01",
          crops: {
            Onion: {
              trend: {
                trend_direction: "upward",
                change_7d_pct: 5.2,
                change_30d_pct: 12.1,
                change_90d_pct: 18.0,
                seasonality: { monthly_profile: [{ month: 12, median_price: 1950 }] },
              },
              market_differences: { spread_inr: 350, markets: [] },
              weather_observations: { available: false, observational_note: "No weather" },
              arrivals_trend: { available: false, note: "Unavailable" },
            },
          },
          recent_anomalies: [],
          disclaimer: "Observational",
        }),
        { status: 200 }
      );
    }
    if (url.includes("/api/v1/intelligence/anomalies")) {
      return new Response(JSON.stringify({ count: 0, anomalies: [] }), { status: 200 });
    }
    if (url.includes("/api/v1/notifications/history")) {
      return new Response(JSON.stringify({ total: 0, items: [] }), { status: 200 });
    }
    if (url.includes("/api/v1/notifications/subscribe")) {
      return new Response(JSON.stringify({ status: "subscribed" }), { status: 200 });
    }
    if (url.includes("/api/v1/advice/history")) {
      return new Response(JSON.stringify({ count: 0, history: [] }), { status: 200 });
    }
    if (url.includes("/api/v1/farmer/profile")) {
      return new Response(
        JSON.stringify({
          user_id: "farmer_1",
          display_name: "Rameshbhai",
          district: "Surat",
          crops_grown: ["Onion"],
          preferred_markets: ["Surat"],
        }),
        { status: 200 }
      );
    }
    if (url.includes("/consent")) {
      return new Response(JSON.stringify({ status: "saved", consented: false }), { status: 200 });
    }
    return new Response(JSON.stringify({}), { status: 200 });
  });
}

describe("FarmPrice Frontend Application", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
    window.localStorage.clear();
  });

  it("renders FarmerDashboard in Gujarati by default and switches to English and Hindi", async () => {
    mockFetchSuccess();
    render(
      <FarmPriceProvider>
        <AppShell>
          <FarmerDashboard />
        </AppShell>
      </FarmPriceProvider>
    );

    expect(screen.getByText("ખેડૂત બજાર ડેશબોર્ડ")).toBeInTheDocument();

    await waitFor(() => {
      expect(screen.getAllByText("₹1,950").length).toBeGreaterThan(0);
      expect(screen.getAllByText("₹2,120").length).toBeGreaterThan(0);
    });

    fireEvent.click(screen.getAllByRole("button", { name: "EN" })[0]);
    expect(screen.getByText("Farmer Market Dashboard")).toBeInTheDocument();

    fireEvent.click(screen.getAllByRole("button", { name: "हिन्दी" })[0]);
    expect(screen.getByText("किसान बाजार डैशबोर्ड")).toBeInTheDocument();
  });

  it("renders PriceExplorer, ForecastDashboard, MandiComparison, and MarketIntelligence", async () => {
    mockFetchSuccess();
    const { unmount } = render(
      <FarmPriceProvider>
        <PriceExplorer />
      </FarmPriceProvider>
    );
    await waitFor(() => expect(screen.getAllByText("₹1,950").length).toBeGreaterThan(0));
    unmount();

    render(
      <FarmPriceProvider>
        <ForecastDashboard />
        <MandiComparison />
        <MarketIntelligence />
      </FarmPriceProvider>
    );
    await waitFor(() => {
      expect(screen.getAllByText("₹2,150").length).toBeGreaterThan(0);
      expect(screen.getAllByText("પાદરા").length).toBeGreaterThan(0);
    });
  });

  it("handles API error states gracefully in ForecastDashboard", async () => {
    vi.spyOn(globalThis, "fetch").mockImplementation(
      async () =>
        new Response(JSON.stringify({ detail: "Forecast service unavailable" }), { status: 503 })
    );
    render(
      <FarmPriceProvider>
        <ForecastDashboard />
      </FarmPriceProvider>
    );
    await waitFor(() => {
      expect(screen.getByText("Forecast service unavailable")).toBeInTheDocument();
    });
  });

  it("submits DecisionSupport and AlertsManager forms cleanly", async () => {
    mockFetchSuccess();
    render(
      <FarmPriceProvider>
        <DecisionSupport />
        <AlertsManager />
      </FarmPriceProvider>
    );

    fireEvent.click(screen.getByRole("button", { name: "માર્ગદર્શન મેળવો" }));
    await waitFor(() => {
      expect(screen.getByText("રાહ જોવાનું વિચારો")).toBeInTheDocument();
      expect(screen.getAllByText("₹50,250").length).toBeGreaterThan(0);
    });

    fireEvent.click(screen.getByRole("button", { name: "ચેતવણી ચાલુ કરો" }));
    await waitFor(() => {
      expect(screen.getByText("Subscription saved.")).toBeInTheDocument();
    });
  });

  it("validates explicit consent on OnboardingFlow before submitting", async () => {
    mockFetchSuccess();
    render(
      <FarmPriceProvider>
        <OnboardingFlow />
      </FarmPriceProvider>
    );

    const nameInput = screen.getByPlaceholderText("e.g. Rameshbhai Patel");
    fireEvent.change(nameInput, { target: { value: "Kiran Patel" } });

    const submitBtn = screen.getByRole("button", { name: "નોંધણી પૂર્ણ કરો" });
    fireEvent.click(submitBtn);

    await waitFor(() => {
      expect(screen.getByText("Explicit consent is required")).toBeInTheDocument();
    });
  });

  it("renders MarketAssistant, ProfileSettings with consent dialog, and WelcomeLanding", async () => {
    mockFetchSuccess();
    render(
      <FarmPriceProvider>
        <WelcomeLanding />
        <MarketAssistant />
        <ProfileSettings />
      </FarmPriceProvider>
    );

    expect(
      screen.getByText("ભારતીય ખેડૂતો માટે વિશ્વસનીય કૃષિ બજાર માર્ગદર્શન")
    ).toBeInTheDocument();

    const promptInput = screen.getByPlaceholderText(/પ્રશ્ન પૂછો/);
    fireEvent.change(promptInput, { target: { value: "સુરતમાં ડુંગળીનો ભાવ શું છે?" } });
    fireEvent.click(screen.getByRole("button", { name: "પૂછો" }));

    await waitFor(() => {
      expect(screen.getByText("નોંધાયેલ બજાર માહિતી")).toBeInTheDocument();
      expect(screen.getByText("મોડેલ અંદાજ અને કારણો")).toBeInTheDocument();
    });

    fireEvent.click(
      screen.getByRole("button", { name: "સંમતિ પાછી ખેંચો અને સૂચનાઓ બંધ કરો" })
    );
    expect(screen.getByRole("dialog")).toBeInTheDocument();
  });
});
