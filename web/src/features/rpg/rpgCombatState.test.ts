import { describe, expect, it } from 'vitest';
import { buildRpgFight } from './rpgCombatState';

const session = (combat: Record<string, unknown>) => ({ simulation_state: { combat_state: combat } });

const FIGHT = {
  active: true,
  round: 2,
  current_actor_id: 'enemy:creature-echo-wolf:1',
  initiative_order: [{ actor_id: 'enemy:creature-echo-wolf:1' }, { actor_id: 'player' }, { actor_id: 'npc:liora-fen' }],
  participants: {
    player: { side: 'party', name: 'You', hp: 80, max_hp: 100, status_effects: [] },
    'npc:liora-fen': { side: 'party', name: 'Liora Fen', hp: 0, max_hp: 16, status: 'defeated' },
    'enemy:creature-echo-wolf:1': { side: 'enemy', name: 'Echo Wolf', hp: 4, max_hp: 10, status_effects: [{ kind: 'hindered' }] },
  },
};

describe('the fight on the play screen', () => {
  it('reads the fight as the campaign holds it: its turn order, health and whose turn it is', () => {
    const fight = buildRpgFight(session(FIGHT), 'Wren');

    expect(fight).toMatchObject({ round: 2, yourTurn: false, currentName: 'Echo Wolf' });
    expect(fight?.fighters.map((fighter) => [fighter.name, fighter.side, fighter.hp, fighter.maxHp, fighter.down])).toEqual([
      ['Echo Wolf', 'enemy', 4, 10, false],
      ['Wren', 'party', 80, 100, false],
      ['Liora Fen', 'party', 0, 16, true],
    ]);
    expect(fight?.fighters[0]).toMatchObject({ current: true, percent: 40, conditions: ['hindered'] });
  });

  it("carries each fighter's look: a creature's seeded by its definition, as in the bestiary, a person's by their id", () => {
    const participants = {
      player: { ...FIGHT.participants.player, look: { style: 'village', outfit: 'hunter' } },
      'npc:liora-fen': { ...FIGHT.participants['npc:liora-fen'], look: { plan: 'quadruped' } },
      'enemy:creature-echo-wolf:1': { ...FIGHT.participants['enemy:creature-echo-wolf:1'], definition_id: 'creature:echo-wolf',
        look: { style: 'village', plan: 'quadruped', build: 'lean' } },
    };
    const [wolf, hero, liora] = buildRpgFight(session({ ...FIGHT, participants }), 'Wren')?.fighters ?? [];

    expect(wolf.figure).toMatchObject({ kind: 'creature', seed: 'creature:echo-wolf', look: { plan: 'quadruped', build: 'lean' } });
    expect(hero.figure).toMatchObject({ kind: 'person', seed: 'player', look: { outfit: 'hunter' } });
    expect(liora.figure).toBeUndefined(); // a person's slot given no person's look draws nothing
  });

  it('shows one who surrendered, or a member who left the party mid-fight, as out of it', () => {
    const participants = {
      ...FIGHT.participants,
      'npc:liora-fen': { side: 'party', name: 'Liora Fen', hp: 12, max_hp: 16, status: 'left' },
      'enemy:creature-echo-wolf:1': { side: 'enemy', name: 'Echo Wolf', hp: 4, max_hp: 10, status: 'yielded' },
    };
    const fight = buildRpgFight(session({ ...FIGHT, participants }), 'Wren');

    expect(fight?.fighters.map((fighter) => [fighter.name, fighter.down])).toEqual([
      ['Echo Wolf', true],
      ['Wren', false],
      ['Liora Fen', true],
    ]);
  });

  it('words a condition as the campaign does, by its kind only when it has no words', () => {
    const participants = { ...FIGHT.participants, player: { ...FIGHT.participants.player,
      status_effects: [{ kind: 'injury', label: 'hurt with a broken arm' }, { kind: 'hindered' }] } };
    const hero = buildRpgFight(session({ ...FIGHT, participants }), 'Wren')?.fighters.find((fighter) => fighter.name === 'Wren');
    expect(hero?.conditions).toEqual(['hurt with a broken arm', 'hindered']);
  });

  it('counts what the weapon in hand has left to shoot', () => {
    const shots = (ammunition: unknown) => buildRpgFight({ ...session(FIGHT), ammunition }, 'Wren')?.ammunition;
    expect(shots({ text: 'Arrows · 4', left: 4, low: true })).toEqual({ text: 'Arrows · 4', low: true });
    expect(shots({})).toBeUndefined();
  });

    it('shows no fight when none is on', () => {
    expect(buildRpgFight(session({ ...FIGHT, active: false }), 'Wren')).toBeNull();
    expect(buildRpgFight(undefined, 'Wren')).toBeNull();
  });
});
