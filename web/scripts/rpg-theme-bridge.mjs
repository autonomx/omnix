#!/usr/bin/env node
/**
 * The table themes' bridge (play-screen-look.md, 6.3). The RPG's stylesheets colour themselves with the app's tokens
 * (`--c-*`, `--fg-*`, `--bg-*`, `--accent-*`, `--wash-*`, a few `--omnix-*`, `--mantine-*` and `--color-*`). Under a
 * genre theme, the bridge redefines each app token those stylesheets name onto the theme's own `--rpg-*` colour
 * tokens, by the token's role and its lightness step, so a theme sets about thirty colours and every RPG rule follows.
 * Under the Omnix table theme nothing is redefined, and today's look is the app theme's own.
 *
 * Generated: `node scripts/rpg-theme-bridge.mjs` writes src/features/rpg/themes/bridge.css, and a test fails when the
 * file is not what this script would write (a stylesheet started using a token the bridge does not cover).
 */
import { readdirSync, readFileSync, statSync, writeFileSync } from 'node:fs';
import { dirname, join, relative } from 'node:path';
import { fileURLToPath } from 'node:url';

const here = dirname(fileURLToPath(import.meta.url));
const web = join(here, '..');
const RPG = join(web, 'src/features/rpg');
export const BRIDGE_PATH = join(RPG, 'themes/bridge.css');

/** The areas made of the theme's frame, with its ink (table.css). */
const FRAME_AREAS = '.rpg-unified-header, .rpg-panel-rail, .rpg-play-bar, [data-rpg-panel="frame"] .rpg-play-panel';

const NEUTRAL = new Set(['slate', 'neutral', 'gray', 'grey', 'zinc', 'stone']);
const WARM = new Set(['amber', 'yellow', 'orange', 'gold', 'brown']);
const GREEN = new Set(['green', 'emerald', 'lime']);
const RED = new Set(['red', 'rose']);

/** The app tokens that are not hue-and-step named, and what each means at the table. */
const NAMED = {
  '--omnix-text': 'ink',
  '--omnix-control-text': 'ink',
  '--omnix-muted': 'ink-muted',
  '--omnix-muted-text': 'ink-muted',
  '--text-muted': 'ink-muted',
  '--omnix-border': 'rule',
  '--omnix-strong-border': 'edge',
  '--color-border': 'edge',
  '--omnix-panel-bg': 'surface',
  '--omnix-soft-bg': 'surface-raised',
  '--omnix-control-bg': 'surface-raised',
  '--omnix-cyan': 'accent-text',
  '--color-danger': 'danger',
  '--color-focus': 'focus',
  '--mantine-color-dimmed': 'ink-muted',
  '--mantine-color-dark-3': 'ink-muted',
  '--mantine-color-dark-4': 'edge',
  '--mantine-color-dark-5': 'rule',
  '--mantine-color-dark-7': 'surface-raised',
  '--mantine-color-dark-8': 'surface',
  '--mantine-color-dark-9': 'surface-sunken',
  '--mantine-color-green-7': 'success',
  '--mantine-color-red-7': 'danger',
  '--mantine-primary-color-filled': 'accent',
};

/** Mantine's own surface tokens, so its inputs, menus and buttons inside the play screen wear the theme too. */
const MANTINE_SURFACES = {
  '--mantine-color-body': 'surface',
  '--mantine-color-text': 'ink',
  '--mantine-color-default': 'surface-raised',
  '--mantine-color-default-hover': 'hover-surface',
  '--mantine-color-default-color': 'ink',
  '--mantine-color-default-border': 'edge',
  '--mantine-color-placeholder': 'ink-muted',
  '--mantine-color-anchor': 'accent-text',
};

/** Not colours: a length or a name the bridge leaves alone. */
const NOT_COLOUR = /^--(omnix-topbar-height|mantine-(spacing|radius|font|line|shadow|z|breakpoint)|color-scheme)/;

function hueRole(hue) {
  if (RED.has(hue)) return 'danger';
  if (GREEN.has(hue)) return 'success';
  if (WARM.has(hue)) return 'highlight';
  return 'accent';
}

/** The `--rpg-*` colour an app token stands for at the table, or null for a token the bridge leaves alone. */
export function bridgeRole(token) {
  if (token in NAMED) return NAMED[token];
  if (NOT_COLOUR.test(token)) return null;
  const match = /^--(c|fg|bg|accent|wash)-(?:([a-z]+)-)?(\d+)(?:-\d+)?$/.exec(token);
  if (!match) return null;
  const [, family, hue = 'violet', stepText] = match;
  const step = Number(stepText);
  const neutral = NEUTRAL.has(hue) || (hue === 'blue' && step < 200 && family !== 'fg');
  if (family === 'fg') {
    if (neutral) return step >= 840 ? 'ink' : 'ink-muted';
    const role = hueRole(hue);
    return role === 'accent' ? 'accent-text' : role;
  }
  if (family === 'bg') {
    if (neutral) return step < 140 ? 'surface-sunken' : step < 200 ? 'surface' : 'surface-raised';
    return step < 300 ? 'surface-raised' : 'hover-surface';
  }
  if (family === 'wash') return neutral ? (step >= 900 ? 'glare' : 'shadow') : hueRole(hue);
  if (family === 'accent') {
    if (neutral) return step < 300 ? 'surface-sunken' : step >= 840 ? 'ink' : 'ink-muted';
    if (step < 400) return 'hover-surface';
    return step >= 700 ? (hueRole(hue) === 'accent' ? 'accent-text' : hueRole(hue)) : hueRole(hue);
  }
  // --c-*: a raw colour, by its lightness step.
  if (neutral) {
    if (step >= 990) return 'glare';
    if (step <= 110) return 'shadow';
    if (step < 250) return 'surface-sunken';
    if (step < 500) return 'rule';
    if (step < 700) return 'ink-muted';
    return 'ink';
  }
  if (step < 250) return 'surface-sunken';
  return hueRole(hue);
}

function cssFiles(dir) {
  const found = [];
  for (const name of readdirSync(dir)) {
    const path = join(dir, name);
    if (statSync(path).isDirectory()) {
      if (name === 'themes') continue;  // the theme files define tokens; they do not use the app's
      found.push(...cssFiles(path));
    } else if (name.endsWith('.css')) {
      found.push(path);
    }
  }
  return found.sort();
}

/** Every app token the RPG's stylesheets read, and its role, sorted. */
export function bridgeTokens(files = cssFiles(RPG)) {
  const tokens = new Map();
  for (const file of files) {
    const text = readFileSync(file, 'utf8');
    for (const match of text.matchAll(/var\((--[a-z][a-z0-9-]*)/g)) {
      const token = match[1];
      if (token.startsWith('--rpg-') || token.startsWith('--motion-')) continue;
      const role = bridgeRole(token);
      if (role) tokens.set(token, role);
    }
  }
  for (const [token, role] of Object.entries(MANTINE_SURFACES)) tokens.set(token, role);
  return new Map([...tokens].sort(([a], [b]) => (a < b ? -1 : a > b ? 1 : 0)));
}

/** The app's raw palette (`--c-*` as hex), as tokens.css first defines it: the same in either brightness. */
export function rawPalette(text = readFileSync(join(web, 'src/design/tokens.css'), 'utf8')) {
  const palette = new Map();
  for (const match of text.matchAll(/^\s*(--c-[a-z0-9-]+):\s*(#[0-9a-fA-F]{3,8})\s*;/gm)) {
    if (!palette.has(match[1])) palette.set(match[1], match[2].toLowerCase());
  }
  return palette;
}

export function renderBridge(tokens = bridgeTokens(), palette = rawPalette()) {
  const lines = [...tokens].map(([token, role]) => `    ${token}: var(--rpg-${role});`);
  const kept = [...tokens.keys()].filter((token) => palette.has(token)).map((token) => `    ${token}: ${palette.get(token)};`);
  return `/* Generated by web/scripts/rpg-theme-bridge.mjs (play-screen-look.md, 6.3): do not edit by hand. Under a genre
   table theme, every app token the RPG's stylesheets read means one of the theme's own colours. */
@layer themes {
  /* The header, the rail, the bar and a side panel of the frame are the frame's material: table.css gives them the frame's own colours, so the
     bridge is declared again there to be read from those. */
  [data-rpg-theme]:not([data-rpg-theme="omnix"]),
  [data-rpg-theme]:not([data-rpg-theme="omnix"]) :where(${FRAME_AREAS}) {
${lines.join('\n')}
  }

  /* A drawing keeps its own palette: a map's polities, terrain and figures are told apart by hue, which a theme's
     few colours would flatten. The theme dresses what is around the drawing. */
  [data-rpg-theme]:not([data-rpg-theme="omnix"]) svg {
${kept.join('\n')}
  }
}
`;
}

if (process.argv[1] && fileURLToPath(import.meta.url) === process.argv[1]) {
  writeFileSync(BRIDGE_PATH, renderBridge());
  console.log(`wrote ${relative(web, BRIDGE_PATH)}`);
}
