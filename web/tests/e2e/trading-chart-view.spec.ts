import { expect, test, type Locator, type Page } from '@playwright/test';
import { installTradingMocks } from './support/tradingMocks';

/*
 * FirstChartView's chart view on Omnix's chart (FCV-2, FCV-3, FCV-5): the chart pans itself, the legend follows the
 * crosshair, replay keeps the chart still, and a second chart follows the first's crosshair and date range.
 */

async function chartArea(page: Page, chart: Locator): Promise<{ x: number; y: number; width: number; height: number }> {
  const canvas = await chart.locator('.trading-chart-canvas').boundingBox();
  const header = await chart.locator('.trading-chart-header').boundingBox();
  if (!canvas) throw new Error('chart canvas not laid out');
  const top = Math.max(canvas.y, header ? header.y + header.height : canvas.y) + 20;
  // The main pane, left of the price scale and above the time axis and volume.
  return { x: canvas.x + 20, y: top, width: canvas.width - 140, height: Math.max(60, canvas.height * 0.45) };
}

async function moveOff(page: Page): Promise<void> {
  await page.mouse.move(2, 2);
}

async function drag(page: Page, from: { x: number; y: number }, dx: number, dy = 0): Promise<void> {
  await page.mouse.move(from.x, from.y);
  await page.mouse.down();
  await page.mouse.move(from.x + dx / 2, from.y + dy / 2, { steps: 6 });
  await page.mouse.move(from.x + dx, from.y + dy, { steps: 6 });
  await page.mouse.up();
}

test('the legend follows the crosshair and a drag pans the chart', async ({ page }) => {
  await installTradingMocks(page);
  await page.goto('/trading');
  const chart = page.locator('.trading-chart-panel').first();
  await expect(chart.locator('.trading-chart-ohlc')).toBeVisible();
  const area = await chartArea(page, chart);
  const legend = chart.locator('.trading-chart-ohlc');

  await moveOff(page);
  await expect(legend).toHaveAttribute('data-legend-time', 'latest');
  await page.mouse.move(area.x + area.width * 0.5, area.y + area.height * 0.5);
  await expect(legend).not.toHaveAttribute('data-legend-time', 'latest');
  await moveOff(page);
  await expect(legend).toHaveAttribute('data-legend-time', 'latest');

  const canvas = chart.locator('.trading-chart-canvas');
  const before = await canvas.screenshot();
  await drag(page, { x: area.x + area.width * 0.6, y: area.y + area.height * 0.5 }, 220, 30);
  await moveOff(page);
  await expect.poll(async () => Buffer.compare(before, await canvas.screenshot())).not.toBe(0);
  await expect(canvas).not.toHaveClass(/is-grabbing/);
});

test('replay keeps the chart from panning', async ({ page }) => {
  await installTradingMocks(page);
  await page.goto('/trading');
  const chart = page.locator('.trading-chart-panel').first();
  await expect(chart.locator('.trading-chart-ohlc')).toBeVisible();
  await page.getByRole('button', { name: 'Replay', exact: true }).click();
  await expect(page.getByRole('button', { name: 'Exit replay mode' })).toBeVisible();
  const area = await chartArea(page, chart);
  await page.mouse.move(area.x + area.width * 0.5, area.y + area.height * 0.5);
  await page.mouse.down();
  // A press in replay picks a bar; it never closes the hand to pan.
  await expect(chart.locator('.trading-chart-canvas')).not.toHaveClass(/is-grabbing/);
  await page.mouse.up();
});

test('a second chart follows the first chart\'s crosshair and date range', async ({ page }) => {
  await installTradingMocks(page);
  await page.goto('/trading');
  await page.getByRole('button', { name: 'Open chart layout menu' }).click();
  const layoutMenu = page.getByRole('menu', { name: 'Chart layouts' });
  const dateRange = layoutMenu.getByRole('switch', { name: 'Sync Date range' });
  if ((await dateRange.getAttribute('aria-checked')) !== 'true') await dateRange.click();
  await expect(dateRange).toHaveAttribute('aria-checked', 'true');
  await expect(layoutMenu.getByRole('switch', { name: 'Sync Crosshair' })).toHaveAttribute('aria-checked', 'true');
  await layoutMenu.getByRole('menuitemradio', { name: /2 charts · Columns/ }).click();
  await expect(page.locator('.trading-chart-grid-cell')).toHaveCount(2);
  await page.keyboard.press('Escape');

  const first = page.locator('.trading-chart-panel').nth(0);
  const second = page.locator('.trading-chart-panel').nth(1);
  await expect(second.locator('.trading-chart-ohlc')).toBeVisible();
  const area = await chartArea(page, first);

  // The crosshair on the first chart puts the second chart's legend on the same bar.
  await page.mouse.move(area.x + area.width * 0.5, area.y + area.height * 0.5);
  const hovered = first.locator('.trading-chart-ohlc');
  const followed = second.locator('.trading-chart-ohlc');
  await expect.poll(async () => {
    const time = await hovered.getAttribute('data-legend-time');
    const other = await followed.getAttribute('data-legend-time');
    return time !== 'latest' && time === other ? 'same bar' : `${time} / ${other}`;
  }).toBe('same bar');

  // Panning the first chart moves the second one's dates.
  await moveOff(page);
  const secondCanvas = second.locator('.trading-chart-canvas');
  const before = await secondCanvas.screenshot();
  await drag(page, { x: area.x + area.width * 0.6, y: area.y + area.height * 0.5 }, 200);
  await moveOff(page);
  await expect.poll(async () => Buffer.compare(before, await secondCanvas.screenshot())).not.toBe(0);
});

test('two clicks place a trend line, and the selected drawing gets the floating bar (FCV-5)', async ({ page }) => {
  await installTradingMocks(page);
  await page.goto('/trading');
  const chart = page.locator('.trading-chart-panel').first();
  await expect(chart.locator('.trading-chart-ohlc')).toBeVisible();
  const area = await chartArea(page, chart);
  const from = { x: area.x + area.width * 0.3, y: area.y + area.height * 0.7 };
  const to = { x: area.x + area.width * 0.6, y: area.y + area.height * 0.3 };

  await page.getByRole('button', { name: 'Trend line · two clicks' }).click();
  await page.mouse.click(from.x, from.y);
  await page.mouse.move(to.x, to.y, { steps: 4 });
  await page.mouse.click(to.x, to.y);
  const line = chart.locator('.trading-drawing-overlay g[data-drawing-id]');
  await expect(line).toHaveCount(1);
  // Not the zero-length line a press-and-release used to leave.
  const bounds = await line.boundingBox();
  expect(bounds && bounds.width).toBeGreaterThan(100);

  await page.mouse.click((from.x + to.x) / 2, (from.y + to.y) / 2);
  const bar = chart.getByRole('toolbar', { name: 'Selected drawing' });
  await expect(bar).toBeVisible();
  await bar.getByRole('button', { name: 'Set drawing color #f23645' }).click();
  await expect(bar.getByRole('button', { name: 'Set drawing color #f23645' })).toHaveAttribute('aria-pressed', 'true');
  await bar.getByRole('button', { name: 'Deselect drawing' }).click();
  await expect(bar).toHaveCount(0);
});
