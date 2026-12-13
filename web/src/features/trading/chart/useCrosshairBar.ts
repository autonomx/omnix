import { useEffect, useState } from 'react';
import type { MarketBar } from '../tradingTypes';
import type { TradingChartAdapter } from './chartAdapter';

/** The bar whose time is `time` (epoch seconds), by binary search over bars in time order; null past the data. */
export function barAtChartTime(bars: readonly MarketBar[], time: number): MarketBar | null {
  let low = 0;
  let high = bars.length - 1;
  while (low <= high) {
    const middle = (low + high) >> 1;
    const barTime = Math.floor(Date.parse(bars[middle].start_time) / 1_000);
    if (barTime === time) return bars[middle];
    if (barTime < time) low = middle + 1;
    else high = middle - 1;
  }
  return null;
}

/** The legend's reading of a bar, as FirstChartView's legend reads it: the change is the bar's own close less its open. */
export function legendQuote(bar: MarketBar): { change: number; changePercent: number; direction: 'positive' | 'negative' } {
  const open = Number(bar.open);
  const close = Number(bar.close);
  const change = close - open;
  return { change, changePercent: open > 0 ? (close / open - 1) * 100 : 0, direction: close >= open ? 'positive' : 'negative' };
}

/** The time (epoch seconds) of the bar under the crosshair, or null when the crosshair is off the bars. */
export function useCrosshairTime(adapter: TradingChartAdapter | null): number | null {
  const [time, setTime] = useState<number | null>(null);
  useEffect(() => {
    setTime(null);
    if (!adapter) return undefined;
    return adapter.onCrosshair((point) => setTime(point && typeof point.time === 'number' ? point.time : null));
  }, [adapter]);
  return time;
}
