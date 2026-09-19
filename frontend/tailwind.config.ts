import type { Config } from "tailwindcss";

export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        brand: {
          50: "#eef4ff",
          100: "#d9e5ff",
          500: "#3b6fed",
          600: "#2f59c4",
          700: "#26469b",
        },
      },
    },
  },
  plugins: [],
} satisfies Config;
