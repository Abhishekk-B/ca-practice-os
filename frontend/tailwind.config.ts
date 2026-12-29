import type { Config } from "tailwindcss";

export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        brand: {
          50: "#eef4ff",
          100: "#dbe6fe",
          500: "#2b59c3",
          600: "#1e429f",
          700: "#17327a",
          900: "#0f2152",
        },
      },
    },
  },
  plugins: [],
} satisfies Config;
