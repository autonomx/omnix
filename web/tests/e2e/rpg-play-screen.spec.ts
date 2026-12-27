import { expect, test, type Page } from '@playwright/test';
import { enterWorld, mockRpg, openRpg } from './support/rpgMocks';
import { composer, goTo, log, movement, OMNIX, PANELS, panelButton, pixelsApart, SEEN, send, sidewaysOverflow, workspace } from './support/rpgPlay';

/** The play screen's layout, motion and turns in a real browser (play-screen-look.md, section 8). */

test.describe('layout (5)', () => {
  const rows = [
    { width: 1440, sidebar: true, scale: 100, layout: 'docked' },
    { width: 1280, sidebar: true, scale: 100, layout: 'sheet' },
    { width: 1180, sidebar: false, scale: 100, layout: 'docked' },
    { width: 1024, sidebar: false, scale: 100, layout: 'docked' },
    { width: 1440, sidebar: true, scale: 140, layout: 'sheet' },
    { width: 1920, sidebar: true, scale: 140, layout: 'docked' },
    { width: 761, sidebar: false, scale: 100, layout: 'sheet' },
    { width: 760, sidebar: false, scale: 100, layout: 'sheet' },
    { width: 390, sidebar: false, scale: 100, layout: 'sheet' },
  ];
  for (const row of rows) {
    test(`${row.width}px, sidebar ${row.sidebar ? 'shown' : 'hidden'}, text ${row.scale}%: ${row.layout}`, async ({ page }) => {
      await page.setViewportSize({ width: row.width, height: 900 });
      await openRpg(page, { storage: { ...OMNIX, 'omnix.appearance.textScale': String(row.scale) } });
      if (row.sidebar) await page.getByRole('button', { name: 'Show Omnix sidebar' }).click();
      await expect(workspace(page)).toHaveAttribute('data-layout', row.layout);
      const region = page.locator('#rpg-play-panel');
      for (const name of PANELS) {
        if (await panelButton(page, name).getAttribute('aria-expanded') !== 'true') await panelButton(page, name).click();
        await expect(panelButton(page, name)).toHaveAttribute('aria-expanded', 'true');
        await expect(region).toBeVisible();
        expect(await sidewaysOverflow(page), `${name} overflows sideways`).toBeLessThanOrEqual(0);
        const panel = (await region.boundingBox())!;
        const story = (await page.locator('.rpg-center-stage').boundingBox())!;
        if (row.layout === 'docked') {
          expect(panel.x, `${name} covers the story`).toBeGreaterThanOrEqual(story.x + story.width - 1);
          expect(story.width).toBeGreaterThanOrEqual((22 * 16 * row.scale) / 100 - 1);
        } else {
          await region.getByRole('button', { name: 'Close panel' }).click();
          await expect(region).toHaveCount(0);
        }
      }
      const field = (await composer(page).boundingBox())!;
      expect(field.width, 'room to see what is typed').toBeGreaterThanOrEqual((14 * 16 * row.scale) / 100);
      // At 760px and narrower the bar keeps its icons alone; the names stay on the buttons.
      const label = panelButton(page, 'Journal').locator('.rpg-panel-button-label');
      if (row.width <= 760) await expect(label).toBeHidden();
      else await expect(label).toBeVisible();
    });
  }

  test('a docked panel lays out its parts for its own width, none over another', async ({ page }) => {
    await page.setViewportSize({ width: 1600, height: 950 });
    await openRpg(page, { storage: OMNIX });
    const region = page.locator('#rpg-play-panel');
    const apart = async (first: string, second: string) => {
      const [a, b] = [(await region.locator(first).boundingBox())!, (await region.locator(second).boundingBox())!];
      const overlap = Math.min(a.x + a.width, b.x + b.width) > Math.max(a.x, b.x) + 1
        && Math.min(a.y + a.height, b.y + b.height) > Math.max(a.y, b.y) + 1;
      expect(overlap, `${first} over ${second}`).toBe(false);
      expect(a.width, `${first} has the room it needs`).toBeGreaterThan(300);
    };
    await panelButton(page, 'Inventory').click();
    await apart('.rpg-inventory-column', '.rpg-item-panel');
    await panelButton(page, 'Character').click();
    await region.getByText('Hotbar', { exact: true }).click();
    await apart('.rpg-hotbar-slot-list', '.rpg-loadout-detail');
    await panelButton(page, 'Journal').click();
    await apart('.rpg-journal-list', '.rpg-journal-detail');
  });

  test('in a narrow docked story the board of a fight has the width, its moves above it', async ({ page }) => {
    await page.setViewportSize({ width: 1024, height: 800 });
    await openRpg(page, { storage: OMNIX });
    const [story, board, side] = await page.locator('.rpg-story-card').evaluate((card) => {
      // The stage as a fight draws it, without its data: the layout is the stylesheets' own.
      card.insertAdjacentHTML('beforeend', `<div class="rpg-story-stage"><div class="rpg-grid"><div class="rpg-grid-layout">
        <div class="rpg-grid-board-frame">board</div><div class="rpg-grid-side">moves</div></div></div></div>`);
      return ['.rpg-story-stage', '.rpg-grid-board-frame', '.rpg-grid-side'].map((name) => card.querySelector(name)!.getBoundingClientRect().toJSON());
    });
    expect(board.width).toBeGreaterThan(story.width * 0.9);
    expect(side.bottom).toBeLessThanOrEqual(board.top);
    await page.setViewportSize({ width: 900, height: 700 });
    const stage = await page.locator('.rpg-story-stage').evaluate((node) => node.getBoundingClientRect().height);
    expect(stage, 'a short window keeps room for the fight').toBeGreaterThanOrEqual(159);
    await page.getByRole('button', { name: 'Submit' }).scrollIntoViewIfNeeded();
    await expect(page.getByRole('button', { name: 'Submit' })).toBeInViewport();
  });

  test("flips at 63rem of the play screen's own width", async ({ page }) => {
    await page.setViewportSize({ width: 1100, height: 900 });
    await openRpg(page, { storage: OMNIX });
    const around = 1100 - (await workspace(page).boundingBox())!.width;
    await page.setViewportSize({ width: Math.ceil(1008 + around), height: 900 });
    await expect(workspace(page)).toHaveAttribute('data-layout', 'docked');
    await page.setViewportSize({ width: Math.ceil(1008 + around) - 2, height: 900 });
    await expect(workspace(page)).toHaveAttribute('data-layout', 'sheet');
  });

  test('on a phone the sheet fills the width and offers the other six panels', async ({ page }) => {
    await page.setViewportSize({ width: 390, height: 844 });
    await openRpg(page, { storage: OMNIX });
    await panelButton(page, 'Journal').click();
    const sheet = page.locator('#rpg-play-panel');
    expect((await sheet.boundingBox())!.width).toBeGreaterThan(350);
    await sheet.getByRole('button', { name: 'Other panels' }).click();
    const others = sheet.locator('#rpg-play-panel-others-list');
    await expect(others.getByRole('button')).toHaveCount(6);
    await others.getByRole('button', { name: 'World' }).click();
    await expect(page.locator('#rpg-play-panel')).toHaveAttribute('data-panel', 'world');
  });

  test('a width the player drags is kept over a reload and through a narrow window', async ({ page }) => {
    await page.setViewportSize({ width: 1600, height: 900 });
    await openRpg(page, { storage: OMNIX });
    const separator = page.getByRole('separator', { name: 'Resize the hero column' });
    const heroWidth = async () => Math.round((await page.locator('.rpg-left-rail').boundingBox())!.width);
    const saved = () => page.evaluate(() => localStorage.getItem('omnix.rpg.layout.heroWidth'));
    const before = await heroWidth();
    const box = (await separator.boundingBox())!;
    await page.mouse.move(box.x + box.width / 2, box.y + box.height / 2);
    await page.mouse.down();
    await page.mouse.move(box.x + box.width / 2 + 80, box.y + box.height / 2, { steps: 5 });
    await page.mouse.up();
    const dragged = await heroWidth();
    expect(dragged).toBeGreaterThan(before + 60);
    const kept = await saved();
    await page.reload();
    await log(page).waitFor();
    expect(Math.abs(await heroWidth() - dragged)).toBeLessThanOrEqual(1);
    await page.setViewportSize({ width: 1060, height: 900 });
    await expect(workspace(page)).toHaveAttribute('data-layout', 'docked');
    expect(await heroWidth()).toBeLessThanOrEqual(dragged + 1);
    expect(await sidewaysOverflow(page)).toBeLessThanOrEqual(0);
    expect(await saved()).toBe(kept);
    await page.setViewportSize({ width: 1600, height: 900 });
    await expect.poll(async () => Math.abs(await heroWidth() - dragged)).toBeLessThanOrEqual(1);
    await separator.focus();
    await page.keyboard.press('Home');
    await expect.poll(async () => Math.abs(await heroWidth() - before)).toBeLessThanOrEqual(1);
  });
});

const turn = (command: string) => (command.includes('moon')
  ? { refused: 'Nobody here sells that.' } : { narration: 'The snow thickens over the arch.' });

test.describe('the docked panel', () => {
  test('is gone, not a sheet over the story, when the screen narrows, and back when it widens', async ({ page }) => {
    await page.setViewportSize({ width: 1600, height: 900 });
    await openRpg(page, { storage: OMNIX });
    const panel = page.locator('#rpg-play-panel');
    await expect(panel).toHaveAttribute('data-panel', 'world');
    await panelButton(page, 'Journal').click();
    await composer(page).focus();
    await page.setViewportSize({ width: 820, height: 900 });
    await expect(workspace(page)).toHaveAttribute('data-layout', 'sheet');
    await expect(panel).toHaveCount(0);
    await expect(composer(page)).toBeFocused();
    await page.setViewportSize({ width: 1600, height: 900 });
    await expect(panel).toHaveAttribute('data-panel', 'journal');
    await expect(composer(page)).toBeFocused();
    // Folded, opened as a sheet, docked with it: from then on it comes and goes with the room again.
    await page.getByRole('button', { name: 'Fold the panel' }).click();
    await page.setViewportSize({ width: 820, height: 900 });
    await panelButton(page, 'Voices').click();
    for (const width of [1600, 820, 1600]) {
      await page.setViewportSize({ width, height: 900 });
      await expect(panel).toHaveCount(width === 820 ? 0 : 1);
    }
  });

  test('folds on Escape only from inside it, and gives the focus back to its button', async ({ page }) => {
    await page.setViewportSize({ width: 1600, height: 900 });
    await openRpg(page, { storage: OMNIX });
    const panel = page.locator('#rpg-play-panel');
    await composer(page).focus();
    await page.keyboard.press('Escape');
    await expect(panel).toHaveCount(1);
    await expect(composer(page)).toBeFocused();
    await page.getByRole('button', { name: 'Fold the panel' }).focus();
    await page.keyboard.press('Enter');
    await expect(panel).toHaveCount(0);
    await expect(panelButton(page, 'World')).toBeFocused();
    await panelButton(page, 'World').click();
    await panelButton(page, 'Journal').click();
    await page.keyboard.press('Escape');
    await expect(panel).toHaveCount(0);
    await expect(panelButton(page, 'Journal')).toBeFocused();
  });
});

test('the hero card opens with their picture, and the phone strip keeps a small face', async ({ page }) => {
  await page.setViewportSize({ width: 1600, height: 900 });
  await openRpg(page, { storage: OMNIX });
  const card = page.getByRole('region', { name: 'Your hero' });
  const picture = card.locator('.rpg-hero-portrait');
  const name = card.getByRole('heading', { name: 'Alyndra' });
  const [whole, drawn, words] = [(await card.boundingBox())!, (await picture.boundingBox())!, (await name.boundingBox())!];
  expect(drawn.height).toBeGreaterThan(140);
  expect(drawn.width).toBeGreaterThan(whole.width * 0.8);
  expect(words.y).toBeGreaterThanOrEqual(drawn.y + drawn.height); // the name is under the picture, never on it
  await page.setViewportSize({ width: 390, height: 844 });
  await expect(workspace(page)).toHaveAttribute('data-layout', 'sheet');
  const [face, beside] = [(await picture.boundingBox())!, (await name.boundingBox())!];
  expect(face.height).toBeLessThan(40);
  expect(beside.x).toBeGreaterThanOrEqual(face.x + face.width);
});

test("the sheet stops above the bar, and a genre theme's phone header keeps its controls apart", async ({ page }) => {
  await page.setViewportSize({ width: 820, height: 900 });
  await openRpg(page, { storage: { ...SEEN, 'omnix.rpg.tableTheme': 'fantasy' } });
  await panelButton(page, 'World').click();
  await page.waitForTimeout(400);
  const bottom = await page.locator('#rpg-play-panel').evaluate((node) => node.getBoundingClientRect().bottom);
  const top = await page.locator('.rpg-play-bar').evaluate((node) => node.getBoundingClientRect().top);
  expect(bottom).toBeLessThanOrEqual(top);
  await page.setViewportSize({ width: 390, height: 844 });
  const over = await page.locator('.rpg-unified-header').evaluate((header) => {
    const boxes = [...header.querySelectorAll('button')].filter((node) => node.checkVisibility()).map((node) => ({ node, box: node.getBoundingClientRect() }));
    return boxes.flatMap((one, at) => boxes.slice(at + 1)
      .filter((two) => !one.node.contains(two.node) && !two.node.contains(one.node)
        && one.box.right > two.box.left + 1 && two.box.right > one.box.left + 1 && one.box.bottom > two.box.top + 1 && two.box.bottom > one.box.top + 1)
      .map((two) => `${one.node.textContent} over ${two.node.textContent}`));
  });
  expect(over).toEqual([]);
});

test.describe('motion (2, 4)', () => {
  test('a control lifts under the pointer, sinks when pressed, and comes back down', async ({ page }) => {
    await page.setViewportSize({ width: 1600, height: 900 });
    await openRpg(page, { storage: OMNIX });
    const button = panelButton(page, 'Journal');
    const style = (name: 'translate' | 'scale') => button.evaluate((node, key) => getComputedStyle(node)[key], name);
    for (let round = 0; round < 2; round += 1) {
      await button.hover();
      await expect.poll(() => style('translate')).toBe('0px -1px');
      await page.mouse.down();
      await expect.poll(() => style('scale'), { intervals: [10] }).not.toBe('none');
      await page.mouse.up();
      await page.mouse.move(700, 300);
      await expect.poll(() => style('translate')).toBe('none');
      await expect.poll(() => style('scale')).toBe('none');
    }
  });

  async function play(page: Page, check: () => Promise<void>) {
    await send(page, 'I wait by the arch.');
    await check();
    await expect(log(page).getByText('The snow thickens over the arch.')).toBeVisible();
    await check();
    await send(page, 'I buy the moon.');
    await expect(log(page).getByText(/Nobody here sells that\./)).toBeVisible();
    await check();
    await panelButton(page, 'Journal').click();
    await check();
    await panelButton(page, 'Inventory').click();
    await check();
  }

  test('with motion on, a new line fades up and the pill travels', async ({ page }) => {
    await page.setViewportSize({ width: 1600, height: 900 });
    await page.emulateMedia({ reducedMotion: 'no-preference' });
    await openRpg(page, { storage: OMNIX, turn });
    await page.evaluate(() => {
      document.addEventListener('animationstart', (event) => {
        document.body.dataset.seen = `${document.body.dataset.seen ?? ''} ${event.animationName}`;
      }, true);
    });
    await send(page, 'I wait by the arch.');
    await expect(log(page).getByText('The snow thickens over the arch.')).toBeVisible();
    await expect(page.locator('body')).toHaveAttribute('data-seen', /motion-fade-up/);
    const pill = page.getByRole('navigation', { name: 'Play panels' }).locator('.motion-pill');
    const top = async () => Math.round((await pill.boundingBox())!.y);
    const topOf = async (name: string) => Math.round((await panelButton(page, name).boundingBox())!.y);
    await panelButton(page, 'Journal').click();
    await expect.poll(async () => Math.abs(await top() - await topOf('Journal'))).toBeLessThanOrEqual(2);
    await panelButton(page, 'Settings').click();
    await expect.poll(async () => Math.abs(await top() - await topOf('Settings'))).toBeLessThanOrEqual(2);
  });

  test("under the system's reduced motion nothing moves, after any step", async ({ page }) => {
    await page.setViewportSize({ width: 1600, height: 900 });
    await page.emulateMedia({ reducedMotion: 'reduce' });
    await openRpg(page, { storage: SEEN, table: { genre: 'space', art_style: '' }, turn });
    await play(page, async () => expect(await movement(page)).toEqual([]));
  });

  test("under Omnix's own reduced-motion setting nothing moves, after any step", async ({ page }) => {
    await page.setViewportSize({ width: 1600, height: 900 });
    await page.emulateMedia({ reducedMotion: 'no-preference' });
    await openRpg(page, { storage: SEEN, table: { genre: 'fantasy', art_style: '' }, turn });
    await page.evaluate(() => document.documentElement.classList.add('omnix-reduce-motion'));
    await expect.poll(() => movement(page)).toEqual([]);
    await play(page, async () => expect(await movement(page)).toEqual([]));
  });
});

test.describe('the crossfade (2.5)', () => {
  const crossfades = (page: Page) => page.evaluate(() => (window as unknown as { crossfades: string[][] }).crossfades);

  async function openSpied(page: Page, typed = true) {
    await page.addInitScript((supported) => {
      const calls: string[][] = [];
      (window as unknown as { crossfades: string[][] }).crossfades = calls;
      const original = document.startViewTransition.bind(document);
      document.startViewTransition = ((options: { types?: string[] }) => {
        calls.push([...(options?.types ?? [])]);
        return original(options as never);
      }) as typeof document.startViewTransition;
      if (supported) return;
      const supports = CSS.supports.bind(CSS) as (...args: string[]) => boolean;
      CSS.supports = ((...args: string[]) => !args[0].includes('active-view-transition-type') && supports(...args)) as typeof CSS.supports;
    }, typed);
    await page.setViewportSize({ width: 1600, height: 900 });
    await openRpg(page, { storage: OMNIX });
  }

  test('runs into and out of the RPG and nowhere else, and reads nothing out again', async ({ page }) => {
    await openSpied(page);
    await goTo(page, 'Podcast', '/podcast');
    expect(await crossfades(page)).toEqual([['rpg']]);
    await goTo(page, 'Audiobook', '/audiobook');
    expect(await crossfades(page)).toEqual([['rpg']]);
    await goTo(page, 'RPG', '/rpg');
    await log(page).waitFor();
    expect(await crossfades(page)).toEqual([['rpg'], ['rpg']]);
    await expect(page.locator('.rpg-announcer')).toBeEmpty();
  });

  test('gives the page back to the pointer within a moment', async ({ page }) => {
    await openSpied(page);
    // How long after a press that crossfades the page under the pointer is out of reach.
    const outOfReach = () => page.evaluate(() => new Promise<number>((resolve) => {
      const start = performance.now();
      let last = 0;
      const look = () => {
        const now = performance.now() - start;
        if (document.elementFromPoint(700, 400) === document.documentElement) last = now;
        if (now < 1500) requestAnimationFrame(look);
        else resolve(last);
      };
      look();
    }));
    const leaving = outOfReach();
    await page.getByRole('button', { name: 'Open Podcast mode', exact: true }).click();
    expect(await leaving).toBeLessThan(600);
    expect(await crossfades(page)).toEqual([['rpg']]);
  });

  test('leaves the focus where a plain navigation leaves it', async ({ page, context }) => {
    const focusAfter = async (on: Page, typed: boolean) => {
      await openSpied(on, typed);
      await goTo(on, 'Podcast', '/podcast');
      return on.evaluate(() => `${document.activeElement?.tagName} ${document.activeElement?.textContent}`);
    };
    expect(await focusAfter(page, true)).toBe(await focusAfter(await context.newPage(), false));
  });

  test('does not start without typed transitions', async ({ page }) => {
    await openSpied(page, false);
    await goTo(page, 'Podcast', '/podcast');
    await goTo(page, 'RPG', '/rpg');
    expect(await crossfades(page)).toEqual([]);
  });

  test('does not start under reduced motion', async ({ page }) => {
    await page.emulateMedia({ reducedMotion: 'reduce' });
    await openSpied(page);
    await goTo(page, 'Podcast', '/podcast');
    expect(await crossfades(page)).toEqual([]);
  });

  test('carries a theme change', async ({ page }) => {
    await openSpied(page);
    await panelButton(page, 'Settings').click();
    await page.getByRole('group', { name: 'Table theme' }).getByText('Horror', { exact: true }).click();
    await expect(workspace(page)).toHaveAttribute('data-rpg-theme', 'horror');
    expect(await crossfades(page)).toEqual([['rpg']]);
  });
});

test('no other module gains anything from the RPG having been open', async ({ page }) => {
  test.setTimeout(120_000);
  const modules: Array<[string, string]> = [['Chatbot', '/chatbot'], ['Voice Studio', '/voice'], ['Audiobook', '/audiobook'], ['Trading', '/trading']];
  await page.setViewportSize({ width: 1600, height: 900 });
  await page.clock.setFixedTime(new Date('2026-12-18T12:00:00Z'));
  await mockRpg(page, { storage: SEEN, table: { genre: 'fantasy', art_style: '' } });
  const look = async () => {
    const seen = [];
    for (const [name, path] of modules) {
      await goTo(page, name, path);
      await page.mouse.move(5, 895);
      await page.waitForTimeout(4000);
      seen.push({
        name,
        scopes: await page.locator('[data-motion-scope]').count(),
        animations: await page.evaluate(() => document.getAnimations().map((a) => (a as CSSAnimation).animationName ?? 'transition').sort()),
        shot: await page.screenshot({ animations: 'disabled', caret: 'hide' }),
      });
    }
    return seen;
  };
  await page.goto('/podcast');
  await look();  // a module's first visit loads it; the second is the one compared
  const before = await look();
  await goTo(page, 'RPG', '/rpg');
  await enterWorld(page);
  await panelButton(page, 'Journal').click();
  const after = await look();
  for (const [index, module] of before.entries()) {
    expect(after[index].animations, module.name).toEqual(module.animations);
    expect(after[index].scopes, module.name).toBe(0);
    expect(await pixelsApart(page, after[index].shot, module.shot), `${module.name} looks the same`).toBe(0);
  }
});

test.describe('the turn on screen (7.2)', () => {
  test('one send makes one request, and each outcome is said once', async ({ page }) => {
    const turns: string[] = [];
    let release: () => void = () => undefined;
    const held = new Promise<void>((resolve) => { release = resolve; });
    await openRpg(page, {
      storage: OMNIX,
      onRequest: (method, path) => { if (method === 'POST' && path.endsWith('/turn')) turns.push(path); },
      turn: async (command) => {
        if (command.includes('wait')) await held;
        return command.includes('walk') ? { drop: true } : turn(command);
      },
    });
    const said = page.locator('.rpg-announcer');
    await expect(log(page)).toHaveAttribute('aria-live', 'off');
    await send(page, 'I wait by the arch.');
    await expect(log(page).getByText('I wait by the arch.')).toBeVisible();
    await expect(said).toBeEmpty();
    release();
    await expect(said.locator('p')).toHaveText(['The snow thickens over the arch.']);
    await expect(log(page).getByText('The snow thickens over the arch.')).toHaveCount(1);
    expect(turns).toHaveLength(1);
    await send(page, 'I buy the moon.');
    await expect(said.getByText(/Nobody here sells that\./)).toHaveCount(1);
    await expect(page.getByRole('alert').filter({ hasText: 'Your turn' })).toHaveCount(0);
    await expect(log(page).getByText(/Nobody here sells that\./)).toBeVisible();
    expect(turns).toHaveLength(2);
    await send(page, 'I walk on.');
    await expect(said.getByText(/may or may not have been taken/)).toHaveCount(1);
    await expect(said.getByText(/Your turn was not taken\./)).toHaveCount(1);
    await expect(log(page).getByText('No answer', { exact: true })).toHaveCount(1);
    expect(turns).toHaveLength(3);
  });

  test('a turn saved after its answer was lost takes the place of the line that had none', async ({ page }) => {
    await openRpg(page, { storage: OMNIX, turn: () => ({ drop: true, takenAfterMs: 1000 }) });
    await send(page, 'I climb on.');
    await expect(log(page).getByText('No answer', { exact: true })).toBeVisible();
    await expect(log(page).getByText('You come out above the tree line.')).toBeVisible({ timeout: 10_000 });
    await expect(log(page).getByText('I climb on.')).toHaveCount(1);
    await expect(log(page).getByText('No answer', { exact: true })).toHaveCount(0);
    await expect(page.getByRole('alert').filter({ hasText: 'Your turn' })).toHaveCount(0);
    await expect(page.locator('.rpg-announcer')).toContainText('You come out above the tree line.');
    await expect(composer(page)).toHaveValue('');
  });

  test('a turn found before its story is written is read again until it is', async ({ page }) => {
    await openRpg(page, { storage: OMNIX, turn: () => ({ drop: true, takenAfterMs: 0, toldAfterMs: 3000 }) });
    await send(page, 'I climb on.');
    await expect(log(page).getByText('You climb.')).toBeVisible({ timeout: 10_000 });
    await expect(log(page).getByText('You come out above the tree line.')).toBeVisible({ timeout: 15_000 });
    await expect(log(page).getByText('I climb on.')).toHaveCount(1);
  });

  test('two turns that got no answer each find their own, and an undo is known by its own words', async ({ page }) => {
    await openRpg(page, {
      storage: OMNIX, undoLost: true,
      turn: (command) => ({ drop: true, takenAfterMs: command.includes('climb') ? 1500 : undefined }),
    });
    await send(page, 'I climb on.');
    await expect(log(page).getByText('No answer', { exact: true })).toHaveCount(1);
    await send(page, 'I look up.');
    await expect(log(page).getByText('You come out above the tree line.')).toBeVisible({ timeout: 15_000 });
    await expect(log(page).getByText('I climb on.')).toHaveCount(1);
    await expect(log(page).getByText('No answer', { exact: true })).toHaveCount(1); // the second was never taken
    await page.getByRole('button', { name: /Undo/ }).first().click();
    await expect(log(page).getByText('I undo my last turn.')).toBeVisible({ timeout: 15_000 });
    await expect(log(page).getByText('Undo my last turn', { exact: true })).toHaveCount(0);
  });

  test("a roll shown first and a person's answer are said too", async ({ page }) => {
    await openRpg(page, {
      storage: OMNIX,
      turn: (command) => command.includes('sneak') ? { offer: 'Sneak' } : { narration: 'Thorin looks up.', says: 'Keep to the wall.' },
    });
    const said = page.locator('.rpg-announcer p');
    await send(page, 'I sneak past.');
    await expect(said).toHaveText([/^A roll is waiting: Sneak/]);
    await send(page, 'I ask Thorin the way.');
    await expect(said.last()).toHaveText('Thorin looks up. Thorin: Keep to the wall.');
  });

  test('nothing already said fades in again: not the history, not the line the player sent', async ({ page }) => {
    await openRpg(page, { storage: OMNIX, turn });
    await expect(log(page).locator('article')).not.toHaveCount(0);
    await expect(log(page).locator('article.motion-live-in')).toHaveCount(0);
    await send(page, 'I wait by the arch.');
    const mine = log(page).locator('article').filter({ hasText: 'I wait by the arch.' });
    await mine.evaluate((node) => { (node as HTMLElement).dataset.sent = 'this one'; });
    await expect(log(page).getByText('The snow thickens over the arch.')).toBeVisible();
    await expect(mine).toHaveAttribute('data-sent', 'this one');
    await expect(mine).not.toHaveClass(/motion-live-in/);
  });

  test('another telling of the turn takes the place of its words, in one entry', async ({ page }) => {
    await page.setViewportSize({ width: 390, height: 844 });
    await openRpg(page, { storage: OMNIX, turn, tellings: true });
    await send(page, 'I wait by the arch.');
    await expect(log(page).getByText('The snow thickens over the arch.')).toBeVisible();
    const tellings = page.getByRole('group', { name: 'Tellings of this turn' });
    const entries = await log(page).locator('article').count();
    await tellings.getByRole('button', { name: 'Telling 2' }).click();
    await expect(log(page).getByText('Telling 2 of the pass.')).toHaveCount(1);
    await expect(log(page).getByText('The snow thickens over the arch.')).toHaveCount(0);
    await expect(tellings.getByRole('button', { name: 'Telling 2' })).toHaveAttribute('aria-pressed', 'true');
    await expect(log(page).locator('article')).toHaveCount(entries);
    await expect(tellings).toBeInViewport();
    expect(await sidewaysOverflow(page)).toBeLessThanOrEqual(0);
  });

  test("the operator's prompts open from the More menu, docked and as a sheet", async ({ page }) => {
    for (const width of [1440, 390]) {
      await page.setViewportSize({ width, height: 900 });
      await openRpg(page, { storage: OMNIX, tellings: true });
      await page.getByRole('button', { name: 'More', exact: true }).click();
      await page.getByRole('button', { name: 'Prompts', exact: true }).click();
      const panel = page.locator('#rpg-play-panel');
      await expect(panel).toHaveAttribute('data-panel', 'prompts');
      await expect(panel.getByText('Turn at revision 2')).toBeVisible();
      expect(await sidewaysOverflow(page)).toBeLessThanOrEqual(0);
      await panel.getByRole('button', { name: 'Close panel' }).click();
      await expect(panel).toHaveCount(0);
    }
  });

  test("an undo after a refusal leaves no alert about the refused turn", async ({ page }) => {
    await openRpg(page, { storage: OMNIX, turn });
    await send(page, 'I buy the moon.');
    await expect(log(page).getByText(/Nobody here sells that\./)).toBeVisible();
    await page.getByRole('button', { name: /Undo/ }).first().click();
    await expect(log(page).getByText('Undo my last turn')).toBeVisible();
    await expect(page.getByRole('alert').filter({ hasText: 'Your turn' })).toHaveCount(0);
  });

  test('a turn arriving and a panel opening shift nothing already on screen', async ({ page }) => {
    await page.setViewportSize({ width: 1600, height: 900 });
    await openRpg(page, { storage: OMNIX, turn });
    await page.waitForTimeout(1500);
    await page.evaluate(() => {
      const shifts: string[] = [];
      (window as unknown as { shifts: string[] }).shifts = shifts;
      new PerformanceObserver((list) => {
        for (const entry of list.getEntries() as Array<PerformanceEntry & { value: number; sources?: Array<{ node?: Node }> }>) {
          const moved = (entry.sources ?? []).map((source) => source.node instanceof Element ? source.node.className : source.node?.nodeName);
          if (entry.value > 0.001) shifts.push(`${entry.value.toFixed(4)} ${moved.join(', ')}`);
        }
      }).observe({ type: 'layout-shift', buffered: false });
    });
    await send(page, 'I wait by the arch.');
    await expect(log(page).getByText('The snow thickens over the arch.')).toBeVisible();
    await page.waitForTimeout(700);
    await panelButton(page, 'Journal').click();
    await page.waitForTimeout(700);
    expect(await page.evaluate(() => (window as unknown as { shifts: string[] }).shifts)).toEqual([]);
  });

  test('a long story opens at its end and does not jump while old lines are drawn', async ({ page }) => {
    const gust = 'The wind moves over the pass and the snow gives way. ';
    const history = Array.from({ length: 60 }, (_, index) => ({
      player: `Step ${index + 1}.`,
      narration: `Line ${index + 1}. ${gust.repeat(index % 7 === 0 ? 14 : index % 3)}`.trim(),
    }));
    await openRpg(page, { storage: OMNIX, history });
    await expect(log(page).getByText(/^Line 60\./)).toBeInViewport();
    // The player's own wheel, which lets go of the end at once.
    await log(page).hover();
    await page.mouse.wheel(0, -200);
    await expect.poll(() => log(page).evaluate((node) => node.scrollHeight - node.clientHeight - node.scrollTop)).toBeGreaterThan(100);
    const worst = await log(page).evaluate(async (node) => {
      let scroller: Element | null = node;
      while (scroller && !(scroller.scrollHeight > scroller.clientHeight + 40 && /auto|scroll/.test(getComputedStyle(scroller).overflowY))) {
        scroller = scroller.parentElement;
      }
      if (!scroller) return -1;
      const within: Element = scroller;
      const drawn = () => new Promise((resolve) => requestAnimationFrame(() => requestAnimationFrame(resolve)));
      let jump = 0;
      for (const step of [-160, 160]) {
        for (let moves = 0; moves < 500; moves += 1) {
          const box = within.getBoundingClientRect();
          const entry = [...node.children].find((child) => {
            const rect = child.getBoundingClientRect();
            return rect.bottom > box.top + 200 && rect.top < box.bottom;
          });
          const top = entry?.getBoundingClientRect().top ?? 0;
          const from = within.scrollTop;
          within.scrollBy({ top: step, behavior: 'instant' });
          if (within.scrollTop === from) break;
          // The last step at either end moves by what is left.
          const atEnd = within.scrollTop <= 0 || within.scrollTop >= within.scrollHeight - within.clientHeight - 1;
          await drawn();
          if (entry && !atEnd) jump = Math.max(jump, Math.abs(entry.getBoundingClientRect().top - top + step));
        }
      }
      return jump;
    });
    expect(worst).toBeGreaterThanOrEqual(0);
    expect(worst, 'the line being read moved').toBeLessThanOrEqual(28);
  });
});

test('a setting keeps its words over its choices in the docked column, and Apply stays in view', async ({ page }) => {
  await page.setViewportSize({ width: 1600, height: 950 });
  await openRpg(page, { storage: { ...SEEN, ...OMNIX } });
  const options = ['Off', 'Gentle', 'Normal', 'Harsh', 'Severe'].map((label) => ({ value: label.toLowerCase(), label }));
  const groups = Array.from({ length: 9 }, (_, at) => ({
    id: `group-${at}`, label: `Group ${at}`, presets: [], settings: [{
      key: `setting-${at}`, label: `Setting ${at}`, description: 'How much hunger, thirst and tiredness ask of you, and how fast they rise.',
      value: 'normal', default: 'normal', harder: 0, advanced: false, hint: '', while_on: '', options,
    }],
  }));
  await page.route((url) => url.pathname.endsWith('/settings'), (route) => route.fulfill({ json: { ok: true, session_id: 'x', hardcore: false, groups } }));
  await panelButton(page, 'Settings').click();
  const row = page.getByRole('radiogroup', { name: 'Setting 0' });
  await row.getByText('Harsh', { exact: true }).click();
  const box = (await row.boundingBox())!;
  const words = (await row.locator('.rpg-settings-what').boundingBox())!;
  expect(words.width).toBeGreaterThan(box.width * 0.9); // it stood in a column of one word a line
  expect((await row.locator('.rpg-settings-options').boundingBox())!.y).toBeGreaterThanOrEqual(words.y + words.height);
  await expect(page.getByRole('button', { name: 'Apply change' })).toBeInViewport();
  await page.getByText('Group 8', { exact: true }).scrollIntoViewIfNeeded();
  await expect(page.getByRole('button', { name: 'Apply change' })).toBeInViewport();
});

test("a person's voice shows its name in the docked column, with its buttons below it", async ({ page }) => {
  await page.setViewportSize({ width: 1600, height: 950 });
  await openRpg(page, { storage: { ...SEEN, ...OMNIX } });
  const voices = [{ voice_id: 'own', name: 'The narrator of Glimmerdeep Pass', description: 'a warm, unhurried older storyteller', castable: true }];
  await page.route((url) => url.pathname.endsWith('/voices'), (route) => route.fulfill({ json: {
    ok: true, session_id: 'x', voices, cast: [{ speaker_id: 'narrator', name: 'The narrator', voice_id: 'own', chosen_by: 'world' }],
    designs: { available: true, automatic: true, may_design: true, designs: [{ speaker_id: 'narrator', status: 'ready',
      description: 'warm', inferred: false, error: '', has_voice: true, directions: '', can_go_back: false }] },
  } }));
  await panelButton(page, 'Voices').click();
  const row = (await page.locator('.rpg-voices-member').boundingBox())!;
  const choice = (await page.getByLabel('The narrator', { exact: true }).boundingBox())!;
  const again = (await page.getByRole('button', { name: 'Generate again a voice for The narrator' }).boundingBox())!;
  expect(choice.width).toBeGreaterThan(row.width * 0.85); // it was an empty box
  expect(again.y).toBeGreaterThanOrEqual(choice.y + choice.height);
  expect(again.x + again.width).toBeLessThanOrEqual(row.x + row.width); // it was cut off
});

test('the story lies on its card with no box, its scrollbar at the edge and its text held to a readable line', async ({ page }) => {
  await openRpg(page, { storage: { ...SEEN, ...OMNIX } });
  for (const width of [1900, 390]) {
    await page.setViewportSize({ width, height: 900 });
    const seen = await log(page).evaluate((story) => {
      const card = story.closest('.rpg-story-card')!;
      const style = getComputedStyle(story);
      const probe = story.appendChild(Object.assign(document.createElement('i'), { style: 'position:absolute;width:72ch' }));
      const measure = probe.getBoundingClientRect().width;
      probe.remove();
      return { card: card.clientWidth, story: story.getBoundingClientRect().width, border: style.borderTopWidth, background: style.backgroundColor,
        line: story.querySelector('article')!.getBoundingClientRect().width, measure };
    });
    expect(Math.abs(seen.story - seen.card)).toBeLessThanOrEqual(1);
    expect([seen.border, seen.background]).toEqual(['0px', 'rgba(0, 0, 0, 0)']);
    expect(seen.line).toBeLessThanOrEqual(seen.measure + 1);
    // The player's avatar is at the right end of the line, everyone else's at the left.
    const sides = await log(page).evaluate((story) => ['player', 'narrator'].map((tone) => {
      const line = story.querySelector(`article[data-tone="${tone}"]`)!;
      const [whole, avatar, words] = [line, line.querySelector('.rpg-avatar')!, line.querySelector('p')!].map((node) => node.getBoundingClientRect());
      return tone === 'player' ? Math.abs(whole.right - avatar.right) < 1 && words.right < avatar.left : Math.abs(whole.left - avatar.left) < 1 && words.left > avatar.right;
    }));
    expect(sides).toEqual([true, true]);
    expect(await sidewaysOverflow(page)).toBeLessThanOrEqual(0);
  }
});

test('a talk overheard is a short row with its dot beside the names, and opens to its lines', async ({ page }) => {
  await page.setViewportSize({ width: 1600, height: 950 });
  const gist = 'Hollis Nakagawa tells Cato Mbeki: ' + 'word from Saint Voltage is that the Inspector has been asking around the stalls about licences. '.repeat(3);
  const thread = { id: 't1', place: 'loc:x', place_name: 'The Undertone', minute: 845, kind: 'news', speakers: [{ id: 'npc:hollis', name: 'Hollis Nakagawa' },
    { id: 'npc:cato', name: 'Cato Mbeki' }], lead_speaker: 'npc:hollis', gist, learns: true, work: true, lead: '', state: 'written',
  lines: [{ speaker: 'npc:hollis', text: 'Inspector Vale has been round the stalls again, asking who holds a licence.' }, { speaker: 'npc:cato', text: 'Then I was never here.' }] };
  await openRpg(page, { storage: { ...SEEN, ...OMNIX } });
  await page.route((url) => url.pathname.endsWith('/talk-lines'), (route) => route.fulfill({ json: { ok: true, around_you: { shown: true, threads: [thread] } } }));
  await page.reload();
  const row = page.getByRole('button', { name: /Hollis Nakagawa and Cato Mbeki/ });
  const names = (await row.locator('strong').boundingBox())!;
  const dot = (await row.getByLabel('unread').boundingBox())!;
  expect(dot.y).toBeGreaterThan(names.y); // it stood alone on a line over the names
  expect((await row.boundingBox())!.height).toBeLessThan(130);
  await row.click();
  await expect(page.getByText('Then I was never here.')).toBeVisible();
  await expect(page.getByRole('button', { name: 'Join in' })).toBeVisible();
  expect(await sidewaysOverflow(page)).toBeLessThanOrEqual(0);
});

test('a name opens who they are in the World panel, not under the story, and Back returns to where it was pressed', async ({ page }) => {
  await page.setViewportSize({ width: 1600, height: 950 });
  await openRpg(page, { storage: { ...SEEN, ...OMNIX } });
  await page.route((url) => url.pathname.includes('/lore/entries/'), (route) => route.fulfill({ json: { ok: true, session_id: 'x', entry: {
    entry_id: 'npc:thorin', family: 'person', name: 'Thorin Ironfist', lore: { role: 'bartender', description: 'A tall bartender with a shaved head who reads orders from lips.' },
    with_you: { regard: 'neutral', knows_your_name: false, sells: ['Pump-house lager', 'Blue Undertow'], quests: [], remembers: [], dealings: [] },
    learned: { known_as: 'met', told: [], facts: [] }, links: { text: '', lore: [] },
  } } }));
  await page.route((url) => url.pathname.endsWith('/lore/linkable'), (route) => route.fulfill({ json: { ok: true, session_id: 'x',
    entries: [{ entry_id: 'npc:thorin', family: 'person', names: ['Thorin Ironfist'] }] } }));
  await page.reload();
  const panel = page.locator('#rpg-play-panel');
  await panel.getByRole('tab', { name: 'People' }).click();
  const before = (await log(page).boundingBox())!.height;
  await panel.getByRole('button', { name: 'Thorin Ironfist', exact: true }).first().click();
  await expect(panel.getByRole('region', { name: 'Thorin Ironfist', exact: true })).toContainText('A tall bartender');
  expect((await log(page).boundingBox())!.height).toBe(before); // the card under the story took most of its height
  expect(await sidewaysOverflow(page)).toBeLessThanOrEqual(0);
  await panel.getByRole('button', { name: 'Back to People' }).click();
  await expect(panel.getByRole('tab', { name: 'People' })).toBeFocused();
  // On a phone it opens over the story as the World sheet does.
  await page.setViewportSize({ width: 390, height: 844 });
  await panelButton(page, 'World').click();
  await panel.getByRole('tab', { name: 'People' }).click();
  await panel.getByRole('button', { name: 'Thorin Ironfist', exact: true }).first().click();
  await expect(panel.getByRole('region', { name: 'Thorin Ironfist', exact: true })).toBeVisible();
  expect(await sidewaysOverflow(page)).toBeLessThanOrEqual(0);
});

test('the form for a new discovery fits the World panel, however wide the window is', async ({ page }) => {
  await page.setViewportSize({ width: 1600, height: 950 });
  await openRpg(page, { storage: SEEN });
  await page.route((url) => url.pathname.endsWith('/lore'), (route) => route.fulfill({ json: {
    ok: true, session_id: 'x', canon_revision: 4, content_hash: 'h', categories: [], visible_count: 0, hidden_count: 0,
    dossiers: { characters: [], locations: [], factions: [] }, generation: { status: 'ready', jobs: [] },
    storage: { mode: 'postgresql_authority', persisted: true, revision: 4 },
  } }));
  for (const width of [1600, 1280, 1000, 390]) {
    // A narrow window starts with the panel closed, as a sheet over the story.
    await page.setViewportSize({ width, height: 950 });
    await page.reload();
    await log(page).waitFor();
    if (await panelButton(page, 'World').getAttribute('aria-expanded') !== 'true') await panelButton(page, 'World').click();
    await page.locator('#rpg-world-lore-tab').click();
    const form = page.getByRole('region', { name: 'Materialize runtime lore' });
    await form.scrollIntoViewIfNeeded();
    const box = (await form.boundingBox())!;
    for (const field of ['Type', 'Name', 'Optional direction']) {
      const label = (await form.getByText(field, { exact: true }).boundingBox())!;
      const input = (await form.getByLabel(field, { exact: true }).boundingBox())!;
      expect(label.height, `${field} on one line at ${width}`).toBeLessThan(32);
      expect(input.x + input.width, `${field} inside the form at ${width}`).toBeLessThanOrEqual(box.x + box.width);
      expect(label.y + label.height, `${field} above its field at ${width}`).toBeLessThanOrEqual(input.y);
    }
    const wide = await page.locator('#rpg-play-panel').evaluate((panel) => [panel, ...panel.querySelectorAll('*')]
      .filter((el) => /auto|scroll/.test(getComputedStyle(el).overflowX) && el.scrollWidth > el.clientWidth + 1).map((el) => el.className));
    expect(wide, `nothing scrolls sideways at ${width}`).toEqual([]);
  }
});
