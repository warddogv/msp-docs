/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        canvas: "#FBFBFA",
        surface: "#FFFFFF",
        ink: "#2F3437",
        muted: "#787774",
        line: "#EAEAEA",
        accent: "#111111",
      },
      fontFamily: {
        sans: ["Switzer", "Helvetica Neue", "system-ui", "sans-serif"],
        serif: ["Newsreader", "Playfair Display", "Georgia", "serif"],
        mono: ["JetBrains Mono", "SF Mono", "monospace"],
      },
    },
  },
  plugins: [],
};
