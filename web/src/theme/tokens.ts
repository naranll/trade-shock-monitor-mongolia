/**
 * Every colour, space and type size of the site. No other file may contain a hex value.
 * Meaning of the colours (docs/notes/web_design_brief.md): one colour, one meaning.
 */
export const color = {
  // surfaces
  page: '#070d1f',
  panel: '#0f1b37',
  raised: '#16264a',
  border: '#1e3562',
  borderStrong: '#4a66a0',
  // text
  textPrimary: '#e8eefb',
  textSecondary: '#b4c2e0',
  textMuted: '#8fa1c7',
  // the four meanings
  actual: '#4a8fd6', // actual or history, nothing else
  forecast: '#f2b84b', // forecast or prediction
  trade: '#2fbfa5', // partners and trade: reserved, not used on the Home view
  risk: '#f2706a', // risk: disruption events and a price rise
  // map fills, dark enough for white labels. A rise is coral (a risk to households); a fall has no colour of its own
  mapRise: '#a8454a',
  mapFall: '#5f6878',
  mapUnchanged: '#2c3654',
} as const;

export const space = { xs: 4, s: 8, m: 12, l: 16, xl: 24 } as const;

export const type = {
  family: "'Segoe UI', system-ui, -apple-system, Roboto, sans-serif",
  small: 12,
  body: 13,
  large: 15,
  value: 20,
  headline: 26,
} as const;

export const radius = 4;

/** Put the tokens on :root as CSS variables, so global.css needs no literal values. */
export function applyTokens(root: HTMLElement = document.documentElement): void {
  const set = (name: string, value: string) => root.style.setProperty(name, value);
  const kebab = (name: string) => name.replace(/[A-Z]/g, (c) => '-' + c.toLowerCase());
  for (const [name, value] of Object.entries(color)) set(`--color-${kebab(name)}`, value);
  for (const [name, value] of Object.entries(space)) set(`--space-${name}`, `${value}px`);
  for (const [name, value] of Object.entries(type)) {
    set(`--type-${name}`, typeof value === 'number' ? `${value}px` : value);
  }
  set('--radius', `${radius}px`);
}

/** Mix two hex colours; t = 0 gives `from`, t = 1 gives `to`. */
export function mix(from: string, to: string, t: number): string {
  const channel = (hex: string, i: number) => parseInt(hex.slice(1 + 2 * i, 3 + 2 * i), 16);
  const parts = [0, 1, 2].map((i) => Math.round(channel(from, i) * (1 - t) + channel(to, i) * t));
  return `rgb(${parts.join(',')})`;
}
