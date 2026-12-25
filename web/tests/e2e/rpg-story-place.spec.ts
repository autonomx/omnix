import AxeBuilder from '@axe-core/playwright';
import { expect, test, type Page } from '@playwright/test';
import { openRpg } from './support/rpgMocks';
import { log } from './support/rpgPlay';

/** The place the hero stands in, drawn behind the story in play. */
const PLACE = { place_id: 'square', style: '', scene: { ground: 'street', light: 'night', sky: 'snow', season: 'winter' } };

async function drawn(page: Page) {
  await expect.poll(() => page.evaluate(() => {
    const images = [...document.querySelectorAll<HTMLImageElement>('.rpg-story-place img')];
    return images.length > 0 && images.every((image) => image.complete && image.naturalWidth > 0);
  }), { timeout: 20_000 }).toBe(true);
}

for (const [width, height] of [[1440, 900], [360, 740]] as const) {
  test(`the place stands behind the story at ${width}px, out of the way of what it says`, async ({ page }) => {
    await page.setViewportSize({ width, height });
    await openRpg(page, { table: { genre: 'high_fantasy', art_style: '' }, session: { scene: PLACE }, storage: { 'omnix.appearance.mode': 'dark' } });
    await drawn(page);

    const place = page.locator('.rpg-story-place [data-scene]');
    expect(await place.evaluate((node) => !!node.closest('[aria-hidden="true"]')), 'a picture, not something to read').toBe(true);
    const overLog = await log(page).evaluate((node) => {
      const box = node.getBoundingClientRect();
      const top = document.elementFromPoint(box.left + box.width / 2, box.top + box.height / 2);
      return !!top && !top.closest('.rpg-story-place');
    });
    expect(overLog, 'the story takes the pointer').toBe(true);
    expect(await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth)).toBeLessThanOrEqual(0);
    expect((await new AxeBuilder({ page }).include('.rpg-workstation').disableRules(['heading-order']).analyze()).violations.map((one) => `${one.id}: ${one.nodes[0].html.slice(0, 200)}`)).toEqual([]);
  });
}

test('nothing moves in it under reduced motion', async ({ page }) => {
  await page.emulateMedia({ reducedMotion: 'reduce' });
  await openRpg(page, { session: { scene: PLACE } });
  await drawn(page);
  expect(await page.locator('.rpg-story-place').evaluate((node) =>
    node.getAnimations({ subtree: true }).filter((one) => one.playState === 'running').length)).toBe(0);
});
