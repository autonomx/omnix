import { fireEvent, screen } from '@testing-library/react';
import type { FormEvent } from 'react';
import type { UseFormRegisterReturn } from 'react-hook-form';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { RpgActionComposer } from './RpgActionComposer';
import { rpgSessionClient } from './api/rpgSessionClient';
import { rpgNarrationStyle } from './rpgNarrationStyle';
import { resetRpgDiceSettingsForTests, rpgClickToRoll } from './rpgDiceSettings';
import { quickActions } from './rpgUiPreview';
import { renderWithProviders } from '../../test/renderWithProviders';

function registration<TName extends 'sessionId' | 'command'>(name: TName): UseFormRegisterReturn<TName> {
  return {
    name,
    onBlur: vi.fn(),
    onChange: vi.fn(),
    ref: vi.fn(),
  };
}

function renderComposer(overrides: Partial<Parameters<typeof RpgActionComposer>[0]> = {}) {
  return renderWithProviders(
    <RpgActionComposer
      commandRegistration={registration('command')}
      hasCommandError={false}
      isPending={false}
      liveSessionId=""
      onQuickAction={vi.fn()}
      onSubmit={vi.fn((event: FormEvent<HTMLFormElement>) => event.preventDefault())}
      onTurnApplied={vi.fn()}
      quickActions={quickActions}
      selectedSessionId=""
      sessionRegistration={registration('sessionId')}
      {...overrides}
    />
  );
}

describe('RpgActionComposer', () => {
  afterEach(() => {
    vi.restoreAllMocks();
  });

  it('renders the turn controls and quick actions', () => {
    const onQuickAction = vi.fn();
    renderComposer({ onQuickAction });

    expect(screen.getByRole('heading', { name: 'Your turn' })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Submit RPG turn' })).toBeInTheDocument();
    // The Campaign Menu switches campaigns: the only choice here is the Narration setting.
    expect(screen.getAllByRole('combobox').map((box) => box.getAttribute('aria-label'))).toEqual(['Narration']);
    expect(screen.getByRole('textbox', { name: 'Command' })).toHaveAttribute('aria-invalid', 'false');

    fireEvent.click(screen.getByRole('button', { name: 'Investigate' }));

    expect(onQuickAction).toHaveBeenCalledWith(
      expect.objectContaining({ command: 'Investigate the clawed tracks and torn Northern Watch banner.' }),
    );
  });

  it('names the people here, and picking one says the next line to them', () => {
    const pick = vi.fn();
    const people = [{ id: 'npc:static', name: 'Brother Static' }, { id: 'npc:nadi', name: 'Inspector Nadi Vale' }];
    renderComposer({ talk: { addressee: 'npc:static', people, pick } });

    const group = screen.getByRole('group', { name: 'Say it to' });
    expect(group).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Brother Static' })).toHaveAttribute('aria-pressed', 'true');
    expect(screen.getByRole('button', { name: 'Inspector Nadi Vale' })).toHaveAttribute('aria-pressed', 'false');
    expect(screen.getByRole('textbox', { name: 'Command' })).toHaveAttribute('placeholder', 'Say something to Brother Static, or do something');

    fireEvent.click(screen.getByRole('button', { name: 'Inspector Nadi Vale' }));
    expect(pick).toHaveBeenCalledWith('npc:nadi');
  });

  it('keeps the Narration setting the turns are told at', () => {
    window.localStorage.removeItem('omnix:rpg:narration-style');
    renderComposer();
    const narration = screen.getByRole('combobox', { name: 'Narration' }) as HTMLSelectElement;
    expect(narration.value).toBe('vivid');
    expect(Array.from(narration.options).map((option) => option.textContent)).toEqual(['Brief', 'Vivid', 'Immersive']);
    fireEvent.change(narration, { target: { value: 'immersive' } });
    expect(window.localStorage.getItem('omnix:rpg:narration-style')).toBe('immersive');
    expect(rpgNarrationStyle()).toBe('immersive');
    window.localStorage.removeItem('omnix:rpg:narration-style');
  });

  it('keeps the two dice settings beside it, on this device (dice.md, Q-127)', () => {
    renderComposer();
    const dice = screen.getByRole('group', { name: 'Dice' });
    const clickToRoll = screen.getByRole('checkbox', { name: 'Click to roll' }) as HTMLInputElement;
    const animation = screen.getByRole('checkbox', { name: 'Dice animation' }) as HTMLInputElement;
    expect(dice).toContainElement(clickToRoll);
    expect([clickToRoll.checked, animation.checked]).toEqual([true, true]);
    fireEvent.click(clickToRoll);
    fireEvent.click(animation);
    expect([clickToRoll.checked, animation.checked]).toEqual([false, false]);
    expect(rpgClickToRoll()).toBe(false);
    expect(window.localStorage.getItem('omnix:rpg:dice-animation')).toBe('off');
    resetRpgDiceSettingsForTests();
    window.localStorage.removeItem('omnix:rpg:click-to-roll');
    window.localStorage.removeItem('omnix:rpg:dice-animation');
  });

  it('sends the turn on Enter and starts a new line on Shift+Enter', () => {
    const onSubmit = vi.fn((event: FormEvent<HTMLFormElement>) => event.preventDefault());
    renderComposer({ onSubmit });
    const command = screen.getByRole('textbox', { name: 'Command' });

    fireEvent.keyDown(command, { key: 'Enter', shiftKey: true });
    expect(onSubmit).not.toHaveBeenCalled();

    fireEvent.keyDown(command, { key: 'Enter' });
    expect(onSubmit).toHaveBeenCalledTimes(1);
  });

  it('asks the game master from beside the turn', () => {
    const onAskGameMaster = vi.fn();
    renderComposer({ onAskGameMaster });
    fireEvent.click(screen.getByRole('button', { name: 'Ask the game master' }));
    expect(onAskGameMaster).toHaveBeenCalledTimes(1);
  });

  it('renders pending and invalid states for queued turn submission', () => {
    renderComposer({ hasCommandError: true, isPending: true });

    expect(screen.getByRole('button', { name: /Sending/ })).toBeDisabled();
    expect(screen.getByRole('textbox', { name: 'Command' })).toHaveAttribute('aria-invalid', 'true');
  });

  it('undoes the last turn of the campaign being played, as a turn of its own', async () => {
    const rewind = vi.spyOn(rpgSessionClient, 'rewindRpgSession').mockResolvedValue({} as never);
    const onTurnApplied = vi.fn();
    renderComposer({ liveSessionId: 'session-live', onTurnApplied });

    fireEvent.click(screen.getByRole('button', { name: 'Undo last turn' }));

    await vi.waitFor(() => expect(onTurnApplied).toHaveBeenCalledTimes(1));
    expect(rewind).toHaveBeenCalledWith('session-live');
  });

  it('has nothing to undo without a campaign, or while a turn is on its way', () => {
    const { unmount } = renderComposer();
    expect(screen.getByRole('button', { name: 'Undo last turn' })).toBeDisabled();
    unmount();
    renderComposer({ liveSessionId: 'session-live', isPending: true });
    expect(screen.getByRole('button', { name: 'Undo last turn' })).toBeDisabled();
  });
});
