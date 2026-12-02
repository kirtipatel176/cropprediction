import React from "react";
import { describe, expect, it, vi, beforeEach } from "vitest";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { convertPriceValue } from "@/lib/units";
import { CascadingGeoSelector, UnitSelector } from "@/components/ds/Selectors";
import { apiClient } from "@/lib/api";

describe("Price Unit Conversion & Cascading Selectors", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  it("converts quintal to 20kg and kg deterministically", () => {
    const r20 = convertPriceValue(2500, "Rs./Quintal", "20kg", "en");
    expect(r20.conversionSupported).toBe(true);
    expect(r20.value).toBe(500);
    expect(r20.displayUnit).toBe("₹/20 kg");

    const rKg = convertPriceValue(2500, "Rs./Quintal", "kg", "en");
    expect(rKg.conversionSupported).toBe(true);
    expect(rKg.value).toBe(25);
    expect(rKg.displayUnit).toBe("₹/kg");
  });

  it("preserves raw value and explains unsupported units", () => {
    const res = convertPriceValue(120, "Per Bag", "kg", "en");
    expect(res.conversionSupported).toBe(false);
    expect(res.value).toBe(120);
    expect(res.displayUnit).toBe("Per Bag");
    expect(res.reason).toContain("unsupported");
  });

  it("renders UnitSelector and changes selected unit", () => {
    const onChange = vi.fn();
    render(<UnitSelector value="quintal" onChange={onChange} lang="en" label="Price Unit" />);
    const select = screen.getByLabelText("Price Unit");
    fireEvent.change(select, { target: { value: "20kg" } });
    expect(onChange).toHaveBeenCalledWith("20kg");
  });

  it("cascades State -> District -> Market and resets child selections", async () => {
    vi.spyOn(apiClient, "getGeoStates").mockResolvedValue({
      total: 1,
      states_count: 1,
      ut_count: 0,
      with_price_data_count: 1,
      items: [{ lgd_code: "24", name: "Gujarat", market_count: 8 }],
    });
    vi.spyOn(apiClient, "getGeoDistricts").mockResolvedValue({
      total: 1,
      page: 1,
      page_size: 200,
      items: [{ district_lgd_code: "24_surat", district_name: "Surat", market_count: 1 }],
    });
    vi.spyOn(apiClient, "getMarketsPaginated").mockResolvedValue({
      total: 1,
      page: 1,
      page_size: 200,
      items: [{ market_id: "gj_surat_apmc", name: "Surat", district: "Surat", state: "Gujarat" }],
    });

    const onState = vi.fn();
    const onDistrict = vi.fn();
    const onMarket = vi.fn();

    render(
      <CascadingGeoSelector
        stateName="Gujarat"
        stateId="24"
        districtName="Surat"
        marketName="Surat"
        onStateChange={onState}
        onDistrictChange={onDistrict}
        onMarketChange={onMarket}
        lang="en"
      />
    );

    await waitFor(() => {
      expect(apiClient.getGeoStates).toHaveBeenCalled();
    });

    fireEvent.change(screen.getByLabelText("State"), { target: { value: "" } });
    expect(onState).toHaveBeenCalledWith("", "");

    fireEvent.change(screen.getByLabelText("District"), { target: { value: "" } });
    expect(onDistrict).toHaveBeenCalledWith("", "");
  });
});
