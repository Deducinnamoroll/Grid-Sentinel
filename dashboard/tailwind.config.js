/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{js,jsx}'],
  theme: {
    extend: {
      // Not on Tailwind's default scale. Without these, border-white/6 and
      // border-white/8 are dropped and the border falls back to near-white.
      opacity: { 6: '0.06', 8: '0.08' },
    },
  },
  plugins: [],
}

