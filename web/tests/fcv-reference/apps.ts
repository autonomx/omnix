import { expect, type Locator, type Page } from '@playwright/test';
import { binding, installTradingMocks, instrument, workspacePayload, fulfill } from '../e2e/support/tradingMocks';
import { binanceKlines, fixtureBars, fixtureQuote, FIXTURE_NOW, intervalMinutes } from './fixture';

/*
 * One adapter per app for the FirstChartView reference runs (FCV-0). Each opens its app on the fixture market,
 * names its toolbar and its tools, and reads back the drawings it holds, so one gesture script drives both.
 */

export type DrawingTool = 'trend' | 'horizontal' | 'fib' | 'rectangle';

export type ReferenceApp = {
  name: 'firstchartview' | 'omnix';
  baseURL: string;
  open(page: Page): Promise<void>;
  drawingToolbar(page: Page): Locator;
  toolName: Record<DrawingTool, string>;
  drawings(page: Page): Promise<unknown[]>;
  /** Adds SMA and RSI through the app's own indicator menu. */
  addIndicators(page: Page): Promise<void>;
};

export const VIEWPORT = { width: 1512, height: 827 };

/** The first lightweight-charts chart on the page: its main pane, price axis and time axis. */
export function chartParts(page: Page) {
  const chart = page.locator('.tv-lightweight-charts').first();
  return {
    chart,
    pane: chart.locator('table tr').first().locator('td').nth(1),
    priceAxis: chart.locator('table tr').first().locator('td').nth(2),
    timeAxis: chart.locator('table tr').last(),
  };
}

const fcvBaseURL = process.env.FCV_REFERENCE_URL ?? 'http://127.0.0.1:3417';
const omnixBaseURL = `http://127.0.0.1:${process.env.OMNIX_E2E22_WEB_PORT || '5173'}`;

const SYMBOL_SCALE: Record<string, number> = { BTCUSDT: 1, ETHUSDT: 0.0305, SOLUSDT: 0.0012 };

export const firstChartView: ReferenceApp = {
  name: 'firstchartview',
  baseURL: fcvBaseURL,
  async open(page) {
    await page.clock.setFixedTime(FIXTURE_NOW);
    // Registered first, so it answers last: any outside request the fixture doesn't serve is refused.
    await page.route(/^https?:\/\/(?!127\.0\.0\.1|localhost)/, async (route) => {
      if (process.env.FCV_REFERENCE_DEBUG) console.log(`[fcv refused] ${route.request().method()} ${route.request().url()}`);
      await route.abort();
    });
    await page.route('https://data-api.binance.vision/api/v3/klines**', async (route) => {
      const url = new URL(route.request().url());
      const scale = SYMBOL_SCALE[url.searchParams.get('symbol') ?? 'BTCUSDT'] ?? 1;
      const rows = binanceKlines(url).map((row) => row.map((cell, index) => (index >= 1 && index <= 4 ? String(Number(cell) * scale) : cell)));
      await fulfill(route, rows);
    });
    await page.route(`${fcvBaseURL}/api/market**`, async (route) => {
      await fulfill(route, {
        quotes: [['BTCUSD', 1], ['ETHUSD', 0.0305], ['SOLUSD', 0.0012]].map(([symbol, scale]) => {
          const quote = fixtureQuote(symbol as string);
          const factor = scale as number;
          return { ...quote, price: quote.price * factor, open: quote.open * factor, high: quote.high * factor, low: quote.low * factor, bid: quote.bid * factor, ask: quote.ask * factor };
        }),
      });
    });
    // Live streams stay silent: the fixture is the whole market.
    await page.routeWebSocket(/binance|delta\.exchange|kraken/, () => {});
    await page.setViewportSize(VIEWPORT);
    await page.goto(`${fcvBaseURL}/chart`);
    await expect(page.locator('.tv-lightweight-charts').first()).toBeVisible({ timeout: 30_000 });
    await page.waitForTimeout(2_000);
  },
  async addIndicators(page) {
    await page.getByRole('button', { name: /^Indicators/ }).first().click();
    const dialog = page.locator('.indicator-dialog');
    await expect(dialog).toBeVisible();
    for (const name of ['Simple Moving Average', 'Relative Strength Index']) await dialog.getByRole('button', { name }).first().click();
    await page.keyboard.press('Escape');
    await page.waitForTimeout(800);
  },
  drawingToolbar: (page) => page.locator('.drawing-toolbar'),
  toolName: { trend: 'Trend line', horizontal: 'Horizontal line', fib: 'Fibonacci retracement', rectangle: 'Rectangle' },
  async drawings(page) {
    return page.evaluate(() => {
      const raw = window.localStorage.getItem('firstchartview-drawings-v1:guest');
      if (!raw) return [];
      const parsed = JSON.parse(raw) as unknown;
      return Array.isArray(parsed) ? parsed : Object.values(parsed as Record<string, unknown>).flat();
    });
  },
};

const omnixDrawings = new WeakMap<Page, Map<string, unknown[]>>();

export const omnix: ReferenceApp = {
  name: 'omnix',
  baseURL: omnixBaseURL,
  async open(page) {
    await page.clock.setFixedTime(FIXTURE_NOW);
    await page.addInitScript(() => window.localStorage.setItem('omnix.appearance.mode', 'light'));
    await installTradingMocks(page);
    const saved = new Map<string, unknown[]>();
    omnixDrawings.set(page, saved);
    // Registered after the shared mocks, so these answer first and fall back to them otherwise.
    await page.route('**/api/trading/**', async (route) => {
      const request = route.request();
      const url = new URL(request.url());
      if (url.pathname === '/api/trading/bars') {
        const interval = url.searchParams.get('interval') ?? '15m';
        const stepMs = intervalMinutes(interval) * 60_000;
        const bars = fixtureBars(interval).map((bar, index) => ({
          instrument_id: instrument.instrument_id,
          interval,
          start_time: new Date(bar.time).toISOString(),
          end_time: new Date(bar.time + stepMs).toISOString(),
          open: String(bar.open), high: String(bar.high), low: String(bar.low), close: String(bar.close), volume: String(bar.volume),
          is_final: bar.time + stepMs <= FIXTURE_NOW,
          adjustment_mode: 'raw', session: '24x7', provider: 'binance',
          provider_event_id: String(index), provider_sequence: index, ingestion_revision: 1,
          received_at: new Date(FIXTURE_NOW).toISOString(),
        }));
        await fulfill(route, {
          instrument, binding,
          provenance: {
            instrument_id: instrument.instrument_id, requested_binding: binding.binding_id, resolved_binding: binding.binding_id,
            fallback_reason: null, dataset_fingerprint: 'fcv-reference-v1', freshness_mode: 'polled',
            as_of: bars.at(-1)?.end_time, received_at: new Date(FIXTURE_NOW).toISOString(), delay_seconds: 0, cached: false, history_complete: true,
          },
          interval,
          bars,
        });
        return;
      }
      if (url.pathname === '/api/trading/workspaces' && request.method() === 'GET') {
        const payload = workspacePayload();
        payload.charts[0].interval = '15m';
        payload.charts[0].indicators = [];
        await fulfill(route, { records: [{ record_id: 'main', record_type: 'workspace', revision: 1, payload, status: 'active' }] });
        return;
      }
      if (url.pathname.startsWith('/api/trading/drawings') && ['POST', 'PUT'].includes(request.method())) {
        const input = request.postDataJSON() as { record_id?: string; payload?: { drawings?: unknown[] } };
        saved.set(input.record_id ?? url.pathname, input.payload?.drawings ?? []);
      }
      await route.fallback();
    });
    await page.setViewportSize(VIEWPORT);
    await page.goto(`${omnixBaseURL}/trading`);
    await expect(page.locator('.trading-chart-panel').first()).toBeVisible({ timeout: 30_000 });
    await expect(page.locator('.tv-lightweight-charts').first()).toBeVisible();
    await page.waitForTimeout(2_000);
  },
  async addIndicators(page) {
    // The picker closes on each pick.
    for (const name of ['SMA', 'RSI']) {
      const technical = page.getByRole('group', { name: 'Technical indicators' });
      if (!(await technical.isVisible())) await page.locator('.trading-indicator-manager').getByRole('button', { name: 'Indicators' }).click();
      await technical.getByRole('button', { name: new RegExp(`^${name} \\d+$`) }).click({ timeout: 5_000 });
    }
    if (await page.getByRole('group', { name: 'Technical indicators' }).isVisible()) await page.keyboard.press('Escape');
    await page.waitForTimeout(800);
  },
  drawingToolbar: (page) => page.getByRole('toolbar', { name: 'Chart drawing tools' }).or(page.locator('[aria-label="Chart drawing tools"]')).first(),
  toolName: { trend: 'Trend line', horizontal: 'Horizontal line', fib: 'Fib retracement', rectangle: 'Rectangle' },
  async drawings(page) {
    return [...(omnixDrawings.get(page)?.values() ?? [])].flat();
  },
};

export const referenceApps: ReferenceApp[] = [firstChartView, omnix];

/** Opens each of the toolbar's flyouts in turn until one holds the tool, and picks it. */
export async function selectTool(page: Page, app: ReferenceApp, tool: DrawingTool): Promise<void> {
  const name = app.toolName[tool];
  const toolbar = app.drawingToolbar(page);
  const openers = toolbar.locator('[aria-haspopup="menu"]').filter({ visible: true });
  const count = await openers.count();
  for (let index = 0; index < count; index += 1) {
    await openers.nth(index).click({ timeout: 5_000 });
    const item = page.locator(`[role="menu"] [aria-label="${name}"], [role="menuitem"][aria-label="${name}"]`).first();
    if (await item.isVisible().catch(() => false)) {
      await item.click();
      return;
    }
    await page.keyboard.press('Escape');
  }
  throw new Error(`${app.name}: no toolbar flyout holds "${name}"`);
}
