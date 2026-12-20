/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        slatecore: {
          900: "#0d2230",
          800: "#143042",
          700: "#1e4259",
        },
        civic: {
          50: "#eef7f5",
          100: "#d6ede9",
          500: "#0d9488",
          600: "#0f766e",
          700: "#115e59",
        },
      },
      fontFamily: {
        sans: ["Inter", "system-ui", "-apple-system", "Segoe UI", "Roboto", "sans-serif"],
      },
    },
  },
  plugins: [],
};
