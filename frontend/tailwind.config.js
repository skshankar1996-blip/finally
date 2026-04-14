/** @type {import('tailwindcss').Config} */
module.exports = {
  content: ['./src/**/*.{js,ts,jsx,tsx,mdx}'],
  theme: {
    extend: {
      colors: {
        terminal: {
          bg: '#0d1117',
          panel: '#161b22',
          card: '#1f2937',
          border: '#30363d',
          text: '#e6edf3',
          muted: '#8b949e',
          yellow: '#ecad0a',
          blue: '#209dd7',
          purple: '#753991',
          green: '#3fb950',
          red: '#f85149',
        },
      },
      fontFamily: {
        mono: ['JetBrains Mono', 'Fira Code', 'Consolas', 'monospace'],
      },
    },
  },
  plugins: [],
}
