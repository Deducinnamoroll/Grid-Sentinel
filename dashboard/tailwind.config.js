/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{js,jsx}'],
  theme: {
    extend: {
      // Not on Tailwind's default scale. Without these, border-white/6 and
      // border-white/8 are dropped and the border falls back to near-white.
      opacity: { 6: '0.06', 8: '0.08' },
      fontFamily: {
        display: ['"Familjen Grotesk Variable"', 'system-ui', 'sans-serif'],
      },
      borderRadius: { xl: '10px', '2xl': '10px', '3xl': '12px' },
      colors: {
        ground: '#182125',
        panel: '#202a2f',
        well: '#151c20',
        solar: '#f2b632',
        // The page's neutrals: a warm grey instead of Tailwind's blue one. 500
        // and 600 are lifted so small text stays readable on the panels.
        slate: {
          50: '#f8f5ee',
          100: '#ece8df',
          200: '#dcd9d0',
          300: '#c6c6be',
          400: '#adb1ab',
          500: '#9aa19d',
          600: '#949b97',
          700: '#3a464c',
        },
        sky: {
          200: '#b9e2e9',
          300: '#8fd0dd',
          400: '#5bb9cb',
          500: '#3a8fa3',
        },
      },
    },
  },
  plugins: [],
}
