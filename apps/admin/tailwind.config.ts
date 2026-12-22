import type { Config } from "tailwindcss";

const config: Config = {
  content: ["./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        canvas: "var(--bg-canvas)",
        surface: "var(--bg-surface)",
        subtle: "var(--border-subtle)",
        primary: "var(--accent-primary)",
        warm: "var(--accent-warm)",
        ink: "var(--text-primary)",
        muted: "var(--text-muted)",
        danger: "var(--status-danger)",
      },
      fontFamily: {
        sans: ["var(--font-sans)", "system-ui", "sans-serif"],
        mono: ["var(--font-mono)", "monospace"],
      },
      borderRadius: {
        card: "14px",
        bubble: "10px",
        control: "8px",
      },
    },
  },
  plugins: [],
};

export default config;
