import { act, fireEvent, render, screen } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { resetRpgDiceForTests, RpgDiceTray } from '../RpgDice';
import { beginRpgTurnUiSubmission, completeRpgTurnUiSubmission, resetRpgTurnUiStoreForTests } from '../rpgTurnUiStore';
import type { RpgTurnResponseV2 } from '../rpgTurnEntries';
import type { RpgPlay } from '../useRpgPlay';
import { RpgTips } from './RpgTipCard';
import { TipsChoice } from './TipsChoice';
import { resetTipsForTests, setTips, TIPS } from './tips';

interface Scene { turns?: string[]; people?: string[]; fight?: boolean; waiting?: boolean; reading?: boolean; hardcore?: boolean; covered?: boolean }

function play({ covered, fight, hardcore, people = [], reading, turns = [], waiting }: Scene) {
  return {
    fight: fight ? {} : null,
    reads: { isLoaded: true, isReading: Boolean(reading), session: hardcore ? { hardcore } : {} },
    screen: { isNarrow: true, openPanel: covered ? 'pack' : null },
    sessionId: 's1', state: { here: { people } },
    story: turns.map((interactionId) => ({ interactionId })), turn: { isWaiting: Boolean(waiting) },
  } as unknown as RpgPlay;
}

const roll = { label: 'Climbing', low: 1, high: 20, natural: 4, bonus: 1, total: 5, against: 12, result: 'failure' };

/** A turn told, as the game's answer gives it. */
function turnComes(id: string, presentation: Record<string, unknown> = {}, more: Record<string, unknown> = {}) {
  beginRpgTurnUiSubmission({ sessionId: 's1', submissionId: `submit:${id}`, command: 'I climb the wall' });
  completeRpgTurnUiSubmission({
    sessionId: 's1', submissionId: `submit:${id}`,
    payload: { interaction_id: id, visible_response: { narration: 'You climb.' }, outcome: { presentation }, ...more } as unknown as RpgTurnResponseV2,
  });
}

const tip = () => screen.queryByRole('region', { name: 'Tip' });
const press = (name: string) => fireEvent.click(screen.getByRole('button', { name }));

beforeEach(() => {
  vi.useFakeTimers();
  setTips(true);
});

afterEach(() => {
  vi.useRealTimers();
  resetTipsForTests();
  resetRpgTurnUiStoreForTests();
  resetRpgDiceForTests();
});

describe('RpgTips', () => {
  it('says anything can be typed when somebody is near, without taking the cursor', () => {
    const { rerender } = render(<RpgTips play={play({})} />);
    expect(tip()).toBeNull();
    rerender(<RpgTips play={play({ people: ['Bran'] })} />);
    expect(tip()).toHaveTextContent(TIPS.type);
    expect(screen.getByRole('status')).toHaveTextContent(TIPS.type);
    expect(document.body).toHaveFocus();
    press('Got it');
    expect(tip()).toBeNull();
  });

  it('keeps for later a tip there is no room for, and does not count it as seen', () => {
    const { rerender } = render(<RpgTips hasNoRoom play={play({ people: ['Bran'] })} />);
    act(() => { vi.advanceTimersByTime(5_000); });
    expect(tip()).toBeNull();
    expect(screen.getByRole('status')).toBeEmptyDOMElement();
    rerender(<RpgTips play={play({ people: ['Bran'] })} />);
    expect(tip()).toHaveTextContent(TIPS.type);
  });

  it('shows nothing where the tips are off, and turns them off for good', () => {
    const { unmount } = render(<RpgTips play={play({ people: ['Bran'] })} />);
    press('No more tips');
    expect(tip()).toBeNull();
    unmount();
    render(<RpgTips play={play({ people: ['Bran'], turns: ['t1'] })} />);
    expect(tip()).toBeNull();
  });

  it('waits for the storyteller, the dice and the campaign, then shows one', () => {
    turnComes('t1', { rolls: [roll], facts: [{ kind: 'item', tone: 'gain', text: 'Rope' }] });
    const fight = { turns: ['t1'], fight: true };
    const { rerender } = render(<RpgTips play={play({ ...fight, waiting: true })} />);
    expect(tip()).toBeNull();
    rerender(<RpgTips play={play(fight)} />);
    expect(tip()).toBeNull();  // the dice still tumble
    const tray = render(<RpgDiceTray animate={false} dice={[roll as never]} id="t1:dice" />);
    expect(tip()).toHaveTextContent('action points');
    tray.unmount();

    act(() => turnComes('t2', {}, { narration: { status: 'pending' }, visible_response: {} }));
    rerender(<RpgTips play={play({ turns: ['t1', 't2'], fight: true })} />);
    expect(tip()).toBeNull();  // the storyteller writes
  });

  it('counts a tip as seen only while it could be read', () => {
    const { rerender } = render(<RpgTips play={play({ people: ['Bran'], covered: true })} />);
    act(() => { vi.advanceTimersByTime(5_000); });
    rerender(<RpgTips play={play({ people: ['Bran'], turns: ['t1'] })} />);
    expect(tip()).toHaveTextContent(TIPS.type);
    act(() => { vi.advanceTimersByTime(1_500); });
    rerender(<RpgTips play={play({ people: ['Bran'], turns: ['t1', 't2'] })} />);
    expect(tip()).toBeNull();
  });

  it('offers the undo after a bad turn, and never in a hardcore campaign', () => {
    turnComes('t1', { facts: [{ kind: 'health', tone: 'loss', text: '-3 health' }] });
    const { unmount } = render(<RpgTips play={play({ turns: ['t1'], hardcore: true })} />);
    expect(tip()).toBeNull();
    unmount();
    render(<RpgTips play={play({ turns: ['t1'] })} />);
    expect(tip()).toHaveTextContent('undoes your last turn');
  });

  it('comes back from the settings', () => {
    render(<><RpgTips play={play({ people: ['Bran'] })} /><TipsChoice /></>);
    press('Got it');
    expect(tip()).toBeNull();
    press('Show tips again');
    expect(tip()).toHaveTextContent(TIPS.type);
    fireEvent.click(screen.getByRole('radio', { name: 'Off' }));
    expect(tip()).toBeNull();
  });
});
