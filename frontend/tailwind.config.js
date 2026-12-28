/** @type {import('tailwindcss').Config} */
export default {
  darkMode: 'class',
  content: ['./index.html', './src/**/*.{js,ts,jsx,tsx}'],
  theme: {
    extend: {
      colors: {
        midnight: '#17242B',
        slateurban: '#344D5A',
        tealurban: '#398F88',
        mintmuted: '#A5C8BB',
        sandwarm: '#D8C6A3',
        cloudwhite: '#EDF1EF',
        amberalert: '#D69C51',
        coralcrit: '#D66F68',
      },
    },
  },
  plugins: [],
}
