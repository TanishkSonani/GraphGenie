/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,ts,jsx,tsx}"],
  theme: {
    extend: {
      colors: {
        brand: {
          50: "#eef6ff", 100: "#d9ecff", 200: "#bcdcff", 300: "#8ec5ff",
          400: "#599fff", 500: "#2f7bf6", 600: "#1a5fe0", 700: "#174bb4",
          800: "#173f8f", 900: "#173872",
        },
        ink: { 900: "#0b1220", 800: "#111827", 700: "#1f2937", 600: "#374151",
               500: "#6b7280", 400: "#9ca3af", 300: "#d1d5db", 200: "#e5e7eb",
               100: "#f3f4f6", 50: "#f9fafb" },
        sev: { critical: "#dc2626", high: "#ea580c", medium: "#ca8a04",
               low: "#2563eb", info: "#6b7280" },
      },
      fontFamily: {
        sans: ["Inter", "system-ui", "Segoe UI", "sans-serif"],
        mono: ["ui-monospace", "SFMono-Regular", "Menlo", "monospace"],
      },
      boxShadow: {
        card: "0 1px 2px rgba(16,24,40,0.06), 0 1px 3px rgba(16,24,40,0.10)",
        "xs": "0 1px 1px rgba(16,24,40,0.05)",
        "sm": "0 1px 2px rgba(16,24,40,0.08), 0 1px 3px rgba(16,24,40,0.06)",
        "md": "0 2px 4px rgba(16,24,40,0.06), 0 4px 12px rgba(16,24,40,0.08)",
        "lg": "0 4px 8px rgba(16,24,40,0.08), 0 12px 28px rgba(16,24,40,0.12)",
        "pop": "0 8px 16px rgba(16,24,40,0.10), 0 20px 40px rgba(16,24,40,0.14)",
        "focus": "0 0 0 3px rgba(47,123,246,0.35)",
      },
      backgroundImage: {
        "gradient-subtle": "linear-gradient(180deg, #ffffff 0%, #f7f8fb 100%)",
        "gradient-brand": "linear-gradient(135deg, #2f7bf6 0%, #1a5fe0 100%)",
        "gradient-card-hover": "linear-gradient(180deg, #ffffff 0%, #f3f7ff 100%)",
        "gradient-hero": "linear-gradient(120deg, #eef6ff 0%, #f7f8fb 55%, #ffffff 100%)",
      },
      borderRadius: {
        xl: "0.875rem",
        "2xl": "1.125rem",
      },
      transitionTimingFunction: {
        spring: "cubic-bezier(0.34, 1.56, 0.64, 1)",
      },
      keyframes: {
        shimmer: {
          "100%": { transform: "translateX(100%)" },
        },
        "fade-in": {
          from: { opacity: "0" },
          to: { opacity: "1" },
        },
      },
      animation: {
        shimmer: "shimmer 1.6s infinite",
        "fade-in": "fade-in 0.2s ease-out",
      },
    },
  },
  plugins: [],
};