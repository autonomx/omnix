/** Places and lengths in the API are samples at this rate. */
export const SAMPLE_RATE = 48_000;

/** `3:24` */
export function clock(seconds: number): string {
  const whole = Math.max(0, Math.round(seconds));
  return `${Math.floor(whole / 60)}:${String(whole % 60).padStart(2, '0')}`;
}

export const sampleClock = (samples: number): string => clock(samples / SAMPLE_RATE);

/** `1.2 GB`; the disk counts in thousands. */
export function sizeText(bytes: number): string {
  for (const [unit, size] of [['GB', 1e9], ['MB', 1e6]] as const) if (bytes >= size) return `${(bytes / size).toFixed(bytes < 10 * size ? 1 : 0)} ${unit}`;
  return `${Math.ceil(bytes / 1000)} KB`;
}

/** Seconds from `3:24` or `204`; null when it is neither. */
export function secondsFrom(text: string): number | null {
  const match = /^\s*(?:(\d{1,2}):)?(\d{1,3})\s*$/.exec(text);
  if (!match) return null;
  return Number(match[1] ?? 0) * 60 + Number(match[2]);
}

const names = typeof Intl.DisplayNames === 'function' ? new Intl.DisplayNames(['en'], { type: 'language' }) : null;

export function languageName(code: string): string {
  return names?.of(code) ?? code;
}

/** The key that makes a double click one request. A form gets a new one whenever it changes. */
export function newFormKey(): string {
  const bytes = crypto.getRandomValues(new Uint8Array(16));
  return Array.from(bytes, (byte) => byte.toString(16).padStart(2, '0')).join('');
}
