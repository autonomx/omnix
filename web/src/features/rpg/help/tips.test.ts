import { afterEach, describe, expect, it } from 'vitest';
import {
  beginTips, changeTips, resetTipsForTests, setTips, tipClosed, tipShown, turnTold, type TipId, type TipsMemory, type TurnTold,
} from './tips';

const FRESH: TipsMemory = { on: true, seen: [], waiting: [], current: null, turn: null };
const told = (last: string, moments: TipId[] = [], more: Partial<TurnTold> = {}): TurnTold => ({
  campaign: 'c1', last, known: ['t1', 't2', 't3', 't4', 't5', 't6'], moments, fits: () => true, ...more,
});
const shown = (memory: TipsMemory) => (memory.current ? tipShown(memory, memory.current.id) : memory);
const kept = () => JSON.parse(window.localStorage.getItem('omnix:rpg:tips') ?? 'null') as TipsMemory;

afterEach(resetTipsForTests);

describe('which tip a turn shows', () => {
  it('shows one a turn, the fight first, and the others with the turns after it', () => {
    let memory = turnTold(FRESH, told('t1', ['type', 'pack', 'roll', 'undo', 'fight']));
    const order: (TipId | undefined)[] = [];
    for (const turn of ['t2', 't3', 't4', 't5', 't6']) {
      order.push(memory.current?.id);
      memory = turnTold(shown(memory), told(turn, ['roll', 'type']));
    }
    expect(order).toEqual(['fight', 'undo', 'roll', 'pack', 'type']);
    expect(memory.current).toBeNull();
    expect(memory.seen).toHaveLength(5);
  });

  it('keeps the undo tip for the next turn that goes badly', () => {
    const good = { fits: (id: TipId) => id !== 'undo' };
    const fought = shown(turnTold(FRESH, told('t1', ['fight', 'undo'])));
    const after = turnTold(fought, told('t2', ['roll'], good));
    expect(after).toMatchObject({ current: { id: 'roll' }, waiting: ['undo'] });
    expect(turnTold(shown(after), told('t3', [], good)).current).toBeNull();
    expect(turnTold(shown(after), told('t3', ['undo'])).current?.id).toBe('undo');
  });

  it('brings nothing more in the turn whose tip was closed', () => {
    const closed = tipClosed(shown(turnTold(FRESH, told('t1', ['roll', 'type']))));
    expect(turnTold(closed, told('t1', ['roll', 'type']))).toBe(closed);
    expect(turnTold(closed, told('t2')).current?.id).toBe('type');
  });

  it('keeps a tip nobody saw for a later turn', () => {
    const next = turnTold(turnTold(FRESH, told('t1', ['pack'])), told('t2', ['roll']));
    expect(next.current?.id).toBe('roll');
    expect(next.seen).toEqual([]);
    expect(turnTold(shown(next), told('t3')).current?.id).toBe('pack');
  });

  it('gives way to a better one of the same turn only before it was shown', () => {
    const first = turnTold(FRESH, told('t1', ['type']));
    const late = told('t1', ['fight', 'type']);
    expect(turnTold(first, late).current?.id).toBe('fight');
    expect(turnTold(shown(first), late)).toMatchObject({ current: { id: 'type' }, waiting: ['fight'] });
  });

  it('holds the fight back once the fight is over, until the next one', () => {
    const peace = { fits: (id: TipId) => id !== 'fight' };
    const waiting: TipsMemory = { ...FRESH, waiting: ['fight'] };
    const inPeace = turnTold(waiting, told('t1', ['pack'], peace));
    expect(inPeace.current?.id).toBe('pack');
    const still = turnTold(shown(inPeace), told('t2', [], peace));
    expect(still.current).toBeNull();
    expect(turnTold(still, told('t3', ['fight'])).current?.id).toBe('fight');
  });

  it('does not count a turn taken back as a turn, and takes an undo as the undo tip read', () => {
    const roll = shown(turnTold(FRESH, told('t2', ['roll', 'pack'])));
    const back = turnTold(roll, told('t1', [], { known: ['t1'] }));
    expect(back.current?.id).toBe('roll');
    expect(back.waiting).toEqual(['pack']);

    const undone = turnTold(shown(turnTold(FRESH, told('t2', ['undo', 'pack']))), told('t1', [], { known: ['t1'] }));
    expect(undone).toMatchObject({ current: null, seen: ['undo'], waiting: ['pack'] });
  });

  it('shows another campaign no tip already seen', () => {
    const memory = turnTold(shown(turnTold(FRESH, told('t1', ['roll']))), told('x1', ['roll', 'type'], { campaign: 'c2' }));
    expect(memory).toMatchObject({ current: { id: 'type' }, seen: ['roll'] });
  });
});

describe('what the browser keeps', () => {
  it('starts the tips only for somebody without a campaign, and asks once', () => {
    beginTips(true);
    expect(kept().on).toBe(false);
    beginTips(false);
    expect(kept().on).toBe(false);
    resetTipsForTests();
    beginTips(false);
    expect(kept().on).toBe(true);
  });

  it('keeps what waits over a reload, and starts anew when asked', () => {
    setTips(true);
    changeTips((memory) => shown(turnTold(memory, told('t1', ['fight', 'roll', 'pack']))));
    expect(kept()).toMatchObject({ current: { id: 'fight', shown: true }, waiting: ['roll', 'pack'] });
    changeTips((memory) => turnTold(memory, told('t2')));
    expect(kept()).toMatchObject({ seen: ['fight'], current: { id: 'roll' }, waiting: ['pack'] });
    setTips(true);
    expect(kept()).toEqual(FRESH);
  });

  it('reads what another tab wrote, and nothing it does not know', () => {
    setTips(true);
    window.localStorage.setItem('omnix:rpg:tips', JSON.stringify({ on: true, seen: ['roll', 'nonsense'], waiting: 3 }));
    changeTips((memory) => turnTold(memory, told('t1', ['roll', 'pack'])));
    expect(kept()).toMatchObject({ seen: ['roll'], current: { id: 'pack' }, waiting: [] });
  });
});
