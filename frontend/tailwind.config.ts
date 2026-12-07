import type { Config } from 'tailwindcss'
export default { darkMode: ['class'], content: ['./index.html', './src/**/*.{ts,tsx}'], theme: { extend: { colors: Object.fromEntries(['background','foreground','card','muted','border','primary','accent'].map(name => [name, `hsl(var(--${name}) / <alpha-value>)`])), borderRadius: { xl: '1rem', '2xl': '1.5rem' } } }, plugins: [] } satisfies Config
