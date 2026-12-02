import "@testing-library/jest-dom";
import React from "react";
import { vi } from "vitest";

// Mock next/navigation for client components
vi.mock("next/navigation", () => ({
  usePathname: () => "/",
  useRouter: () => ({
    push: vi.fn(),
    replace: vi.fn(),
    prefetch: vi.fn(),
  }),
}));

// Mock Recharts ResponsiveContainer so JSDOM renders charts cleanly without resize observer
vi.mock("recharts", async () => {
  const actual = await vi.importActual<typeof import("recharts")>("recharts");
  return {
    ...actual,
    ResponsiveContainer: ({ children }: { children: React.ReactNode }) =>
      React.createElement("div", { style: { width: 800, height: 300 } }, children),
  };
});
