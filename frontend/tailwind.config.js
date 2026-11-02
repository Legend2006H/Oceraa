/** @type {import('tailwindcss').Config} */
export default {
  content: [
    "./index.html",
    "./src/**/*.{js,ts,jsx,tsx}",
  ],
  theme: {
    extend: {
      colors: {
        surface: {
          base: '#0B0F19',
          card: '#111827',
          'card-hover': '#1F2937',
          overlay: '#1E293B',
        },
        border: {
          subtle: '#334155',
          strong: '#475569',
        },
        text: {
          primary: '#F8FAFC',
          secondary: '#94A3B8',
          muted: '#64748B',
        },
        primary: {
          DEFAULT: '#2563EB',
          hover: '#1D4ED8',
          foreground: '#FFFFFF',
        },
        accent: {
          indigo: '#6366F1',
        },
        status: {
          'provisional-bg': '#451A03',
          'provisional-border': '#D97706',
          'provisional-text': '#FBBF24',
          'approved-bg': '#064E3B',
          'approved-border': '#059669',
          'approved-text': '#34D399',
          'warning-bg': '#4A044E',
          'warning-border': '#C026D3',
          'warning-text': '#F472B6',
          'danger-bg': '#450A0A',
          'danger-border': '#DC2626',
          'danger-text': '#F87171',
        },
        highlight: {
          match: 'rgba(56, 189, 248, 0.25)',
          'match-border': '#38BDF8',
          missing: 'rgba(239, 68, 68, 0.2)',
          'missing-border': '#EF4444',
        },
      },
      fontFamily: {
        sans: ['Inter', 'system-ui', 'sans-serif'],
        mono: ['JetBrains Mono', 'Menlo', 'monospace'],
      },
    },
  },
  plugins: [],
}
