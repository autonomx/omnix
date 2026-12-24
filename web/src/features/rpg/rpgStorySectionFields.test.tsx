import { useState } from 'react';
import { fireEvent, render, screen, within } from '@testing-library/react';
import { describe, expect, it } from 'vitest';
import type { RpgPlaySectionsDraft, RpgPlaySectionsReferences } from './api/rpgWorldPlaySectionsClient';
import { PlaySectionRows } from './RpgPlaySectionForm';
import { PLAY_SECTIONS, describeFinding } from './rpgPlaySectionFields';

const refs: RpgPlaySectionsReferences = {
  people: [{ id: 'npc:pavel', name: 'Pavel' }], places: [{ id: 'place:mill', name: 'The Mill' }], items: [], creatures: [], regions: [],
  quests: [], shots: [], settlements: [], groups: [], trades: [], offices: [], making_trades: [], stations: [], goods_groups: [],
  ground_goods: [], grounds: [], gear_kinds: [], properties: [], spots: [{ id: 'spot:hearth', name: 'the cold hearth (The Mill)' }],
  inscriptions: [], things: [{ id: 'thing:letter', name: 'a letter' }],
};
const names = new Map(Object.values(refs).flat().map((row) => [row.id, row.name]));
const name = (id: unknown) => names.get(String(id)) ?? String(id);

function edit(id: string, start: Record<string, unknown>) {
  const spec = PLAY_SECTIONS.find((section) => section.id === id)!;
  const held = { draft: start as unknown as RpgPlaySectionsDraft };
  function Editor() {
    const [draft, setDraft] = useState(held.draft);
    return <PlaySectionRows rows={spec.read(draft)} spec={spec.rows} context={{ refs, name }}
      onChange={(next) => { held.draft = spec.write(draft, next); setDraft(held.draft); }} />;
  }
  render(<Editor />);
  return () => (held.draft as unknown as Record<string, unknown>)[id];
}

const TEXTS = { 'text:letter': { form: 'letter', text: 'Come on the ninth.' }, 'text:stone': { form: 'inscription', text: 'Marta.' } };
const STORY = {
  id: 'story:boat', name: 'The boat', truth: 'He waited.', told: 'She set out.', about: ['npc:pavel'],
  pieces: [
    { id: 'letter', log: 'He asked her to come.', line: '', sources: [{ kind: 'thing', id: 'thing:letter' }] },
    { id: 'hearth', log: 'Nine marks.', line: '', sources: [{ kind: 'spot', id: 'spot:hearth', line: 'Nine cuts.' }] },
  ],
  enough: [['letter', 'hearth']], comes_of_it: [{ kind: 'tell', npc: 'npc:pavel', line: 'He sits down.', regard: 5 }],
};

describe('the texts section', () => {
  it('writes the words by their id, and never loses any to an id that is taken', () => {
    const kept = edit('texts', { texts: TEXTS });
    fireEvent.change(within(screen.getAllByRole('group', { name: /^Its words/ })[0]).getByRole('textbox'), { target: { value: 'Come on the tenth. ' } });
    expect(kept()).toEqual({ ...TEXTS, 'text:letter': { form: 'letter', text: 'Come on the tenth. ' } });
    fireEvent.change(screen.getAllByLabelText(/^Text id/)[1], { target: { value: 'text:letter' } });
    expect(kept()).toEqual({ 'text:letter': { form: 'letter', text: 'Come on the tenth. ' }, 'text:letter-2': { form: 'inscription', text: 'Marta.' } });
    fireEvent.click(screen.getByRole('button', { name: 'Add a text' }));
    expect(Object.keys(kept() as object)).toHaveLength(3);
  });
});

describe('the old stories section', () => {
  it('keeps a story as it was stored when only its name changes', () => {
    const kept = edit('old_stories', { old_stories: [STORY] });
    fireEvent.change(screen.getByLabelText('Name'), { target: { value: 'The mended boat' } });
    expect(kept()).toEqual([{ ...STORY, name: 'The mended boat' }]);
  });

  it('asks of a way to find a piece only what its kind has, and stores nothing else', () => {
    const kept = edit('old_stories', { old_stories: [STORY] });
    const hearth = screen.getByText('hearth: Nine marks.').closest('details')!;
    fireEvent.change(within(hearth).getByLabelText('Found by'), { target: { value: 'person' } });
    expect(within(hearth).queryByLabelText('Spot')).not.toBeInTheDocument();
    fireEvent.change(within(hearth).getByLabelText('Person'), { target: { value: 'npc:pavel' } });
    fireEvent.change(within(hearth).getByLabelText(/^By the fact they tell/), { target: { value: 'fact:marks' } });
    expect((kept() as typeof STORY[])[0].pieces[1].sources).toEqual([{ kind: 'person', id: 'npc:pavel', fact: 'fact:marks' }]);
  });

  it('writes the sets that are enough and what comes of it', () => {
    const kept = edit('old_stories', { old_stories: [STORY] });
    fireEvent.change(screen.getByLabelText(/^Piece ids/), { target: { value: 'hearth, letter' } });
    fireEvent.change(screen.getByLabelText('What comes of it'), { target: { value: 'fact' } });
    fireEvent.change(screen.getByLabelText(/^The fact it sets/), { target: { value: 'boat_known' } });
    const [story] = kept() as typeof STORY[];
    expect(story.enough).toEqual([['hearth', 'letter']]);
    expect(story.comes_of_it).toEqual([{ kind: 'fact', fact: 'boat_known' }]);
  });
});

it('says what the checks found, by name and in their own words', () => {
  expect(describeFinding('play_section_bad_text:texts:text:x is read by nothing', name)).toBe('A text: text:x is read by nothing');
  expect(describeFinding('play_section_bad_hidden_place:locations:place:mill: it has no roads: nobody could find it', name))
    .toBe('The hidden place The Mill: it has no roads: nobody could find it');
  expect(describeFinding('play_section_bad_story:old_stories:story:boat: it could be lost for good', name)).toBe('The old story story:boat: it could be lost for good');
  expect(describeFinding('play_section_left_to_nobody:locations:place:mill', name)).toMatch(/^Somebody left The Mill, .*a note/);
});
