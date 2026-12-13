/*
 * The one market both apps are shown during the FirstChartView reference runs (FCV-0,
 * docs/trading/FIRSTCHARTVIEW_ADOPTION_PLAN_2026-12-12.md): a seeded random walk of BTC/USDT
 * bars, served to FirstChartView as Binance klines and to Omnix as `/api/trading/bars`.
 */

export const FIXTURE_NOW = Date.UTC(2026, 11, 10, 12, 7, 0);
export const FIXTURE_BAR_COUNT = 1500;
const BASE_PRICE = 48_000;

export type FixtureBar = { time: number; open: number; high: number; low: number; close: number; volume: number };

const INTERVAL_MINUTES: Record<string, number> = {
  '1m': 1, '3m': 3, '5m': 5, '15m': 15, '30m': 30, '1h': 60, '2h': 120, '4h': 240, '6h': 360, '8h': 480,
  '12h': 720, '1d': 1440, '3d': 4320, '1w': 10080, '1M': 43200, '1mo': 43200,
};

export function intervalMinutes(interval: string): number {
  const minutes = INTERVAL_MINUTES[interval];
  if (!minutes) throw new Error(`fixture: unsupported interval ${interval}`);
  return minutes;
}

function mulberry32(seed: number): () => number {
  let state = seed >>> 0;
  return () => {
    state = (state + 0x6d2b79f5) >>> 0;
    let t = state;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4_294_967_296;
  };
}

const cache = new Map<string, FixtureBar[]>();

/** Bars for an interval, oldest first, the last one open at FIXTURE_NOW. */
export function fixtureBars(interval: string): FixtureBar[] {
  const cached = cache.get(interval);
  if (cached) return cached;
  const stepMs = intervalMinutes(interval) * 60_000;
  const lastOpen = Math.floor(FIXTURE_NOW / stepMs) * stepMs;
  const random = mulberry32(intervalMinutes(interval) * 7_919);
  const volatility = 0.004 * Math.sqrt(intervalMinutes(interval) / 15);
  const bars: FixtureBar[] = [];
  let close = BASE_PRICE * 0.82;
  for (let index = 0; index < FIXTURE_BAR_COUNT; index += 1) {
    const time = lastOpen - (FIXTURE_BAR_COUNT - 1 - index) * stepMs;
    const open = close;
    const drift = Math.sin(index / 140) * volatility * 0.35;
    close = Math.max(1, open * (1 + drift + (random() - 0.5) * 2 * volatility));
    const high = Math.max(open, close) * (1 + random() * volatility * 0.8);
    const low = Math.min(open, close) * (1 - random() * volatility * 0.8);
    const volume = 20 + random() * 180 + (Math.abs(close - open) / open) * 40_000;
    bars.push({ time, open: round(open), high: round(high), low: round(low), close: round(close), volume: round(volume) });
  }
  cache.set(interval, bars);
  return bars;
}

function round(value: number): number {
  return Math.round(value * 100) / 100;
}

/** Binance `/api/v3/klines` rows for a request's interval, limit and optional endTime. */
export function binanceKlines(url: URL): unknown[][] {
  const interval = url.searchParams.get('interval') ?? '15m';
  const limit = Number(url.searchParams.get('limit') ?? '500');
  const endTime = url.searchParams.get('endTime');
  const stepMs = intervalMinutes(interval) * 60_000;
  let bars = fixtureBars(interval);
  if (endTime) bars = bars.filter((bar) => bar.time <= Number(endTime));
  return bars.slice(-limit).map((bar) => [
    bar.time, String(bar.open), String(bar.high), String(bar.low), String(bar.close), String(bar.volume),
    bar.time + stepMs - 1, String(bar.volume * bar.close), 1000, String(bar.volume / 2), String((bar.volume / 2) * bar.close), '0',
  ]);
}

/** The last bar as a 24-hour quote, as FirstChartView's `/api/market?quotesOnly=1` gives it. */
export function fixtureQuote(symbol: string) {
  const bars = fixtureBars('15m');
  const last = bars.at(-1)!;
  const dayAgo = bars.at(-97)!;
  return {
    symbol,
    price: last.close,
    open: dayAgo.open,
    high: Math.max(...bars.slice(-96).map((bar) => bar.high)),
    low: Math.min(...bars.slice(-96).map((bar) => bar.low)),
    volume: bars.slice(-96).reduce((sum, bar) => sum + bar.volume, 0),
    change: ((last.close - dayAgo.open) / dayAgo.open) * 100,
    bid: round(last.close - 0.01),
    ask: last.close,
  };
}
