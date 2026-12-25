/** The fight as the campaign holds it (its combat state): who stands, at what health, and whose turn it is. */

import { creatureLookOf } from './figures/CreatureFigure';
import type { CreatureLook } from './figures/creatureParts';
import { personLookOf, type PersonLook } from './figures/PersonFigure';
import { habitWords } from './rpgHabits';

/** How a fighter looks (docs/rpg/design/looks.md): a creature's card, or a person's bust; seeded as elsewhere. */
export type RpgFighterFigure = { kind: 'creature'; look: CreatureLook; seed: string } | { kind: 'person'; look: PersonLook; seed: string };

export interface RpgFighterPreview {
  id: string;
  name: string;
  side: 'party' | 'enemy';
  hp: number;
  maxHp: number;
  /** Health left, 0-100. */
  percent: number;
  down: boolean;
  current: boolean;
  conditions: string[];
  /** A foe's power being gathered, let loose on its next turn (powers.md, 7). */
  gathering?: string;
  /** How a foe fights, once the hero has seen it (fight-tactics.md, 15). */
  habit?: string;
  figure?: RpgFighterFigure;
}

export interface RpgFightPreview {
  round: number;
  yourTurn: boolean;
  currentName: string;
  /** The hero's points this turn (action-points.md): what is left, of how many. Only on their turn. */
  points?: { left: number; most: number };
  /** What the hero's weapon has left to shoot ("Arrows · 14"), and whether that is few (ammunition.md, 9). */
  ammunition?: { text: string; low: boolean };
  /** Everyone in the fight, in its turn order. */
  fighters: RpgFighterPreview[];
}

function record(value: unknown): Record<string, unknown> {
  return value && typeof value === 'object' && !Array.isArray(value) ? (value as Record<string, unknown>) : {};
}

function number(value: unknown): number {
  return typeof value === 'number' && Number.isFinite(value) ? value : 0;
}

function figureOf(id: string, row: Record<string, unknown>): RpgFighterFigure | undefined {
  if (row.side === 'enemy' || row.summoned_by || row.animal) {
    const look = creatureLookOf(row.look);
    // seeded by its definition, as its bestiary card is, so a creature looks the same in both
    return look ? { kind: 'creature', look, seed: typeof row.definition_id === 'string' && row.definition_id ? row.definition_id : id } : undefined;
  }
  const look = personLookOf(row.look);
  return look ? { kind: 'person', look, seed: id } : undefined;
}

/** What a condition does to its holder, in a word or two (docs/rpg/design/powers.md, section 5). */
const CONDITIONS: Record<string, string> = {
  slowed: 'fewer action points', dimmed: 'hits less often', off_guard: 'easier to hit', pinned: "can't move",
  silenced: 'no powers', stunned: 'loses its turn',
};

/** One condition as the fight's row shows it: its name, what it does, and the turns it has left. */
function conditionWords(effect: unknown): string {
  const row = record(effect);
  if (typeof row.label === 'string' && row.label) return row.label; // an illness or an injury, in the world's words
  const kind = String(row.kind ?? row.name ?? (typeof effect === 'string' ? effect : ''));
  const turns = number(row.duration_turns);
  const does = CONDITIONS[kind] ?? (['burning', 'bleeding', 'poisoned'].includes(kind) && number(row.magnitude) > 0
    ? `loses ${number(row.magnitude)} a turn` : '');
  const told = [does, turns > 0 ? `${turns} ${turns === 1 ? 'turn' : 'turns'}` : ''].filter(Boolean).join(', ');
  return kind ? `${kind.replaceAll('_', ' ')}${told ? ` (${told})` : ''}` : '';
}

/** The fight on, or ``null`` when there is none. ``heroName`` names the hero (the fight calls them "You"). */
export function buildRpgFight(session: unknown, heroName: string): RpgFightPreview | null {
  const combat = record(record(record(session).simulation_state).combat_state);
  if (combat.active !== true) return null;
  const participants = record(combat.participants);
  const current = typeof combat.current_actor_id === 'string' ? combat.current_actor_id : '';
  const order = (Array.isArray(combat.initiative_order) ? combat.initiative_order : [])
    .map((row) => String(record(row).actor_id ?? ''))
    .filter((id) => id in participants);
  const ids = [...order, ...Object.keys(participants).filter((id) => !order.includes(id))];
  const fighters = ids.map((id): RpgFighterPreview => {
    const row = record(participants[id]);
    const hp = Math.max(0, number(row.hp));
    const maxHp = Math.max(hp, number(row.max_hp), 1);
    const conditions = [
      ...(Array.isArray(row.status_effects) ? row.status_effects : []),
      ...(Array.isArray(row.conditions) ? row.conditions : []),
    ]
      .map(conditionWords)
      .concat(number(row.corroded) > 0 ? [`armour −${number(row.corroded)} until the fight ends`] : [])
      .concat(row.reacted === true ? ['no reaction until its turn'] : [])
      .filter(Boolean);
    const gathering = hp > 0 ? String(record(row.preparing).name ?? '') : '';
    const habit = row.side === 'enemy' ? habitWords(row.habit) : '';
    const figure = figureOf(id, row);
    return {
      id,
      ...(figure ? { figure } : {}),
      // of two foes of one name, which one the telling means
      name: id === 'player' ? heroName || 'You' : `${String(row.name ?? id)}${typeof row.which === 'string' && row.which ? ` (${row.which})` : ''}`,
      side: row.side === 'enemy' ? 'enemy' : 'party',
      hp,
      maxHp,
      percent: Math.round((hp / maxHp) * 100),
      // out of the fight: beaten, fled, surrendered, or a member who left the party mid-fight
      down: hp <= 0 || ['defeated', 'fled', 'yielded', 'left'].includes(String(row.status)),
      current: id === current,
      conditions: [...new Set(conditions)],
      ...(gathering ? { gathering } : {}),
      ...(habit ? { habit } : {}),
    };
  });
  const turn = record(combat.hero_turn);
  const shots = record(record(session).ammunition);
  const most = number(turn.max_points);
  return {
    round: Math.max(1, number(combat.round)),
    ...(current === 'player' && most > 0 ? { points: { left: number(turn.points_left), most } } : {}),
    ...(typeof shots.text === 'string' && shots.text ? { ammunition: { text: shots.text, low: shots.low === true } } : {}),
    yourTurn: current === 'player',
    currentName: fighters.find((fighter) => fighter.current)?.name ?? '',
    fighters,
  };
}
