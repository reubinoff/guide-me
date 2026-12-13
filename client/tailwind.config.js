/** @type {import('tailwindcss').Config} */
export default {
  content: [
    "./index.html",
    "./src/**/*.{js,ts,jsx,tsx}",
  ],
  theme: {
    extend: {
      colors: {
        // Primary coral/orange gradient
        'primary': {
          50: '#fff5f2',
          100: '#ffe8e0',
          200: '#ffd4c6',
          300: '#ffb39d',
          400: '#ff8b6d',
          500: '#FF6B5B', // Main coral
          600: '#f04f3f',
          700: '#d83b2a',
          800: '#b72f20',
          900: '#922619',
          950: '#EA580C', // Electric orange
        },
        // Deep atmospheric backgrounds
        'surface': {
          base: '#0e1117',
          elevated: '#161b22',
          overlay: '#1f2937',
        },
        // Soft text colors
        'text': {
          primary: '#EDEDED',
          secondary: '#A1A1AA',
          tertiary: '#71717A',
        },
        // Glass/border colors
        'glass': {
          border: 'rgba(255, 255, 255, 0.1)',
          'border-light': 'rgba(255, 255, 255, 0.06)',
          fill: 'rgba(255, 255, 255, 0.05)',
        }
      },
      fontFamily: {
        sans: ['Inter Variable', 'Inter', '-apple-system', 'BlinkMacSystemFont', 'Segoe UI', 'sans-serif'],
        mono: ['JetBrains Mono', 'monospace'],
      },
      letterSpacing: {
        tighter: '-0.02em',
      },
      backdropBlur: {
        xs: '2px',
        'ultra': '24px',
      },
      boxShadow: {
        'glow-sm': '0 0 20px -5px rgba(234, 88, 12, 0.3)',
        'glow-md': '0 0 40px -10px rgba(234, 88, 12, 0.5)',
        'glow-lg': '0 0 60px -15px rgba(234, 88, 12, 0.7)',
        'glass': '0 8px 32px 0 rgba(0, 0, 0, 0.37)',
      },
      borderRadius: {
        'ultra': '24px',
      },
      animation: {
        'shimmer': 'shimmer 1.5s infinite',
        'spring-in': 'spring-in 0.5s cubic-bezier(0.34, 1.56, 0.64, 1)',
      },
      keyframes: {
        shimmer: {
          '0%': { backgroundPosition: '200% 0' },
          '100%': { backgroundPosition: '-200% 0' },
        },
        'spring-in': {
          '0%': { transform: 'scale(0)', opacity: '0' },
          '100%': { transform: 'scale(1)', opacity: '1' },
        },
      },
    },
  },
  plugins: [],
}






