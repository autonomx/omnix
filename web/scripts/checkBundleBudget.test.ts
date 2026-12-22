import { describe, expect, it } from 'vitest';
// @ts-expect-error: a plain Node script, without type declarations
import { entryKey, staticClosure } from './check-bundle-budget.mjs';

describe('the size budget (play-screen-look.md, 7.1)', () => {
  const manifest = {
    'index.html': { file: 'assets/index.js', css: ['assets/index.css'], imports: ['_shared.js'], dynamicImports: ['src/rpg.tsx'] },
    '_shared.js': { file: 'assets/shared.js', assets: ['assets/inter.woff2'] },
    'src/rpg.tsx': { file: 'assets/rpg.js', css: ['assets/rpg.css'], imports: ['_shared.js', '_rpg-part.js'] },
    '_rpg-part.js': { file: 'assets/rpg-part.js' },
  };

  it('measures a static closure: imports, CSS and assets, but not dynamic imports', () => {
    expect([...staticClosure(manifest, 'index.html')].sort()).toEqual(
      ['assets/index.css', 'assets/index.js', 'assets/inter.woff2', 'assets/shared.js'],
    );
  });

  it('follows the RPG entry through its own static imports', () => {
    expect([...staticClosure(manifest, 'src/rpg.tsx')].sort()).toEqual(
      ['assets/inter.woff2', 'assets/rpg-part.js', 'assets/rpg.css', 'assets/rpg.js', 'assets/shared.js'],
    );
  });

  it('refuses a key the manifest does not have', () => {
    expect(() => staticClosure(manifest, 'missing')).toThrow('manifest has no missing');
  });

  it('finds an entry by its source path, or by its chunk name once another chunk imports from it', () => {
    expect(entryKey(manifest, 'src/rpg.tsx')).toBe('src/rpg.tsx');
    const shared = {
      '_rpg-a1.js': { file: 'assets/rpg-a1.js', name: 'rpg', isDynamicEntry: true },
      '_other.js': { file: 'assets/other.js', name: 'rpg' },
    };
    expect(entryKey(shared, 'src/rpg.tsx')).toBe('_rpg-a1.js');
    expect(() => entryKey({}, 'src/rpg.tsx')).toThrow('manifest has 0 entries for src/rpg.tsx');
  });
});
