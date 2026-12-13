import { mkdirSync, readdirSync, writeFileSync, existsSync } from 'node:fs';
import { join, resolve } from 'node:path';
import { test, type Page } from '@playwright/test';
import { chartParts, referenceApps, selectTool, type DrawingTool, type ReferenceApp } from './apps';

/*
 * FCV-0: the same gestures on FirstChartView and on Omnix, over the same fixture market. Each step saves a
 * screenshot per app and, for drawings, what the app stored; `report.html` sets them side by side. This records
 * how the two differ; later work packages turn the FirstChartView side into the standard Omnix is held to.
 *
 *   npx playwright test -c playwright.fcv.config.ts
 */

const OUT = resolve(process.cwd(), 'test-results/fcv-reference');
const records: Record<string, Record<string, unknown>> = {};

async function snap(page: Page, app: ReferenceApp, step: string, scope: 'page' | 'chart' = 'chart'): Promise<void> {
  const dir = join(OUT, step);
  mkdirSync(dir, { recursive: true });
  const path = join(dir, `${app.name}.png`);
  if (scope === 'page') await page.screenshot({ path, animations: 'disabled', caret: 'hide' });
  else await chartParts(page).chart.screenshot({ path, animations: 'disabled', caret: 'hide' });
}

function remember(step: string, app: ReferenceApp, value: unknown): void {
  records[step] ??= {};
  records[step][app.name] = value;
}

/** A point in the main pane, as fractions of its width and height. */
async function at(page: Page, x: number, y: number): Promise<{ x: number; y: number }> {
  const box = await chartParts(page).pane.boundingBox();
  if (!box) throw new Error('chart pane not laid out');
  return { x: box.x + box.width * x, y: box.y + box.height * y };
}

async function clickAt(page: Page, x: number, y: number): Promise<void> {
  const point = await at(page, x, y);
  await page.mouse.move(point.x, point.y, { steps: 4 });
  await page.mouse.down();
  await page.mouse.up();
  await page.waitForTimeout(150);
}

async function dragBetween(page: Page, from: [number, number], to: [number, number]): Promise<void> {
  const start = await at(page, ...from);
  const end = await at(page, ...to);
  await page.mouse.move(start.x, start.y, { steps: 4 });
  await page.mouse.down();
  await page.mouse.move(end.x, end.y, { steps: 12 });
  await page.mouse.up();
  await page.waitForTimeout(250);
}

const POINTS: Record<DrawingTool, [number, number][]> = {
  trend: [[0.3, 0.62], [0.62, 0.36]],
  horizontal: [[0.5, 0.45]],
  fib: [[0.35, 0.7], [0.65, 0.3]],
  rectangle: [[0.38, 0.35], [0.58, 0.6]],
};

for (const app of referenceApps) {
  test.describe(app.name, () => {
    test('chart view: load, crosshair, zoom, pan, scales', async ({ page }) => {
      await app.open(page);
      await snap(page, app, '01-initial', 'page');

      const hover = await at(page, 0.6, 0.45);
      await page.mouse.move(hover.x, hover.y, { steps: 6 });
      await page.waitForTimeout(200);
      await snap(page, app, '02-crosshair', 'page');

      const centre = await at(page, 0.5, 0.5);
      await page.mouse.move(centre.x, centre.y);
      for (let turn = 0; turn < 3; turn += 1) {
        await page.mouse.wheel(0, -300);
        await page.waitForTimeout(120);
      }
      await snap(page, app, '03-wheel-zoom-in');

      await dragBetween(page, [0.6, 0.5], [0.3, 0.5]);
      await snap(page, app, '04-pan-left');

      const axis = await chartParts(page).priceAxis.boundingBox();
      if (axis) {
        await page.mouse.move(axis.x + axis.width / 2, axis.y + axis.height * 0.35);
        await page.mouse.down();
        await page.mouse.move(axis.x + axis.width / 2, axis.y + axis.height * 0.6, { steps: 10 });
        await page.mouse.up();
        await page.waitForTimeout(250);
        await snap(page, app, '05-price-axis-drag');
        await page.mouse.dblclick(axis.x + axis.width / 2, axis.y + axis.height * 0.5);
        await page.waitForTimeout(250);
        await snap(page, app, '06-price-axis-double-click');
      }

      const time = await chartParts(page).timeAxis.boundingBox();
      if (time) {
        await page.mouse.move(time.x + time.width * 0.5, time.y + time.height / 2);
        await page.mouse.down();
        await page.mouse.move(time.x + time.width * 0.3, time.y + time.height / 2, { steps: 10 });
        await page.mouse.up();
        await page.waitForTimeout(250);
        await snap(page, app, '07-time-axis-drag');
      }

      await clickAt(page, 0.5, 0.5);
      const menuAt = await at(page, 0.5, 0.5);
      await page.mouse.click(menuAt.x, menuAt.y, { button: 'right' });
      await page.waitForTimeout(300);
      await snap(page, app, '08-context-menu', 'page');
      await page.keyboard.press('Escape');
    });

    test('indicators: SMA and RSI, their legends and panes', async ({ page }) => {
      await app.open(page);
      await app.addIndicators(page);
      await page.mouse.move(2, 2);
      await snap(page, app, '09-indicators-a-added', 'page');
      const hover = await at(page, 0.55, 0.45);
      await page.mouse.move(hover.x, hover.y, { steps: 6 });
      await page.waitForTimeout(250);
      await snap(page, app, '09-indicators-b-crosshair', 'page');
    });

    for (const tool of ['trend', 'horizontal', 'fib', 'rectangle'] as DrawingTool[]) {
      test(`drawing: ${tool} by clicks, select, drag a handle, delete`, async ({ page }) => {
        await app.open(page);
        await selectTool(page, app, tool);
        await snap(page, app, `10-${tool}-a-tool-selected`, 'page');
        const points = POINTS[tool];
        for (const [x, y] of points) await clickAt(page, x, y);
        await page.waitForTimeout(400);
        await snap(page, app, `10-${tool}-b-placed`);
        remember(`10-${tool}-b-placed`, app, await app.drawings(page));

        await page.keyboard.press('Escape');
        const [x0, y0] = points[0];
        const [x1, y1] = points.at(-1)!;
        const grab: [number, number] = points.length === 1 ? [0.75, y0] : [(x0 + x1) / 2, (y0 + y1) / 2];
        if (tool === 'rectangle') grab[0] = x0;
        await clickAt(page, ...grab);
        await snap(page, app, `10-${tool}-c-selected`);

        const handle: [number, number] = points.length === 1 ? [0.75, y0] : [x1, y1];
        await dragBetween(page, handle, [handle[0] + 0.08, handle[1] - 0.08]);
        await snap(page, app, `10-${tool}-d-handle-dragged`);
        await page.waitForTimeout(400);
        remember(`10-${tool}-d-handle-dragged`, app, await app.drawings(page));

        await page.keyboard.press('Delete');
        await page.waitForTimeout(300);
        await snap(page, app, `10-${tool}-e-deleted`);
      });
    }

    test('drawing: trend line by press, drag, release', async ({ page }) => {
      await app.open(page);
      await selectTool(page, app, 'trend');
      await dragBetween(page, [0.3, 0.62], [0.62, 0.36]);
      await page.waitForTimeout(400);
      await snap(page, app, '11-trend-drag-placed');
      remember('11-trend-drag-placed', app, await app.drawings(page));
    });
  });
}

test.afterAll(() => {
  mkdirSync(OUT, { recursive: true });
  writeFileSync(join(OUT, 'records.json'), JSON.stringify(records, null, 2));
  const steps = existsSync(OUT) ? readdirSync(OUT, { withFileTypes: true }).filter((entry) => entry.isDirectory()).map((entry) => entry.name).sort() : [];
  const rows = steps.map((step) => {
    const cells = referenceApps.map((app) => {
      const file = `${step}/${app.name}.png`;
      return existsSync(join(OUT, file)) ? `<td><img src="${file}" loading="lazy"></td>` : '<td class="missing">not recorded</td>';
    }).join('');
    const record = records[step] ? `<tr><td colspan="2"><pre>${escapeHtml(JSON.stringify(records[step], null, 1))}</pre></td></tr>` : '';
    return `<tr><th colspan="2">${step}</th></tr><tr>${cells}</tr>${record}`;
  }).join('\n');
  writeFileSync(join(OUT, 'report.html'), `<!doctype html><meta charset="utf-8"><title>FCV reference</title>
<style>body{font:13px system-ui;margin:16px}table{border-collapse:collapse;width:100%}th{text-align:left;padding:14px 4px 4px;font-size:15px}
td{vertical-align:top;width:50%;padding:4px;border:1px solid #ddd}img{width:100%}pre{max-height:240px;overflow:auto;font-size:11px}.missing{color:#a00}</style>
<table><tr><th>FirstChartView</th><th>Omnix</th></tr>${rows}</table>`);
});

function escapeHtml(text: string): string {
  return text.replace(/[&<>]/g, (char) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;' })[char] ?? char);
}
