import AxeBuilder from '@axe-core/playwright';
import { expect, test, type Page } from '@playwright/test';
import { openRpg } from './support/rpgMocks';
import { composer, log, OMNIX, panelButton, pixelsApart, SEEN, workspace } from './support/rpgPlay';

/** The play screen's table themes in a real browser (play-screen-look.md, sections 6 and 8). */

const GENRES = ['fantasy', 'medieval', 'cyberpunk', 'space', 'modern', 'horror'] as const;
const look = (genre: string) => ({ genre, art_style: '' });

function kitsFetched(page: Page): Set<string> {
  const kits = new Set<string>();
  page.on('request', (request) => {
    const url = new URL(request.url());
    const kit = /themes\/assets\/([a-z]+)\//.exec(url.pathname);
    // The title screen's own lettering is the fantasy kit's heading font, on every table.
    if (/fantasy\/heading\.woff2$/.test(url.pathname)) return;
    // The dev server sends each file's address as a small module; the file itself is the request without `import`.
    if (kit && !url.searchParams.has('import')) kits.add(kit[1]);
  });
  return kits;
}

async function seriousFindings(page: Page): Promise<string[]> {
  const results = await new AxeBuilder({ page }).include('.rpg-workstation').withTags(['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa']).analyze();
  return results.violations.filter((found) => found.impact === 'critical' || found.impact === 'serious')
    .flatMap((found) => found.nodes.map((node) => `${found.id}: ${node.target.join(' ')} ${node.any[0]?.message ?? ''}`));
}

/**
 * Axe cannot judge text over a gradient or a picture and passes it unread. So each surface is laid flat in the colour
 * the theme fills it with (the gradient's ends and the texture are the unit tests' contrast check), and text is read
 * against that.
 */
async function flatten(page: Page): Promise<void> {
  await page.addStyleTag({ content: `
    [data-own-theme], [data-own-theme] * { background-image: none !important; text-shadow: none !important; }
    [data-own-theme] :is(.rpg-card, .rpg-panel, .rpg-story-card, .rpg-play-panel, .rpg-item-panel) { background-color: var(--rpg-surface) !important; }
    [data-own-theme] :is(.rpg-unified-header, .rpg-panel-rail, .rpg-play-bar) { background-color: var(--rpg-frame-fill) !important; }
  ` });
}

async function shot(page: Page): Promise<Buffer> {
  await page.evaluate(() => document.fonts.ready);
  await page.mouse.move(5, 5);
  await page.waitForTimeout(900);
  // Inside the rounded corners: the app's own background shows past them.
  const box = (await workspace(page).boundingBox())!;
  const clip = { x: box.x + 16, y: box.y + 16, width: box.width - 32, height: box.height - 32 };
  return page.screenshot({ animations: 'disabled', caret: 'hide', clip });
}

for (const genre of GENRES) {
  test(`${genre}: readable in every panel and tab, and only its own kit fetched`, async ({ page }) => {
    test.setTimeout(120_000);
    const kits = kitsFetched(page);
    await page.setViewportSize({ width: 1600, height: 950 });
    await page.emulateMedia({ reducedMotion: 'reduce' });
    await openRpg(page, { table: look(genre), storage: SEEN, tellings: true });
    await expect(workspace(page)).toHaveAttribute('data-rpg-theme', genre);
    await expect(page.getByRole('group', { name: 'Tellings of this turn' })).toBeVisible();
    await flatten(page);
    const found: Record<string, string[]> = {};
    for (const name of ['World', 'Inventory', 'Character', 'Journal', 'Game master', 'Voices', 'Settings']) {
      if (await panelButton(page, name).getAttribute('aria-expanded') !== 'true') await panelButton(page, name).click();
      const tabs = page.locator('#rpg-play-panel .rpg-tabs button, #rpg-play-panel [role="tab"]');
      for (let tab = 0; tab < Math.max(1, await tabs.count()); tab += 1) {
        if (await tabs.count()) await tabs.nth(tab).click();
        const findings = await seriousFindings(page);
        if (findings.length) found[`${name} ${tab}`] = findings;
      }
    }
    await page.getByRole('button', { name: 'More', exact: true }).click();
    await page.getByRole('button', { name: 'Prompts', exact: true }).click();
    const prompts = page.getByRole('region', { name: 'Prompts' }).first();
    await prompts.getByText('Turn at revision 2').click();
    await prompts.getByText('narration accepted').click();
    await expect(prompts.getByText('The wind drops.')).toBeVisible();
    const inPrompts = await seriousFindings(page);
    if (inPrompts.length) found.Prompts = inPrompts;
    expect(found).toEqual({});
    expect([...kits]).toEqual([genre]);
  });

  test(`${genre} is drawn the same under a dark and a light app`, async ({ page, browser }) => {
    test.setTimeout(60_000);
    await page.setViewportSize({ width: 1600, height: 950 });
    await openRpg(page, { table: look(genre), storage: { ...SEEN, 'omnix.appearance.mode': 'dark' } });
    const dark = await shot(page);
    const context = await browser.newContext({ baseURL: new URL(page.url()).origin, viewport: { width: 1600, height: 950 } });
    const light = await context.newPage();
    await openRpg(light, { table: look(genre), storage: { ...SEEN, 'omnix.appearance.mode': 'light' } });
    const apart = await pixelsApart(light, await shot(light), dark);
    await context.close();
    expect(apart, 'a few hairlines at most').toBeLessThan(20);
  });
}

test("a world no theme claims keeps the app's look, and no kit is fetched", async ({ page }) => {
  const kits = kitsFetched(page);
  await openRpg(page, { table: { genre: 'a_kind_of_its_own', art_style: 'a style of its own' } });
  await expect(workspace(page)).toHaveAttribute('data-rpg-theme', 'omnix');
  expect([...kits]).toEqual([]);
});

test('the notice is shown once, and keeping the look ends it', async ({ page }) => {
  await openRpg(page, { table: look('fantasy') });
  const notice = page.getByText('This world has its own look: Fantasy.');
  await expect(notice).toBeVisible();
  await page.getByRole('button', { name: 'Keep it' }).press('Enter');
  await expect(page.getByRole('button', { name: 'Campaign Menu' })).toBeFocused();
  await expect(notice).toHaveCount(0);
  await page.reload();
  await log(page).waitFor();
  await expect(workspace(page)).toHaveAttribute('data-rpg-theme', 'fantasy');
  await expect(notice).toHaveCount(0);
});

test("the notice gives the app's look back", async ({ page }) => {
  await openRpg(page, { table: look('fantasy') });
  await page.getByRole('button', { name: 'Use my app’s look' }).click();
  await expect(workspace(page)).toHaveAttribute('data-rpg-theme', 'omnix');
  await expect(page.getByText(/This world has its own look/)).toHaveCount(0);
});

test('the More menu opens the theme row, and a pick by keys is kept for every campaign', async ({ page }) => {
  await page.setViewportSize({ width: 1600, height: 900 });
  await openRpg(page, { table: look('fantasy'), storage: SEEN });
  await page.getByRole('button', { name: 'More', exact: true }).click();
  await page.getByRole('button', { name: 'Table theme', exact: true }).click();
  const row = page.getByRole('group', { name: 'Table theme' });
  const follow = row.getByRole('radio', { name: /Follow the world/ });
  await expect(follow).toBeChecked();
  await follow.focus();
  await page.keyboard.press('ArrowDown');
  await expect(row.getByRole('radio', { name: /^Fantasy/ })).toBeChecked();
  await page.keyboard.press('ArrowDown');
  await expect(workspace(page)).toHaveAttribute('data-rpg-theme', 'medieval');
  await page.reload();
  await log(page).waitFor();
  await expect(workspace(page)).toHaveAttribute('data-rpg-theme', 'medieval');
});

test('Settings has the same row, apart from the app\'s own appearance', async ({ page }) => {
  await openRpg(page, { table: look('fantasy'), storage: OMNIX });
  await page.goto('/settings');
  await page.getByRole('button', { name: /Appearance/ }).first().click();
  await page.getByRole('tab', { name: 'RPG table theme' }).click();
  await page.evaluate(() => {
    document.startViewTransition = () => { throw new Error('the Settings page has nothing to crossfade'); };
  });
  await page.getByRole('group', { name: 'Table theme' }).getByText('Space', { exact: true }).click();
  await expect(page.getByRole('radio', { name: /Space/ })).toBeChecked();
  await page.goto('/rpg');
  await log(page).waitFor();
  await expect(workspace(page)).toHaveAttribute('data-rpg-theme', 'space');
});

for (const genre of ['fantasy', 'space'] as const) {
  test(`${genre} gives up its materials under Windows high contrast`, async ({ page }) => {
    await page.setViewportSize({ width: 1600, height: 900 });
    await page.emulateMedia({ forcedColors: 'active' });
    await openRpg(page, { table: look(genre), storage: SEEN });
    const drawn = await workspace(page).evaluate((root) => {
      const art = [root, ...root.querySelectorAll('*')].filter((element) => {
        const style = getComputedStyle(element);
        return /themes\/assets/.test(style.backgroundImage) || style.borderImageSource !== 'none';
      });
      const edgeless = [...root.querySelectorAll('.rpg-card, .rpg-story-card, .rpg-play-panel')]
        .filter((element) => Number.parseFloat(getComputedStyle(element).borderTopWidth) < 1);
      return { art: art.map((element) => element.className), edgeless: edgeless.map((element) => element.className) };
    });
    expect(drawn).toEqual({ art: [], edgeless: [] });
    await composer(page).focus();
    await page.keyboard.press('Tab');
    expect(await page.evaluate(() => getComputedStyle(document.activeElement!).outlineStyle)).toBe('solid');
    const [ink, behind] = await panelButton(page, 'Journal').locator('.rpg-panel-icon').evaluate((node) => [
      getComputedStyle(node).backgroundColor, getComputedStyle(node.closest('button')!).backgroundColor]);
    expect(ink).not.toBe(behind);
  });
}

test("on a phone the story's frame holds all of it, and its material is drawn", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await openRpg(page, { table: look('fantasy'), storage: SEEN });
  const card = page.locator('.rpg-story-card');
  await expect(card).toHaveCSS('background-image', /material.*\.webp/);
  const past = await card.evaluate((node) => Math.max(...[...node.querySelectorAll('button')].filter((button) => button.offsetParent)
    .map((button) => button.getBoundingClientRect().bottom)) - node.getBoundingClientRect().bottom);
  expect(past).toBeLessThanOrEqual(0);
});
