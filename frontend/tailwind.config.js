/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        kira: {
          black: "#070707",
          panel: "#101012",
          soft: "#17171a",
          line: "#26262b",
          gray: "#8b8b94",
          orange: "#ff7a18",
          orangeSoft: "#ffa45c",
        },
      },
      fontFamily: {
        sans: ["Inter", "Segoe UI", "system-ui", "sans-serif"],
        mono: ["JetBrains Mono", "Consolas", "monospace"],
      },
      boxShadow: {
        glow: "0 0 40px rgba(255, 122, 24, 0.18)",
      },
    },
  },
  plugins: [],
};
