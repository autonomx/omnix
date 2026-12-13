import { afterEach, describe, expect, it, vi } from 'vitest';
import { comparisonBars, convertedPrice } from './tradingChartPanelModel';
import { tradingApi } from './tradingApi';
import type { BarsResponse } from './tradingTypes';

describe('comparison bars', () => {
  afterEach(() => vi.restoreAllMocks());

  it('asks for the same clock-aligned buckets as the main chart', async () => {
    const bars = vi.spyOn(tradingApi, 'bars').mockResolvedValue({ bars: [], instrument: { instrument_id: 'equity:NASDAQ:AAPL' } } as unknown as BarsResponse);
    await comparisonBars('equity:NASDAQ:AAPL', '7m', 500, false);
    expect(bars).toHaveBeenCalledWith('equity:NASDAQ:AAPL', '7m', 500, undefined, { alignment: 'clock', extendedHours: false });
  });
});

describe('convertedPrice (FCV-7)', () => {
  it('keeps two decimals in the legend, as the price axis shows them, and finer prices to their precision', () => {
    expect(convertedPrice('52436.7', 1)).toBe((52436.7).toLocaleString(undefined, { minimumFractionDigits: 2 }));
    expect(convertedPrice(71190, 1)).toMatch(/71.190[.,]00$/);
    expect(convertedPrice('10', 1)).toMatch(/^10[.,]00$/);
    expect(convertedPrice('1.08345', 1)).toMatch(/^1[.,]0835$/);
    expect(convertedPrice('0.000123', 1)).toMatch(/^0[.,]000123$/);
    expect(convertedPrice('2', 0.5)).toMatch(/^1[.,]00$/);
    expect(convertedPrice('abc', 1)).toBe('—');
  });
});
