import type { Config } from "tailwindcss";

const config: Config = {
  content: [
    "./src/pages/**/*.{js,ts,jsx,tsx,mdx}",
    "./src/components/**/*.{js,ts,jsx,tsx,mdx}",
    "./src/app/**/*.{js,ts,jsx,tsx,mdx}",
  ],
  theme: {
    extend: {
      colors: {
        background: "#ffffff",
        secondaryBg: "#f5f5f7",
        foreground: "#1d1d1f",
        secondaryText: "#6e6e73",
        primary: {
          DEFAULT: "#0071e3",
          dark: "#0066cc",
          light: "#dbeafe",
          foreground: "#ffffff",
        },
        secondary: {
          DEFAULT: "#0066cc",
          foreground: "#ffffff",
        },
        accentSoft: "#dbeafe",
        warm: "#f5f5f7",
        positive: "#1d7a47",
        negative: "#d92d20",
        error: "#d92d20",
        warning: "#b45309",
        divider: "#e5e7eb",
        border: "#e5e7eb",
        surface: "#ffffff",
        muted: {
          DEFAULT: "#f5f5f7",
          foreground: "#6e6e73",
        },
      },
      fontFamily: {
        sans: [
          "-apple-system",
          "BlinkMacSystemFont",
          '"SF Pro Text"',
          '"SF Pro Display"',
          '"Segoe UI"',
          '"Noto Sans Gujarati"',
          '"Noto Sans Devanagari"',
          "sans-serif",
        ],
        display: [
          "-apple-system",
          "BlinkMacSystemFont",
          '"SF Pro Display"',
          '"Segoe UI"',
          "sans-serif",
        ],
      },
      borderRadius: {
        control: "8px",
        panel: "12px",
        feature: "24px",
      },
    },
  },
  plugins: [],
};

export default config;
