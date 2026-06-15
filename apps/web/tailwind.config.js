/** @type {import('tailwindcss').Config} */
export default {
  content: ['./src/**/*.{html,js,svelte,ts}'],
  theme: {
    extend: {
      colors: {
        krysa: {
          50: '#f0f7ff',
          100: '#e0efff',
          200: '#b9dfff',
          300: '#7cc8ff',
          400: '#36adff',
          500: '#0c8fff',
          600: '#006eff',
          700: '#0058d4',
          800: '#004ab3',
          900: '#0a1628',
          950: '#0b1121',
        },
        brand: {
          cyan: '#00d4ff',
          blue: '#3b82f6',
          purple: '#a855f7',
          pink: '#c084fc',
          dark: '#0f1629',
          darker: '#0b1121',
          card: '#1a2340',
          'card-hover': '#1f2b4d',
          border: '#2a3654',
        }
      },
      backgroundImage: {
        'brand-gradient': 'linear-gradient(135deg, #00d4ff 0%, #3b82f6 50%, #a855f7 100%)',
        'brand-gradient-r': 'linear-gradient(135deg, #a855f7 0%, #3b82f6 50%, #00d4ff 100%)',
        'brand-subtle': 'linear-gradient(135deg, rgba(0,212,255,0.1) 0%, rgba(59,130,246,0.1) 50%, rgba(168,85,247,0.05) 100%)',
        'glass': 'linear-gradient(135deg, rgba(255,255,255,0.05) 0%, rgba(255,255,255,0.02) 100%)',
      },
      boxShadow: {
        'glow': '0 0 20px rgba(0, 212, 255, 0.15)',
        'glow-lg': '0 0 40px rgba(0, 212, 255, 0.2)',
        'glow-purple': '0 0 20px rgba(168, 85, 247, 0.15)',
        '3d': '0 10px 40px rgba(0, 0, 0, 0.3), 0 0 0 1px rgba(255,255,255,0.05)',
        '3d-sm': '0 4px 20px rgba(0, 0, 0, 0.2), 0 0 0 1px rgba(255,255,255,0.05)',
      },
      animation: {
        'float': 'float 6s ease-in-out infinite',
        'pulse-glow': 'pulseGlow 2s ease-in-out infinite',
      },
      keyframes: {
        float: {
          '0%, 100%': { transform: 'translateY(0)' },
          '50%': { transform: 'translateY(-10px)' },
        },
        pulseGlow: {
          '0%, 100%': { boxShadow: '0 0 20px rgba(0, 212, 255, 0.2)' },
          '50%': { boxShadow: '0 0 40px rgba(0, 212, 255, 0.4)' },
        }
      }
    }
  },
  plugins: [require('@tailwindcss/typography')]
};
