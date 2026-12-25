import AxeBuilder from '@axe-core/playwright';
import { expect, test, type Page } from '@playwright/test';
import { enterWorld, openRpgTitle, SESSION_ID } from './support/rpgMocks';

/** Painting the scene behind the title (opening-screen.md, 2.6), with a painter that answers with the drawing it was sent. */
const CARD = {
  id: SESSION_ID, title: 'Glimmerdeep Pass', can_paint: true,
  scene: { ground: 'street', light: 'dusk', sky: 'rain', season: 'summer' } as const,
};
const KEY = 'place:pass|street|dusk|summer|';
const PAINTING = 'asset:painted';

type State = 'none' | 'queued' | 'painting' | 'ready' | 'failed';

/** The scene's picture on the server, kept between the requests of one test. */
async function withPainter(page: Page, model: Record<string, unknown> = {}) {
  const server = { state: 'none' as State, picture: '', guide: null as Buffer | null, imageServiceAsked: 0 };
  await openRpgTitle(page, { cards: [CARD] });
  await page.route((url) => url.pathname.startsWith('/api/image-generation/'), async (route) => {
    server.imageServiceAsked += 1;
    const request = route.request();
    if (request.url().includes('/references')) {
      server.guide = request.postDataBuffer();
      return route.fulfill({ json: { ok: true, asset: { id: 'asset:guide' } } });
    }
    return route.fulfill({ json: { ok: true, provider: 'flux_klein', enabled: true, loaded: false, downloaded: true, state: 'unloaded', models: [], ...model } });
  });
  await page.route((url) => url.pathname.endsWith('/picture'), async (route) => {
    const method = route.request().method();
    if (method === 'POST') server.state = 'painting';
    else if (method === 'DELETE') Object.assign(server, { state: 'none', picture: '' });
    else if (server.state === 'painting' && server.guide) Object.assign(server, { state: 'ready', picture: PAINTING });
    await route.fulfill({ json: { ok: true, key: KEY, state: method === 'POST' ? 'queued' : server.state, picture: server.picture, can_paint: true, reason: '' } });
  });
  await page.route((url) => decodeURIComponent(url.pathname).includes(PAINTING), (route) => (
    server.guide ? route.fulfill({ contentType: 'image/png', body: server.guide }) : route.fulfill({ status: 404 })));
  return server;
}

const button = (page: Page) => page.getByRole('button', { name: 'Picture', exact: true });
const panel = (page: Page) => page.getByRole('region', { name: 'Picture of this scene' });
const painted = (page: Page) => page.locator('.rpg-scene-painted img');

for (const [width, height] of [[1440, 900], [360, 740]] as const) {
  test(`the panel fits ${width} by ${height}, without a violation`, async ({ page }) => {
    await page.setViewportSize({ width, height });
    const server = await withPainter(page, { models: [{ provider: 'krea2', model: 'Krea 2 Turbo', loaded: true }] });
    await expect(button(page)).toBeInViewport({ ratio: 1 });
    expect(server.imageServiceAsked, 'an opening asks the image service nothing').toBe(0);
    await button(page).click();
    await expect(panel(page).getByRole('button', { name: 'Load and paint' })).toBeInViewport({ ratio: 1 });
    await expect(panel(page)).toBeInViewport({ ratio: 1 });
    const wide = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
    expect(wide, 'nothing scrolls sideways').toBeLessThanOrEqual(0);
    const found = await new AxeBuilder({ page }).include('[aria-label="Picture of this scene"]').analyze();
    expect(found.violations.map((one) => `${one.id}: ${one.nodes[0].html.slice(0, 200)}`)).toEqual([]);
  });
}

test('by the keyboard: a scene is painted from its drawing, seen in the story too, and taken away', async ({ page }) => {
  await page.emulateMedia({ reducedMotion: 'reduce' });
  const server = await withPainter(page);
  await button(page).focus();
  await page.keyboard.press('Enter');
  const paint = panel(page).getByRole('button', { name: 'Load and paint' });
  await expect(paint).toBeVisible();
  await paint.focus();
  await page.keyboard.press('Enter');
  await expect(painted(page)).toHaveCount(1, { timeout: 20_000 });
  expect(server.guide?.readUInt32BE(16), 'the guide is as wide as the painting').toBe(1344);
  expect(server.guide?.readUInt32BE(20)).toBe(768);
  await expect(panel(page).getByRole('button', { name: 'Paint again' })).toBeVisible();
  await page.keyboard.press('Escape');
  await expect(panel(page)).toHaveCount(0);
  await button(page).press('Enter');
  await panel(page).getByRole('button', { name: 'Remove picture' }).press('Enter');
  await expect(painted(page)).toHaveCount(0);
  await expect(panel(page).getByRole('button', { name: 'Load and paint' })).toBeVisible();
});

test('entering while a picture waits gives it up', async ({ page }) => {
  await withPainter(page);
  const removed: string[] = [];
  page.on('request', (request) => { if (request.method() === 'DELETE') removed.push(request.url()); });
  await page.route((url) => url.pathname.endsWith('/picture'), (route) => (route.request().method() === 'DELETE' ? route.fallback()
    : route.fulfill({ json: { ok: true, key: KEY, state: 'queued', picture: '', can_paint: true, reason: '' } })));
  await button(page).click();
  await expect(panel(page).getByText(/Waiting for its turn/)).toBeVisible();
  await enterWorld(page);
  await expect.poll(() => removed.length).toBe(1);
  expect(new URL(removed[0]).searchParams.get('waiting_only')).toBe('true');
});
