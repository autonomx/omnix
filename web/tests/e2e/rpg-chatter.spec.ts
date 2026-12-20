import { expect, test, type Page } from '@playwright/test';
import { openRpg } from './support/rpgMocks';
import { composer, log, OMNIX, SEEN, sidewaysOverflow, workspace } from './support/rpgPlay';

/** People chatting in passing (npc-chatter.md, 6 and 11): it comes and goes without moving or taking anything. */

const people = [{ npc_id: 'npc:liora', name: 'Liora Fen' }, { npc_id: 'npc:orik', name: 'Orik' }];
const say = (at: number, text: string) => ({ ...people[at % 2], text });
const TALK = {
  id: 1, revision: 7, place_id: 'loc:x', thread: 0, speakers: people,
  lines: [say(0, 'You snored again last night, and I mean the kind that rattles shutters and wakes the mule two doors down the lane.'),
    say(1, 'I never do.'), say(2, 'The wall shook, Orik.')],
};

async function openWithChatter(page: Page, width: number, height: number) {
  await page.setViewportSize({ width, height });
  await page.clock.install();
  await openRpg(page, { storage: { ...SEEN, ...OMNIX, 'omnix:rpg:chatter-every': '10' } });
  await page.route((url) => url.pathname.endsWith('/chatter/now'), (route) => route.fulfill({ json: { ok: true, held: false, revision: 7 } }));
  await page.route((url) => url.pathname.endsWith('/chatter'), (route) => (route.request().method() === 'POST'
    ? route.fulfill({ json: { ok: true, conversation: TALK, reason: '' } }) : route.fallback()));
}

const story = (page: Page) => log(page).evaluate((node) => {
  const { x, y, width, height } = node.getBoundingClientRect();
  return { x, y, width, height, scrolled: node.scrollTop };
});

for (const [name, width, height] of [['a desktop', 1600, 900], ['a phone', 390, 844]] as const) {
  test(`on ${name} the story doesn't move by a pixel while people talk, and the focus stays`, async ({ page }) => {
    await openWithChatter(page, width, height);
    const card = page.getByRole('region', { name: 'Around you' });
    await expect(card).toBeVisible();
    await composer(page).focus();
    await page.clock.runFor(1500);
    const before = await story(page);
    const now = width > 1000 ? card.locator('.rpg-chatter-now') : card.locator('.rpg-chatter-strip');
    await page.clock.runFor(10_000);
    await expect(now).toContainText('You snored again');
    expect(await story(page)).toEqual(before);
    await page.clock.runFor(8000);
    await expect(now).toContainText('I never do.');
    expect(await story(page)).toEqual(before);
    await page.clock.runFor(8000);
    await expect(now).toContainText('The wall shook');
    expect(await story(page)).toEqual(before);
    await expect(composer(page)).toBeFocused();
    expect(await sidewaysOverflow(page)).toBeLessThanOrEqual(0);
  });
}

test('on a phone a tap opens the line to who is speaking, and closes it', async ({ page }) => {
  await openWithChatter(page, 390, 844);
  await expect(workspace(page)).toHaveAttribute('data-layout', 'sheet');
  await page.clock.runFor(11_500);
  const card = page.getByRole('region', { name: 'Around you' });
  const strip = card.getByRole('button', { name: /Liora Fen/ });
  const [line, around] = [(await strip.boundingBox())!, (await card.boundingBox())!];
  expect(line.height).toBeLessThan(40);
  expect(line.x + line.width).toBeLessThanOrEqual(around.x + around.width);
  expect(around.height).toBeLessThan(50);
  await strip.click();
  await expect(card.locator('.rpg-chatter-now')).toBeVisible();
  await strip.click();
  await expect(card.locator('.rpg-chatter-now')).toBeHidden();
});

for (const [name, width, height] of [['a desktop', 1600, 900], ['a phone', 390, 844]] as const) {
  test(`on ${name} the whole conversation can be shown, and the story stays where it is`, async ({ page }) => {
    await openWithChatter(page, width, height);
    await page.clock.runFor(11_500);
    const card = page.getByRole('region', { name: 'Around you' });
    if (width < 1000) await card.locator('.rpg-chatter-strip').click();
    await card.getByRole('button', { name: 'Show the whole conversation' }).click();
    const before = await story(page);
    await page.clock.runFor(16_000);
    const lines = card.locator('.rpg-chatter-now').getByRole('listitem');
    await expect(lines).toHaveCount(3);
    await expect(lines.first()).toContainText('You snored again');
    await expect(lines.last()).toContainText('The wall shook');
    expect(await story(page)).toEqual(before);
    expect(await sidewaysOverflow(page)).toBeLessThanOrEqual(0);
    await card.screenshot({ path: test.info().outputPath('whole.png') });
  });
}
