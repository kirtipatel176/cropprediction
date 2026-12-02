import type { Metadata, Viewport } from "next";
import "./globals.css";
import { FarmPriceProvider } from "@/lib/context";
import { AppShell } from "@/components/AppShell";

export const metadata: Metadata = {
  title: "FarmPrice Advisor · ગુજરાત કૃષિ બજાર માર્ગદર્શન",
  description:
    "Agricultural market intelligence, crop modal price forecasting, nearby mandi comparison, and farmer selling guidance.",
};

export const viewport: Viewport = {
  width: "device-width",
  initialScale: 1,
  viewportFit: "cover",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="gu">
      <body className="font-sans bg-[#ffffff] text-[#1d1d1f]">
        <FarmPriceProvider>
          <AppShell>{children}</AppShell>
        </FarmPriceProvider>
      </body>
    </html>
  );
}
