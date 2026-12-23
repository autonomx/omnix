import { describe, expect, it } from 'vitest';

import { describeFinding } from './rpgPlaySectionFields';

const name = (_kind: string, id: string) => id;

describe('what a finding about a ward says', () => {
  it('names the ward, whose id may hold colons, and what is wrong with it', () => {
    expect(describeFinding('play_section_bad_ward:ward:gate:strength', name as never)).toMatch(/^The ward ward:gate .*10.*22/);
  });

  it('says a ward with no other way past it is a note, not a refusal', () => {
    expect(describeFinding('play_section_ward_no_other_way:ward:gate', name as never)).toBe(
      'The ward ward:gate bars or holds something no one gets at another way (a note: it can be published)');
  });
});
