import type { Config } from 'tailwindcss';

/**
 * Mercurial design system — electric ember palette on deep charcoal.
 * Semantic mapping: idle=arc(blue) · sensing=volt(yellow) · acting=ember(orange).
 * Gradients run arc → volt → ember ("charge-up" direction).
 */
export default {
  content: ['./index.html', './src/**/*.{ts,tsx}'],
  darkMode: 'class',
  theme: {
    extend: {
      colors: {
        abyss: {
          950: '#0B0B0F',
          900: '#0E0E14',
          800: '#12121A',
          700: '#1A1A22',
          600: '#232330',
        },
        ember: {
          300: '#FFB07A',
          400: '#FF8C42',
          500: '#FF6B1A',
          600: '#E5540A',
          700: '#B84205',
        },
        volt: {
          300: '#FFE873',
          400: '#FFDF3D',
          500: '#FFD60A',
          600: '#D9B200',
        },
        arc: {
          300: '#7FBFFF',
          400: '#54ABFF',
          500: '#2E9BFF',
          600: '#1B6FE8',
          700: '#1454B8',
        },
        mercury: {
          100: '#EEF1F6',
          200: '#DDE2EA',
          300: '#C9CDD6',
          400: '#A8AEBB',
          500: '#7E8492',
          600: '#565B67',
        },
      },
      fontFamily: {
        sans: ['Inter', 'system-ui', 'sans-serif'],
      },
      letterSpacing: {
        mercurial: '0.08em',
        wide2: '0.16em',
      },
      backgroundImage: {
        'charge-up':
          'linear-gradient(135deg, #2E9BFF 0%, #FFD60A 55%, #FF6B1A 100%)',
        'glass-sheen':
          'linear-gradient(160deg, rgba(255,255,255,0.06) 0%, rgba(255,255,255,0.015) 40%, transparent 100%)',
      },
      boxShadow: {
        'glow-ember': '0 0 40px -8px rgba(255,107,26,0.45)',
        'glow-volt': '0 0 32px -8px rgba(255,214,10,0.4)',
        'glow-arc': '0 0 32px -8px rgba(46,155,255,0.45)',
        'glass-inset': 'inset 0 1px 0 rgba(255,255,255,0.08)',
      },
      animation: {
        'pulse-slow': 'pulse 4s cubic-bezier(0.4, 0, 0.6, 1) infinite',
      },
    },
  },
  plugins: [],
} satisfies Config;
