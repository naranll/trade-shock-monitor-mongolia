/** Turn JSON values into text. Formatting only: no statistics are computed here. */

const whole = new Intl.NumberFormat('en-US', { maximumFractionDigits: 0 });

export const price = (value: number): string => whole.format(value);

/** "MNT/kg" in the file is shown as "MNT per kg". */
export const unitText = (unit: string): string => unit.replace('/', ' per ');

/** A signed number with a real minus sign; zero has no sign. */
export function signed(value: number, digits: number): string {
  const text = Math.abs(value).toFixed(digits);
  if (Number(text) === 0) return text;
  return (value > 0 ? '+' : '−') + text;
}

export type Direction = 'rise' | 'fall' | 'unchanged';

export const direction = (change: number): Direction =>
  change > 0 ? 'rise' : change < 0 ? 'fall' : 'unchanged';

/** The sign that travels with every colour, so colour is never the only signal. */
export const ARROW: Record<Direction, string> = { rise: '▲', fall: '▼', unchanged: '=' };
export const DIRECTION_WORD: Record<Direction, string> = { rise: 'rise', fall: 'fall', unchanged: 'unchanged' };

export function percentChange(change: number): string {
  // a tiny real change must not read as "0.0%", which would look like no change
  const digits = change !== 0 && Math.abs(change) < 0.05 ? 2 : 1;
  return `${signed(change, digits)}%`;
}

export const share = (value: number): string => `${Math.round(value * 100)}%`;

/** An interval level keeps one decimal when it has one: 0.9667 is "96.7%", not "97%". */
export const levelText = (value: number): string => `${Number((value * 100).toFixed(1))}%`;

/** A date shown only as exactly as the source knows it. */
export function eventDate(date: string, precision: 'day' | 'month' | 'year'): string {
  return date.slice(0, { day: 10, month: 7, year: 4 }[precision]);
}

/** The first part of a Git commit hash, as Git prints it. */
export const shortCommit = (hash: string): string => hash.slice(0, 7);
