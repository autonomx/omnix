/**
 * The first campaign's tips (after-hollowmere-plan.md, 9): what each says, which one a turn shows, and what this
 * browser remembers of them for every campaign. Nothing here is a turn, asks a model or is kept in the campaign.
 */
import { useSyncExternalStore } from 'react';

/** The order one is chosen in when a turn brings several: what the player needs soonest goes first. */
export const TIP_ORDER = ['fight', 'undo', 'roll', 'pack', 'type'] as const;
export type TipId = typeof TIP_ORDER[number];

export const TIPS: Readonly<Record<TipId, string>> = {
  type: 'You can type anything, in your own words. Ask, offer, argue or joke: the people here answer as themselves.',
  pack: 'What you pick up goes into your Inventory. Open an item there to read it, use it or put it down.',
  roll: 'The big number is the die. Your skill is added to it, and the sum is held against the number beside it.',
  fight: 'In a fight your turn is paid for in action points, and each step and blow says its price. Say “I end my turn” to let the others act; talking and running are allowed too.',
  undo: 'That went badly, and you can take it back. The ↶ button beside the box undoes your last turn.',
};

export interface TipsMemory {
  on: boolean;
  /** Tips that were on the screen: they don't come again. */
  seen: TipId[];
  /** Tips whose moment came while another was shown. */
  waiting: TipId[];
  current: { id: TipId; shown: boolean } | null;
  /** The turn last looked at; `answered` once its tip was closed: the next one comes with the next turn. */
  turn: { campaign: string; last: string; answered: boolean } | null;
}

export interface TurnTold {
  campaign: string;
  /** The turn told last, by its interaction; '' before the first. */
  last: string;
  /** Every turn the story holds. A kept turn that isn't there was taken back. */
  known: readonly string[];
  moments: readonly TipId[];
  /** Whether a tip still fits where the hero stands. */
  fits: (id: TipId) => boolean;
}

const best = (ids: readonly TipId[], fits: TurnTold['fits']) => TIP_ORDER.find((id) => ids.includes(id) && fits(id));

/**
 * What the memory is once `told` is on the screen. One tip a turn: the one before it ends (seen, if it was shown), and
 * the first that fits takes its place. Asking twice about the same turn changes nothing, so a turn whose campaign is
 * read a moment after its story can be looked at again; a tip not yet shown gives way to a better one.
 */
export function turnTold(memory: TipsMemory, told: TurnTold): TipsMemory {
  if (!memory.on) return memory;
  const { campaign, fits, known, last, moments } = told;
  const kept = memory.turn;
  let { current, seen, turn, waiting } = memory;
  if (!kept || kept.campaign !== campaign || kept.last !== last) {
    const isTakenBack = kept?.campaign === campaign && kept.last !== '' && !known.includes(kept.last);
    turn = { campaign, last, answered: isTakenBack && kept.answered };
    if (current && isTakenBack && current.id === 'undo') {  // they found it
      seen = [...seen, 'undo'];
      current = null;
      turn.answered = true;
    } else if (current && !isTakenBack) {
      if (current.shown) seen = [...seen, current.id];
      else waiting = [...waiting, current.id];
      current = null;
    }
  }
  const news = moments.filter((id) => !seen.includes(id) && !waiting.includes(id) && current?.id !== id);
  if (news.length) waiting = [...waiting, ...news];
  if (!turn?.answered && !current?.shown) {
    const candidates = current ? [current.id, ...waiting] : waiting;
    const next = best(candidates, fits);
    if (next !== current?.id) {
      waiting = candidates.filter((id) => id !== next);
      current = next ? { id: next, shown: false } : null;
    }
  }
  const isSame = current === memory.current && seen === memory.seen && turn === kept && waiting === memory.waiting;
  return isSame ? memory : { on: true, seen, waiting, current, turn };
}

/** The tip has been on the screen. */
export function tipShown(memory: TipsMemory, id: TipId): TipsMemory {
  if (memory.current?.id !== id || memory.current.shown) return memory;
  return { ...memory, current: { id, shown: true } };
}

/** Got it. */
export function tipClosed(memory: TipsMemory): TipsMemory {
  if (!memory.current) return memory;
  return {
    ...memory, seen: [...memory.seen, memory.current.id], current: null,
    turn: memory.turn && { ...memory.turn, answered: true },
  };
}

const KEY = 'omnix:rpg:tips';
const OFF: TipsMemory = { on: false, seen: [], waiting: [], current: null, turn: null };
const FRESH: TipsMemory = { ...OFF, on: true };

// Kept on the page too: where storage fails (a private window) the tips last the page.
let raw: string | null = null;
let held: TipsMemory | null = null;
const listeners = new Set<() => void>();

const tipIds = (value: unknown): TipId[] => TIP_ORDER.filter((id) => Array.isArray(value) && value.includes(id));

function parsed(text: string): TipsMemory | null {
  try {
    const kept = JSON.parse(text) as Partial<TipsMemory> | null;
    if (!kept || typeof kept !== 'object' || typeof kept.on !== 'boolean') return null;
    const [id] = tipIds([kept.current?.id]);
    const { campaign, last, answered } = kept.turn ?? {};
    return {
      on: kept.on, seen: tipIds(kept.seen), waiting: tipIds(kept.waiting),
      current: id ? { id, shown: kept.current?.shown === true } : null,
      turn: typeof campaign === 'string' && typeof last === 'string' ? { campaign, last, answered: answered === true } : null,
    };
  } catch {
    return null;
  }
}

function read(): TipsMemory | null {
  let text: string | null;
  try {
    text = window.localStorage.getItem(KEY);
  } catch {
    return held;
  }
  if (text !== null && text !== raw) {
    raw = text;
    held = parsed(text);
  }
  return held;
}

function keep(memory: TipsMemory): void {
  held = memory;
  raw = JSON.stringify(memory);
  try {
    window.localStorage.setItem(KEY, raw);
  } catch {
    // a private window
  }
  for (const listener of listeners) listener();
}

export function changeTips(change: (memory: TipsMemory) => TipsMemory): void {
  const before = read() ?? OFF;
  const after = change(before);
  if (after !== before) keep(after);
}

/** What the title screen found, the first time: tips are for somebody who has no campaign yet (Q-1144). */
export function beginTips(hasCampaigns: boolean): void {
  if (!read()) keep(hasCampaigns ? OFF : FRESH);
}

/** Off for good, or every tip again from the start. */
export function setTips(on: boolean): void {
  keep(on ? FRESH : OFF);
}

function subscribe(listener: () => void): () => void {
  listeners.add(listener);
  window.addEventListener('storage', listener);
  return () => {
    listeners.delete(listener);
    window.removeEventListener('storage', listener);
  };
}

export function useTipsMemory(): TipsMemory {
  return useSyncExternalStore(subscribe, () => read() ?? OFF);
}

export function resetTipsForTests(): void {
  raw = null;
  held = null;
  window.localStorage.removeItem(KEY);
}
