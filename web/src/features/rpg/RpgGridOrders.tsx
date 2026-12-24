/** What the player may do on the tactical grid beside walking and striking (docs/rpg/design/fight-tactics.md, 15): tell a
 * chosen companion where to stand and whom to go for, and aim a power of the hero's own. One at a time, so that no click
 * can mean two things; the squares and the people marked are the server's word. */
import { useState } from 'react';
import { pointsWords, pricePointer } from './RpgActionPoints';
import { cellKey, type RpgGridPoint, type RpgGridPower, type RpgGridTactical } from './rpgTacticalGridModel';

type Command = (command: string, card: Record<string, unknown>) => void;

/** Whom the player is telling what to do, or the power they are aiming, for as long as this turn of theirs lasts. */
export interface RpgGridMode {
  kind: 'companion' | 'power';
  id: string;
  round: number;
  /** The one a power is aimed at. */
  target: string;
}

export function useRpgGridMode(tactical: RpgGridTactical, ready: boolean) {
  const [mode, setMode] = useState<RpgGridMode | null>(null);
  const round = tactical.round ?? 0;
  const live = mode && ready && tactical.combat_active && tactical.your_turn && mode.round === round ? mode : null;
  const member = live?.kind === 'companion' ? tactical.party?.find((one) => one.actor_id === live.id) ?? null : null;
  const power = live?.kind === 'power' ? tactical.powers?.find((one) => one.id === live.id) ?? null : null;
  return {
    member,
    power,
    target: power ? live?.target ?? '' : '',
    /** Lets go of whoever or whatever was chosen; whether there was anything. */
    end: () => {
      setMode(null);
      return Boolean(member || power);
    },
    /** Chooses one of the party, or lets go of them when they were the one chosen. */
    companion: (id: string) => setMode(member?.actor_id === id ? null : { kind: 'companion', id, round, target: '' }),
    aim: (id: string) => setMode({ kind: 'power', id, round, target: '' }),
    aimAt: (target: string) => setMode((now) => (now?.kind === 'power' ? { ...now, target } : now)),
  };
}

/** The order to hold a square, sent as a companion's order is from a card: nobody reads it. */
export function holdHere(onCommand: Command, companionId: string, name: string, cell: RpgGridPoint) {
  onCommand(`${name}, hold that spot.`, { family: 'order', target_id: companionId, slots: { order: 'stay', square: cellKey(cell) } });
}

interface OrdersProps {
  companionId: string;
  name: string;
  /** Out of the hero's sight: chosen from the list of who is here, and not on the grid. */
  unseen: boolean;
  holds: number;
  foes: { id: string; name: string }[];
  onCommand: Command;
  onDone: () => void;
}

/** The chosen companion and what they may be told. */
export function RpgGridOrders({ companionId, name, unseen, holds, foes, onCommand, onDone }: OrdersProps) {
  const tell = (words: string, order: string, target = '') => onCommand(`${name}, ${words}`, {
    family: 'order', target_id: companionId, ...(target ? { second_target_id: target } : {}), slots: { order },
  });
  return (
    <section className="rpg-grid-orders" aria-label={`Orders for ${name}`}>
      <strong>{name}{unseen ? ' (out of your sight)' : ''}</strong>
      <button type="button" className="rpg-grid-action" onClick={() => tell('follow me.', 'follow')}>Follow me</button>
      <button type="button" className="rpg-grid-action" onClick={() => tell('guard me.', 'guard')}>Guard me</button>
      {foes.map((foe) => (
        <button type="button" className="rpg-grid-action" key={foe.id} onClick={() => tell(`go round ${foe.name}.`, 'flank', foe.id)}>
          Go round {foe.name}
        </button>
      ))}
      <button type="button" className="rpg-grid-action" onClick={onDone}>Done</button>
      <small>{holds ? 'Choose a marked square for them to hold.' : 'There is no square you could send them to hold.'}</small>
    </section>
  );
}

/** "Use a power": the hero's own that are aimed on the grid, each at its price. */
export function RpgGridPowers({ powers, busy, onAim }: { powers: RpgGridPower[]; busy: boolean; onAim: (id: string) => void }) {
  if (!powers.length) return null;
  return (
    <div className="rpg-grid-acts" role="group" aria-label="Use a power">
      {powers.map((power) => (
        <button type="button" className="rpg-grid-action" disabled={busy} key={power.id}
          aria-label={`Aim ${power.name}, ${pointsWords(power.price)}`}
          onClick={() => onAim(power.id)} {...pricePointer(power.price)}>
          {power.name}… · {power.price}
        </button>
      ))}
    </div>
  );
}

interface AimProps {
  power: RpgGridPower;
  /** Whom it reaches, by the server's word; undefined until that has come. */
  reaches: { id: string; name: string }[] | undefined;
  target: string;
  playerActorId: string;
  onTarget: (id: string) => void;
  onCommand: Command;
  onCancel: () => void;
}

/** The power being aimed: whom it may be used on, and "Use it here". Nothing is spent before that. */
export function RpgGridAim({ power, reaches, target, playerActorId, onTarget, onCommand, onCancel }: AimProps) {
  const chosen = reaches?.find((one) => one.id === target);
  const use = () => {
    if (!chosen) return;
    const own = chosen.id === playerActorId;
    onCommand(own ? `I use ${power.name} on myself.` : `I use ${power.name} on ${chosen.name}.`, {
      family: 'ability', target_id: power.id, ...(own ? {} : { second_target_id: chosen.id }),
    });
  };
  return (
    <section className="rpg-grid-orders" aria-label={`Aiming ${power.name}`}>
      <strong>{power.name}</strong>
      {reaches?.map((one) => (
        <button type="button" className="rpg-grid-action" aria-pressed={one.id === target} key={one.id} onClick={() => onTarget(one.id)}>{one.name}</button>
      ))}
      <button type="button" className="rpg-grid-action" disabled={!chosen} onClick={use} {...pricePointer(power.price)}>Use it here · {power.price}</button>
      <button type="button" className="rpg-grid-action" onClick={onCancel}>Cancel</button>
      <small>{!reaches ? 'Looking whom it reaches…' : reaches.length ? 'Choose one of those it reaches.' : 'It reaches nobody from where you stand.'}</small>
    </section>
  );
}
