import AxeBuilder from '@axe-core/playwright';
import { expect, test, type Page } from '@playwright/test';
import { enterWorld, openRpgTitle, SESSION_ID, type RpgTitleCard } from './support/rpgMocks';

/** The title screen (opening-screen.md, sections 1 and 2.1): its layout, the keyboard, reduced motion and access. */
const card = (id: string, title: string, scene: Partial<RpgTitleCard['scene']>, more: Partial<RpgTitleCard> = {}) => ({
  id, title, place: title, scene: { ground: 'street', light: 'day', sky: 'clear', season: 'summer', ...scene }, ...more,
});
const CARDS = [
  card(SESSION_ID, 'Glimmerdeep Pass', { light: 'dusk', sky: 'rain' }),
  card('rpg:two', 'City of Borrowed Minds', { ground: 'street', light: 'night' }, { style: 'cyber' }),
  card('rpg:three', 'The Emerald Oath', { ground: 'forest', light: 'dawn', season: 'late_autumn' }),
  card('rpg:four', 'Snow on the Market Road', { light: 'night', sky: 'snow', season: 'winter' }),
  card('rpg:five', 'A campaign with a long name that has to fit on a card', { light: 'day' }),
];

const title = (page: Page) => page.getByRole('region', { name: 'Omnix RPG title screen' });
const enter = (page: Page) => page.getByRole('button', { name: 'Enter the world' });

async function sceneSettled(page: Page) {
  await expect.poll(() => page.evaluate(() => {
    const images = [...document.querySelectorAll<HTMLImageElement>('[data-scene] img')];
    return images.length > 0 && images.every((image) => image.complete && image.naturalWidth > 0);
  }), { timeout: 20_000 }).toBe(true);
}

for (const [width, height] of [[1440, 900], [1024, 700], [360, 740]] as const) {
  test(`the title screen fits ${width} by ${height}`, async ({ page }) => {
    await page.setViewportSize({ width, height });
    await openRpgTitle(page, { cards: CARDS });
    await sceneSettled(page);
    await expect(title(page).getByText(/you shared bread with Tobin/)).toBeVisible();
    await expect(enter(page)).toBeInViewport({ ratio: 1 });
    for (const name of ['Settings', 'Worlds']) await expect(title(page).getByRole('button', { name })).toBeInViewport({ ratio: 1 });
    const wide = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
    expect(wide, 'nothing scrolls sideways').toBeLessThanOrEqual(0);
  });
}

test('the keyboard lands on Enter the world and reaches every campaign', async ({ page }) => {
  await openRpgTitle(page, { cards: CARDS });
  await expect(enter(page)).toBeFocused();
  const other = title(page).getByRole('button', { name: /The Emerald Oath/ });
  await other.focus();
  await page.keyboard.press('Enter');
  await expect(title(page).getByRole('heading', { name: 'The Emerald Oath' })).toBeVisible();
  await expect(page.getByRole('log', { name: 'Conversation' })).toHaveCount(0);
});

test('with less motion asked for, nothing on it moves', async ({ page }) => {
  await page.emulateMedia({ reducedMotion: 'reduce' });
  await openRpgTitle(page, { cards: CARDS });
  await sceneSettled(page);
  await page.mouse.move(200, 200);
  await page.mouse.move(900, 500);
  await page.waitForTimeout(600);
  expect(await title(page).evaluate((node) => node.getAnimations({ subtree: true }).length)).toBe(0);
});

test('it has no accessibility violations', async ({ page }) => {
  await openRpgTitle(page, { cards: CARDS });
  await sceneSettled(page);
  const found = await new AxeBuilder({ page }).include('[aria-label="Omnix RPG title screen"]').analyze();
  expect(found.violations.map((one) => `${one.id}: ${one.nodes[0].html.slice(0, 200)}`)).toEqual([]);
});

test('entering shows the campaign, and a reload stays in it', async ({ page }) => {
  await openRpgTitle(page, { cards: CARDS });
  await enterWorld(page);
  await expect(title(page)).toHaveCount(0);
  await page.reload();
  await expect(page.getByRole('log', { name: 'Conversation' })).toBeVisible({ timeout: 30_000 });
});

test.describe('all campaigns', () => {
  const MANY = [
    ...CARDS,
    ...Array.from({ length: 10 }, (_, index) => card(`rpg:more-${index}`, `Campaign ${index + 6}`, { light: index % 2 ? 'day' : 'dusk' })),
    card('rpg:old', 'The Drowned Bell', { light: 'night' }, { days_left: 1 }),
  ];
  const all = (page: Page) => page.getByRole('region', { name: 'All campaigns' });
  const openAll = async (page: Page) => {
    await openRpgTitle(page, { cards: MANY });
    await title(page).getByRole('button', { name: 'All campaigns' }).click();
    await expect(all(page).getByRole('list', { name: 'Your campaigns' }).getByRole('listitem')).toHaveCount(12);
  };

  for (const [width, height] of [[1440, 900], [360, 740]] as const) {
    test(`fits ${width} by ${height}, with a card's menu and its new name inside it`, async ({ page }) => {
      await page.setViewportSize({ width, height });
      await openAll(page);
      await all(page).getByRole('button', { name: 'More for Glimmerdeep Pass' }).click();
      await expect(all(page).getByRole('button', { name: 'Delete' })).toBeInViewport({ ratio: 1 });
      await all(page).getByRole('button', { name: 'Rename' }).click();
      await expect(all(page).getByRole('textbox', { name: 'New name for Glimmerdeep Pass' })).toBeFocused();
      await expect(all(page).getByRole('button', { name: 'Save' })).toBeInViewport({ ratio: 1 });
      const wide = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
      expect(wide, 'nothing scrolls sideways').toBeLessThanOrEqual(0);
    });
  }

  test('by the keyboard: a campaign is found, deleted and brought back', async ({ page }) => {
    await openAll(page);
    await all(page).getByRole('searchbox').focus();
    await page.keyboard.type('emerald');
    await expect(all(page).getByRole('list', { name: 'Your campaigns' }).getByRole('listitem')).toHaveCount(1);
    await all(page).getByRole('button', { name: 'More for The Emerald Oath' }).press('Enter');
    await all(page).getByRole('button', { name: 'Delete' }).press('Enter');
    await expect(all(page).getByRole('button', { name: 'Undo' })).toBeFocused();
    await page.keyboard.press('Enter');
    await expect(all(page).getByRole('button', { name: 'More for The Emerald Oath' })).toBeVisible();
    await all(page).getByRole('button', { name: 'Bring back The Drowned Bell' }).press('Enter');
    await expect(all(page).getByRole('list', { name: 'Deleted campaigns' })).toHaveCount(0);
  });

  test('has no accessibility violations, with a menu and a new name open', async ({ page }) => {
    await openAll(page);
    await all(page).getByRole('button', { name: 'More for Glimmerdeep Pass' }).click();
    await all(page).getByRole('button', { name: 'Rename' }).click();
    await all(page).getByRole('button', { name: 'More for The Emerald Oath' }).click();
    const { violations } = await new AxeBuilder({ page }).include('.rpg-opening').analyze();
    expect(violations.map((one) => `${one.id}: ${one.nodes.map((node) => node.target).join(' ')}`)).toEqual([]);
  });
});

test.describe('the first visit', () => {
  for (const [width, height] of [[1440, 900], [1024, 700], [360, 740]] as const) {
    test(`three heroes fit ${width} by ${height}`, async ({ page }) => {
      await page.setViewportSize({ width, height });
      await openRpgTitle(page, { cards: [] });
      await sceneSettled(page);
      await expect(title(page).getByRole('heading', { name: 'Who are you?' })).toBeVisible();
      await expect(page.getByRole('button', { name: 'Begin' })).toBeInViewport({ ratio: 1 });
      for (const name of [/Wren Ashby/, /Corin Hale/, /Isolde Marrow/]) {
        const hero = title(page).getByRole('button', { name });
        await hero.scrollIntoViewIfNeeded();
        const over = await hero.evaluate((node) => {
          const words = node.querySelector('.rpg-opening-person-words') as HTMLElement;
          return Math.max(words.getBoundingClientRect().bottom - node.getBoundingClientRect().bottom, words.scrollWidth - words.clientWidth);
        });
        expect(over, 'its words stay on the card').toBeLessThanOrEqual(1);
      }
      const wide = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
      expect(wide, 'nothing scrolls sideways').toBeLessThanOrEqual(0);
    });
  }

  test('is played by the keyboard alone, and has no accessibility violations', async ({ page }) => {
    await openRpgTitle(page, { cards: [] });
    await sceneSettled(page);
    await expect(page.getByRole('button', { name: 'Begin' })).toBeFocused();
    const corin = title(page).getByRole('button', { name: /Corin Hale/ });
    await corin.focus();
    await page.keyboard.press('Enter');
    await expect(corin).toHaveAttribute('aria-pressed', 'true');
    const found = await new AxeBuilder({ page }).include('[aria-label="Omnix RPG title screen"]').analyze();
    expect(found.violations.map((one) => `${one.id}: ${one.nodes[0].html.slice(0, 200)}`)).toEqual([]);
    await page.getByRole('button', { name: 'Begin' }).focus();
    await page.keyboard.press('Enter');
    await expect(page.getByRole('log', { name: 'Conversation' })).toBeVisible({ timeout: 30_000 });
  });
});

test.describe('a new campaign', () => {
  const asked = (page: Page) => page.getByRole('region', { name: 'New campaign' });
  const violationsOn = async (page: Page) => (await new AxeBuilder({ page }).include('[aria-label="New campaign"]').analyze())
    .violations.map((one) => `${one.id}: ${one.nodes[0].html.slice(0, 200)}`);

  for (const [width, height] of [[1440, 900], [360, 740]] as const) {
    test(`three questions fit ${width} by ${height}, without a violation`, async ({ page }) => {
      await page.setViewportSize({ width, height });
      await openRpgTitle(page, { cards: CARDS });
      await title(page).getByRole('button', { name: /new campaign/i }).click();
      const fits = async () => expect(await page.evaluate(() => {
        const node = document.querySelector('.rpg-opening-content') as HTMLElement;
        return node.scrollWidth - node.clientWidth;
      }), 'nothing scrolls sideways').toBeLessThanOrEqual(0);

      await expect(asked(page).getByRole('heading', { name: 'Which world?' })).toBeFocused();
      await expect(asked(page).getByRole('button', { name: /The Market Road/ })).toBeVisible();
      await sceneSettled(page);
      expect(await violationsOn(page)).toEqual([]);
      await fits();
      await asked(page).getByRole('button', { name: /The Market Road/ }).click();

      await expect(asked(page).getByRole('heading', { name: 'Where does it begin?' })).toBeFocused();
      await expect(asked(page).getByRole('button', { name: /A room at the Rusty Flagon/ })).toHaveAttribute('aria-pressed', 'true');
      expect(await violationsOn(page)).toEqual([]);
      await fits();
      await asked(page).getByRole('button', { name: 'Begin here' }).click();

      await expect(asked(page).getByRole('heading', { name: 'Who are you?' })).toBeFocused();
      await asked(page).getByText('More choices').first().click();
      await expect(asked(page).getByLabel('Difficulty')).toBeVisible();
      expect(await violationsOn(page)).toEqual([]);
      await fits();
    });
  }

  test('is answered by the keyboard alone', async ({ page }) => {
    await openRpgTitle(page, { cards: CARDS });
    await title(page).getByRole('button', { name: /new campaign/i }).press('Enter');
    await asked(page).getByRole('button', { name: /The Long Hills/ }).press('Enter');
    await asked(page).getByRole('button', { name: 'Begin here' }).press('Enter');
    await asked(page).getByRole('button', { name: /Corin Hale/ }).press('Enter');
    await asked(page).getByRole('button', { name: 'Begin', exact: true }).press('Enter');
    await expect(page.getByRole('log', { name: 'Conversation' })).toBeVisible({ timeout: 30_000 });
  });
});
