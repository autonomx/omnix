// The size budget (play-screen-look.md, section 7.1): after `npm run build`, measures two loads from the Vite
// manifest, each the whole static closure of its entry, and the RPG table themes' kits one by one.
//
//   node scripts/check-bundle-budget.mjs            check against scripts/bundle-budget.json
//   node scripts/check-bundle-budget.mjs --report   print the sizes, check nothing
import { readFileSync, readdirSync, statSync } from 'node:fs';
import { basename, dirname, extname, join, relative, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { gzipSync } from 'node:zlib';

const WEB = resolve(dirname(fileURLToPath(import.meta.url)), '..');
const DIST = join(WEB, 'dist');
const KITS = join(WEB, 'src/features/rpg/themes/assets');
const SHELL_ENTRY = 'index.html';
const RPG_ENTRY = 'src/features/rpg/RpgWorkspace.tsx';
const KIT_DIR = 'src/features/rpg/themes/assets/';

export function gzipSize(path) {
  return gzipSync(readFileSync(path)).length;
}

/** Every chunk a key reaches through static imports, with the CSS and assets they name. Kit files are left out. */
export function staticClosure(manifest, entryKey, seen = new Set()) {
  const files = new Set();
  const visit = (key) => {
    if (seen.has(key)) return;
    seen.add(key);
    const chunk = manifest[key];
    if (!chunk) throw new Error(`manifest has no ${key}`);
    files.add(chunk.file);
    for (const css of chunk.css ?? []) files.add(css);
    for (const asset of chunk.assets ?? []) files.add(asset);
    for (const child of chunk.imports ?? []) visit(child);
  };
  visit(entryKey);
  return files;
}

/** An entry's manifest key: its source path, or, when a chunk it loads imports from it, the chunk of its name. */
export function entryKey(manifest, source) {
  if (manifest[source]) return source;
  const name = basename(source, extname(source));
  const keys = Object.keys(manifest).filter((key) => manifest[key].isDynamicEntry && manifest[key].name === name);
  if (keys.length !== 1) throw new Error(`manifest has ${keys.length} entries for ${source}`);
  return keys[0];
}

function isKitFile(manifest, file) {
  return Object.entries(manifest).some(([key, chunk]) => key.startsWith(KIT_DIR) && chunk.file === file);
}

function sum(files, manifest) {
  let total = 0;
  for (const file of files) {
    if (isKitFile(manifest, file)) continue;
    total += gzipSize(join(DIST, file));
  }
  return total;
}

function walk(dir) {
  return readdirSync(dir).flatMap((name) => {
    const path = join(dir, name);
    return statSync(path).isDirectory() ? walk(path) : [path];
  });
}

/** Each kit on its own: every file in its folder, gzipped, and each SVG apart. */
export function kitSizes() {
  let names = [];
  try { names = readdirSync(KITS).filter((name) => statSync(join(KITS, name)).isDirectory()); } catch { return {}; }
  return Object.fromEntries(names.map((name) => {
    const files = walk(join(KITS, name));
    const svgs = files.filter((file) => file.endsWith('.svg')).map((file) => ({ file: relative(KITS, file), size: gzipSize(file) }));
    return [name, { total: files.reduce((acc, file) => acc + gzipSize(file), 0), largestSvg: svgs.sort((a, b) => b.size - a.size)[0] ?? null }];
  }));
}

export function measure() {
  const manifest = JSON.parse(readFileSync(join(DIST, '.vite/manifest.json'), 'utf8'));
  const shellFiles = staticClosure(manifest, SHELL_ENTRY);
  const rpgFiles = new Set([...shellFiles, ...staticClosure(manifest, entryKey(manifest, RPG_ENTRY))]);
  return { shell: sum(shellFiles, manifest), rpg: sum(rpgFiles, manifest), kits: kitSizes() };
}

function main() {
  const sizes = measure();
  const kb = (bytes) => `${(bytes / 1024).toFixed(1)} KB`;
  console.log(`shell ${kb(sizes.shell)} gzipped; entering the RPG ${kb(sizes.rpg)} gzipped`);
  for (const [name, kit] of Object.entries(sizes.kits)) {
    console.log(`kit ${name}: ${kb(kit.total)}${kit.largestSvg ? `, largest SVG ${kit.largestSvg.file} ${kb(kit.largestSvg.size)}` : ''}`);
  }
  if (process.argv.includes('--report')) return;
  const budget = JSON.parse(readFileSync(join(WEB, 'scripts/bundle-budget.json'), 'utf8'));
  const failures = [];
  if (sizes.shell > budget.shellBytes) failures.push(`the shell is ${sizes.shell} bytes, over its budget of ${budget.shellBytes}`);
  if (sizes.rpg > budget.rpgBytes) failures.push(`entering the RPG is ${sizes.rpg} bytes, over its budget of ${budget.rpgBytes}`);
  for (const [name, kit] of Object.entries(sizes.kits)) {
    if (kit.total > budget.kitBytes) failures.push(`kit ${name} is ${kit.total} bytes, over ${budget.kitBytes}`);
    if (kit.largestSvg && kit.largestSvg.size > budget.kitSvgBytes) failures.push(`kit ${name}: ${kit.largestSvg.file} is ${kit.largestSvg.size} bytes, over ${budget.kitSvgBytes}`);
  }
  if (failures.length) {
    console.error(failures.join('\n'));
    process.exit(1);
  }
  console.log('within budget');
}

if (process.argv[1] && resolve(process.argv[1]) === fileURLToPath(import.meta.url)) main();
