/** @type {import('tailwindcss').Config} */
module.exports = {
  content: [
    "./src/pages/**/*.{js,ts,jsx,tsx,mdx}",
    "./src/components/**/*.{js,ts,jsx,tsx,mdx}",
    "./src/app/**/*.{js,ts,jsx,tsx,mdx}",
  ],
  theme: {
    extend: {
      colors: {
        canvas: "#f8f9fe",
        brand: {
          purple: "#7c3aed",
          blue: "#3b82f6",
          pink: "#ec4899",
          dark: "#0a0a0f",
        },
        pastel: {
          lavender: "#eeeffc",
          lavenderBorder: "#dce0fa",
          pink: "#fdf0f4",
          pinkBorder: "#fadbe4",
          cyan: "#f0f9ff",
          cyanBorder: "#e0f2fe",
          emerald: "#ecfdf5",
          emeraldBorder: "#d1fae5",
        },
      },
      borderRadius: {
        "3xl": "1.75rem",
        "4xl": "2.25rem",
      },
      boxShadow: {
        saas: "0 20px 60px -15px rgba(15, 23, 42, 0.25)",
        card: "0 2px 12px -2px rgba(15, 23, 42, 0.04), 0 1px 3px 0 rgba(15, 23, 42, 0.02)",
        glow: "0 8px 30px rgba(124, 58, 237, 0.35)",
      },
    },
  },
  plugins: [],
};
