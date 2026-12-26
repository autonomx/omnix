import type { MusicVersion } from './api/musicClient';

const KINDS: Record<MusicVersion['kind'], string> = {
  create: 'New song', redo: 'Redo', continue: 'Continued', intro: 'New intro', cover: 'Cover', trim: 'Trimmed', upload: 'Uploaded', layer: 'New instrument',
  mix: 'Mixed',
};

/** What a version is and what it came from: `Redo of version 2`. */
export function versionName(version: MusicVersion, parent: number | null): string {
  return parent === null ? KINDS[version.kind] : `${KINDS[version.kind]}, from version ${parent}`;
}

/** Each version under the one it was made from, oldest first. */
export function versionTree(versions: MusicVersion[]): Array<{ version: MusicVersion; depth: number }> {
  const known = new Set(versions.map((version) => version.id));
  const children = new Map<string, MusicVersion[]>();
  for (const version of [...versions].sort((left, right) => left.number - right.number)) {
    const parent = version.parent_version_id && known.has(version.parent_version_id) ? version.parent_version_id : '';
    children.set(parent, [...(children.get(parent) ?? []), version]);
  }
  const list: Array<{ version: MusicVersion; depth: number }> = [];
  const add = (parent: string, depth: number) => {
    for (const version of children.get(parent) ?? []) {
      list.push({ version, depth });
      add(version.id, depth + 1);
    }
  };
  add('', 0);
  return list;
}
