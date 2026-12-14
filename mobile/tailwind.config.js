/** @type {import('tailwindcss').Config} */
module.exports = {
  content: ["./app/**/*.{js,jsx,ts,tsx}", "./components/**/*.{js,jsx,ts,tsx}"],
  presets: [require("nativewind/preset")],
  darkMode: "class",
  theme: {
    extend: {
      colors: {
        zugu: {
          blue: "#2563EB",
          dark: "#173B75",
          light: "#EAF1FF",
          text: "#17243B",
          background: "#F4F7FC",
          muted: "#78869B",
          border: "#E5EAF2",
          green: "#15966A",
          orange: "#E99A24",
          red: "#DC4C50",
          white: "#FFFFFF",
        },
      },
      fontFamily: {
        manrope: ["Manrope"],
      },
      borderRadius: {
        card: 22,
        button: 16,
      },
    },
  },
  plugins: [],
};
