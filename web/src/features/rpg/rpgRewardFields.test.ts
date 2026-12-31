import { describe, expect, it } from 'vitest';

import { describeFinding, effectRow, storedEffect } from './rpgPlaySectionFields';
import { PROMISES, promiseText, questsToDraft, withRewards } from './rpgRewardFields';

const name = (id: unknown) => ({ 'quest:a': 'The Mill', 'quest:a:b': 'The Weir', 'npc:bran': 'Bran' })[String(id)] ?? String(id);
const field = (key: string) => PROMISES.fields.find((one) => one.key === key)!;

describe('what a quest’s rewards are, in the world editor', () => {
  it('drops what the new kind doesn’t say when the kind changes, and keeps the line and whom it is for', () => {
    const row = { line: 'Bran’s trust', kind: 'standing', person: 'npc:bran', by: 5, ending: 'told' };
    expect(field('kind').edit!(row, 'story')).toEqual({ line: 'Bran’s trust', kind: 'story', ending: 'told' });
    expect(field('kind').edit!({ line: 'A pass', kind: 'item', item: 'item:pass' }, 'right')).toEqual({ line: 'A pass', kind: 'right', item: 'item:pass' });
  });

  it('counts ways from one for the author and from nothing for the game', () => {
    const row = field('step').edit!({ line: 'x', kind: 'story' }, 'step-2');
    expect([row.way, field('way').read!(row)]).toEqual([0, 1]);
    expect(field('way').edit!(row, 2).way).toBe(1);
    expect(field('step').edit!(row, '').way).toBeNull();
  });

  it('says what each is', () => {
    expect(promiseText({ kind: 'item', thing: { name: 'Mill key' }, quantity: 2 }, name)).toBe('2 × Mill key');
    expect(promiseText({ kind: 'standing', person: 'npc:bran', by: -3 }, name)).toBe('Bran -3');
    expect(promiseText({ kind: 'story' }, name)).toBe('only said');
    const sets = [{ fact: 'reward:q:1', told: 'The beat quickens.' }, { fact: 'reward:q:2', told: '' }];
    expect(promiseText({ kind: 'knowledge', fact: 'reward:q:1' }, name, sets)).toBe('learned: The beat quickens.');
    expect(promiseText({ kind: 'right', fact: 'reward:q:2' }, name, sets)).toBe('a right: what comes of it is below');
    expect(promiseText({ kind: 'world', fact: 'reward:q:2' }, name)).toBe('the world changes: reward:q:2');
  });

  it('asks only for the quests nobody has said it of yet, whose ids and lines hold colons', () => {
    const findings = ['play_section_unkinded_reward:quests:quest:a:b:A line: with one', 'play_section_nothing_real:quests:quest:a',
      'play_section_unknown_item:quests:quest:a'];
    const ids = ['quest:a', 'quest:a:b'];
    expect(questsToDraft(findings, ids, { quests: [] } as never)).toEqual(['quest:a:b', 'quest:a']);
    const draft = { quests: [{ id: 'quest:a:b', promises: [{ line: 'A  LINE: with one', kind: 'story' }] }, { id: 'quest:a', promises: [{ line: 'x', kind: 'story' }] }] };
    expect(questsToDraft(findings, ids, draft as never)).toEqual(['quest:a']);
    expect(describeFinding(findings[0], name)).toBe('The Weir promises “A line: with one”, and nobody has said what that is');
    expect(describeFinding('play_section_bad_promise:quests:quest:a: “A pass” opens nothing', name)).toBe('The Mill: “A pass” opens nothing');
  });

  it('puts a proposal beside what the quest and the world say already', () => {
    const draft = { quests: [{ id: 'quest:a', steps: [1], promises: [{ line: 'x' }], sets: [{ fact: 'one' }] }], fact_effects: [{ when: {} }] };
    const next = withRewards(draft as never, { quest_id: 'quest:a', promises: [{ line: 'y' }], sets: [{ fact: 'two' }], fact_effects: [{ when: { two: true } }] } as never, () => ({}));
    expect(next.quests).toEqual([{ id: 'quest:a', steps: [1], promises: [{ line: 'x' }, { line: 'y' }], sets: [{ fact: 'one' }, { fact: 'two' }] }]);
    expect((next as unknown as { fact_effects: unknown[] }).fact_effects).toHaveLength(2);
  });

  it('keeps how long an offer is free and which pressure moves, through the form and back', () => {
    for (const effect of [{ when: { a: true }, waive: { provider: 'npc:bran', offer: 'bed', why: 'the mill', days: 7 }, told: '' },
      { when: { a: true }, pressure: { id: 'flood', delta: -5 }, told: 'The water falls.' }]) {
      expect(storedEffect(effectRow(effect))).toEqual(effect);
    }
  });
});
