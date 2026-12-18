import { act, fireEvent, render, screen } from '@testing-library/react';
import { useRef } from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { RpgAnnouncer, rpgTurnOutcomes } from './RpgAnnouncer';
import { RpgColumnSeparator } from './RpgColumnSeparator';
import { RpgCountedValue } from './RpgPlayerRail';
import { entryClassName, entryStatus } from './RpgStoryScene';
import { STORYTELLER_WRITING, type RpgTurnUiEntry, type RpgTurnUiStatus } from './rpgTurnEntries';
import { RPG_DOCKED_MIN_REM, rpgLayoutFor, useRpgLayout } from './useRpgLayout';

function entry(submissionId: string, status: RpgTurnUiStatus, text: string, extra: Partial<RpgTurnUiEntry> = {}): RpgTurnUiEntry {
  return {
    id: `${submissionId}:${status}`, sessionId: 's1', submissionId, status, text,
    avatar: 'O', speaker: 'Narrator', tone: 'narrator', messageKind: 'narration', ...extra,
  };
}

afterEach(() => {
  vi.restoreAllMocks();
  vi.useRealTimers();
});

describe('the announcer', () => {
  it('says a final narration and a refusal, never the sending or the writing', () => {
    expect(rpgTurnOutcomes([
      entry('a', 'pending', 'Considering the scene…', { messageKind: 'pending' }),
      entry('b', 'complete', STORYTELLER_WRITING),
      entry('c', 'complete', 'The door gives.'),
      entry('d', 'failed', 'You cannot afford that.'),
      entry('e', 'failed', 'I buy the sword', { tone: 'player' }),
    ])).toEqual([
      { key: 'c:final', text: 'The door gives.' },
      { key: 'd:failed', text: 'Your turn was not taken. You cannot afford that.' },
    ]);
  });

  it('treats what is there when it mounts as history, and says each new outcome once, in order', () => {
    vi.useFakeTimers();
    const old = entry('old', 'complete', 'Long ago.');
    const { rerender } = render(<RpgAnnouncer entries={[old]} />);
    const region = screen.getByRole('status');
    expect(region).toHaveAttribute('aria-live', 'polite');
    expect(region).toBeEmptyDOMElement();
    const first = entry('n1', 'complete', 'The bell rings.');
    const second = entry('n2', 'failed', 'That was offered for an earlier moment.');
    rerender(<RpgAnnouncer entries={[old, first, second]} />);
    expect([...region.querySelectorAll('p')].map((node) => node.textContent)).toEqual([
      'The bell rings.', 'Your turn was not taken. That was offered for an earlier moment.',
    ]);
    rerender(<RpgAnnouncer entries={[old, first, second]} />);
    expect(region.querySelectorAll('p')).toHaveLength(2);
    act(() => { vi.advanceTimersByTime(8000); });
    expect(region.querySelectorAll('p')).toHaveLength(1);
    act(() => { vi.advanceTimersByTime(8000); });
    expect(region).toBeEmptyDOMElement();
  });
});

describe("a story line's state", () => {
  it('is said in words and shown in motion', () => {
    const sending = entry('a', 'optimistic', 'I knock', { tone: 'player' });
    const refused = entry('b', 'failed', 'No one by that name.');
    expect(entryStatus(sending)).toBe('pending');
    expect(entryStatus(refused)).toBe('failed');
    expect(entryStatus({ avatar: 'O', speaker: 'N', text: 't', tone: 'narrator' })).toBeUndefined();
    expect(entryClassName(sending, true, false)).toBe('motion-live-in is-pending motion-breathe');
    expect(entryClassName(refused, false, true)).toBe('is-failed motion-flash is-speaking');
    expect(entryClassName({ avatar: 'O', speaker: 'N', text: 't', tone: 'narrator' }, false, false)).toBeUndefined();
  });
});

describe("the hero's numbers", () => {
  it('pop only when they change after they are first shown', () => {
    const { rerender } = render(<RpgCountedValue value="12 gold" />);
    expect(screen.getByText('12 gold')).not.toHaveClass('motion-count');
    rerender(<RpgCountedValue value="9 gold" />);
    expect(screen.getByText('9 gold')).toHaveClass('motion-count');
  });
});

describe('the layout', () => {
  it('docks at 63rem of the text scale in use', () => {
    expect(RPG_DOCKED_MIN_REM).toBe(63);
    expect(rpgLayoutFor(1008, 16)).toBe('docked');
    expect(rpgLayoutFor(1007, 16)).toBe('sheet');
    // A larger text scale needs more room for the same tracks.
    expect(rpgLayoutFor(1200, 20)).toBe('sheet');
  });

  it("measures the play screen's own width", () => {
    vi.spyOn(HTMLElement.prototype, 'getBoundingClientRect').mockReturnValue({ width: 1440 } as DOMRect);
    function Probe() {
      const ref = useRef<HTMLDivElement | null>(null);
      return <div ref={ref} data-testid="probe">{useRpgLayout(ref)}</div>;
    }
    render(<Probe />);
    expect(screen.getByTestId('probe')).toHaveTextContent('docked');
  });
});

describe('a column separator', () => {
  it('says its value in rem and moves by the keys the way it points', () => {
    const onChange = vi.fn();
    const onReset = vi.fn();
    render(<RpgColumnSeparator label="Resize the panel" controls="nowhere" value={26} min={20} max={40}
      grows="left" onChange={onChange} onReset={onReset} />);
    const handle = screen.getByRole('separator', { name: 'Resize the panel' });
    expect(handle).toHaveAttribute('aria-valuenow', '26');
    expect(handle).toHaveAttribute('aria-valuetext', '26 rem');
    fireEvent.keyDown(handle, { key: 'ArrowLeft' });
    expect(onChange).toHaveBeenLastCalledWith(27);
    fireEvent.keyDown(handle, { key: 'ArrowRight' });
    expect(onChange).toHaveBeenLastCalledWith(25);
    fireEvent.keyDown(handle, { key: 'ArrowUp' });
    expect(onChange).toHaveBeenLastCalledWith(27);
    fireEvent.keyDown(handle, { key: 'Home' });
    fireEvent.doubleClick(handle);
    expect(onReset).toHaveBeenCalledTimes(2);
  });

  it('holds its value inside its bounds', () => {
    const onChange = vi.fn();
    render(<RpgColumnSeparator label="Resize the hero column" controls="nowhere" value={26} min={14} max={26}
      grows="right" onChange={onChange} onReset={() => undefined} />);
    fireEvent.keyDown(screen.getByRole('separator'), { key: 'ArrowRight' });
    expect(onChange).toHaveBeenLastCalledWith(26);
  });
});
