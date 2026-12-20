import { expect, test, type Page } from '@playwright/test';
import { openRpg } from './support/rpgMocks';
import { panelButton, SEEN, sidewaysOverflow } from './support/rpgPlay';

/** The Journal's Quests tab: stories, work for hire and quests in one look, at a docked width and on a phone. */
const ask = (request: string, label: string, subject: string) => ({
  request, label, command: `I ${label}.`, card: { family: 'broker', target_id: `broker:${request}:${subject}` },
});
const FIXER = {
  id: 'broker:fixer', name: 'the fixer', here: true, member: false, words: { member: 'on the books', board: 'gig list', report: 'ping' },
  board: { jobs: [], previews: [] }, held: [],
  requests: [ask('board', 'Look at the gig list of the fixer', 'broker:fixer'), ask('join', 'Get on the books with the fixer', 'broker:fixer')],
};
const GUILD = {
  id: 'broker:guild', name: "the Wayfarers' Guild", here: false, member: true, grade: 'E', standing: 'halfway to D',
  promotion: 'D: once the test is passed', words: { grade: 'Rank', board: 'request board', report: 'report', member: 'registered' },
  board: {
    jobs: [
      { job_id: 'broker:guild|a', title: 'Wolves on the east road', notice: 'Two wolves, seen at dusk by the mill.', grade: 'e', label: 'E', taken: '' },
      { job_id: 'broker:guild|b', title: 'A lost ring', grade: 'f', label: 'F', taken: 'others' },
    ],
    previews: [{ title: 'Trouble in the hills' }],
  },
  held: [{ job_id: 'broker:guild|c', title: 'Rats in the cellar', reportable: true, owed: false }],
  requests: [ask('take', 'Take the request: Wolves on the east road', 'broker:guild|a'),
    ask('report', 'Report on Rats in the cellar', 'broker:guild|c'), ask('leave', "Leave the Wayfarers' Guild", 'broker:guild')],
};
const STORY = { id: 'arc:1', main: true, status: 'running', title: 'The Meridian Tithe', premise: 'Someone is selling days that were never lived.' };

async function openQuests(page: Page, theme: string, width: number, height: number) {
  await page.setViewportSize({ width, height });
  await openRpg(page, { storage: { ...SEEN, 'omnix.rpg.tableTheme': theme }, session: { brokers: [FIXER, GUILD], stories: [STORY] } });
  await panelButton(page, 'Journal').click();
  const panel = page.locator('#rpg-play-panel');
  await panel.getByRole('tab', { name: 'Quests' }).click();
  return panel;
}

for (const [name, width, height] of [['docked', 1600, 1300], ['on a phone', 390, 844]] as const) {
  test(`the tabs fill their rows and every job has its own button, ${name}`, async ({ page }) => {
    const panel = await openQuests(page, 'omnix', width, height);
    const tabs = panel.getByRole('tablist', { name: 'Journal' });
    const rows = await tabs.evaluate((list) => {
      const edge = list.getBoundingClientRect().right;
      const found = new Map<number, number>();
      for (const tab of list.children) {
        const box = tab.getBoundingClientRect();
        const row = Math.round(box.top / 20);  // the open tab may sit a pixel or two higher
        found.set(row, Math.max(found.get(row) ?? 0, box.right));
      }
      return [...found.values()].map((right) => edge - right);
    });
    expect(rows.length).toBe(2);
    for (const gap of rows) expect(gap).toBeLessThan(8);
    const fixer = panel.getByRole('article', { name: 'the fixer' });
    await expect(fixer.getByRole('button', { name: 'Look at the gig list of the fixer' })).toHaveText('Look at the gig list');
    await expect(panel.getByRole('listitem').filter({ hasText: 'Wolves' }).getByRole('button')).toHaveText('Take');
    expect(await sidewaysOverflow(page)).toBeLessThanOrEqual(0);
    expect(await panel.evaluate((node) => node.scrollWidth - node.clientWidth)).toBeLessThanOrEqual(0);
  });
}
