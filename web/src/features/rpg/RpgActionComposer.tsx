import { Button } from '@mantine/core';
import type { FormEventHandler, KeyboardEvent } from 'react';
import { useState } from 'react';
import type { UseFormRegisterReturn } from 'react-hook-form';
import { rpgSessionClient } from './api/rpgSessionClient';
import type { RpgQuickActionPreview } from './rpgUiTypes';
import type { RpgTalkTo } from './useRpgAddressee';
import { RPG_NARRATION_STYLES, rpgNarrationStyle, setRpgNarrationStyle, type RpgNarrationStyle } from './rpgNarrationStyle';
import { setRpgClickToRoll, setRpgDiceAnimation, useRpgDiceSettings } from './rpgDiceSettings';
import './RpgDice.css';
import './RpgActionComposer.css';

interface RpgActionComposerProps {
  commandRegistration: UseFormRegisterReturn<'command'>;
  hasCommandError: boolean;
  isPending: boolean;
  /** The campaign being played, when there is one: what Undo rewinds. */
  liveSessionId: string;
  /** Opens the talk with the game master, which changes nothing in the story. */
  onAskGameMaster?: () => void;
  /** A card plays at once (EV-9); an action without one fills the command to send. */
  onQuickAction: (action: RpgQuickActionPreview) => void;
  onSubmit: FormEventHandler<HTMLFormElement>;
  /** A turn the composer ran (an undo) changed the campaign. */
  onTurnApplied: () => void;
  quickActions: RpgQuickActionPreview[];
  selectedSessionId: string;
  sessionRegistration: UseFormRegisterReturn<'sessionId'>;
  /** The people here, the one a typed line is said to, and picking another (picking the one picked clears it). */
  talk?: RpgTalkTo;
}

/** The player's turn: what they type, the scene's suggestions, and undoing the last turn. */
export function RpgActionComposer({
  commandRegistration,
  hasCommandError,
  isPending,
  liveSessionId,
  onAskGameMaster,
  onQuickAction,
  onSubmit,
  onTurnApplied,
  quickActions,
  selectedSessionId,
  sessionRegistration,
  talk,
}: RpgActionComposerProps) {
  const [isUndoing, setIsUndoing] = useState(false);
  const [narration, setNarration] = useState<RpgNarrationStyle>(rpgNarrationStyle());
  const dice = useRpgDiceSettings();
  const listener = talk?.people.find((person) => person.id === talk.addressee);

  // Enter sends the turn; Shift+Enter starts a new line (RQ-7.6: play from the keyboard).
  const sendOnEnter = (event: KeyboardEvent<HTMLTextAreaElement>) => {
    if (event.key !== 'Enter' || event.shiftKey || event.nativeEvent.isComposing) return;
    event.preventDefault();
    event.currentTarget.form?.requestSubmit();
  };

  const undoLastTurn = async () => {
    if (!liveSessionId) return;
    setIsUndoing(true);
    try {
      await rpgSessionClient.rewindRpgSession(liveSessionId);
      onTurnApplied();
    } catch {
      // A refused undo (nothing to undo, a hardcore campaign) is told in the story log, like any turn.
    } finally {
      setIsUndoing(false);
    }
  };

  return (
    <>
      <form className="rpg-action-composer" aria-labelledby="rpg-turn-request-title" onSubmit={onSubmit}>
        <div className="rpg-action-composer-heading">
          <h3 id="rpg-turn-request-title">Your turn</h3>
        </div>
        <input type="hidden" {...sessionRegistration} value={selectedSessionId} />
        <label className="rpg-command-field">
          <span className="rpg-field-label">Command</span>
          <textarea rows={1} aria-invalid={hasCommandError} onKeyDown={sendOnEnter} placeholder={listener ? `Say something to ${listener.name}, or do something` : 'What do you want to do?'} {...commandRegistration} />
        </label>
        <label className="rpg-narration-style" title={RPG_NARRATION_STYLES.find((style) => style.value === narration)?.description}>
          <span className="rpg-field-label">Narration</span>
          <select aria-label="Narration" value={narration} onChange={(event) => {
            const chosen = event.currentTarget.value as RpgNarrationStyle;
            setNarration(chosen);
            setRpgNarrationStyle(chosen);
          }}>
            {RPG_NARRATION_STYLES.map((style) => <option key={style.value} value={style.value}>{style.label}</option>)}
          </select>
        </label>
        {/* The dice (dice.md, Q-127): kept on this device; changing one is not a turn. */}
        <div role="group" className="rpg-dice-settings" aria-label="Dice">
          <label title="Show the roll first, and roll it yourself">
            <input type="checkbox" checked={dice.clickToRoll} onChange={(event) => setRpgClickToRoll(event.currentTarget.checked)} />
            Click to roll
          </label>
          <label title="Let the dice tumble before they land">
            <input type="checkbox" checked={dice.animation} onChange={(event) => setRpgDiceAnimation(event.currentTarget.checked)} />
            Dice animation
          </label>
        </div>
        <Button
          aria-label={isPending ? 'Sending your turn' : 'Submit RPG turn'}
          className="rpg-submit-button"
          type="submit"
          disabled={isPending || isUndoing}
          loading={isPending}
        >
          {isPending ? 'Sending…' : 'Submit'}
        </Button>
        <button
          aria-label="Undo last turn"
          className="rpg-undo-button"
          disabled={!liveSessionId || isPending || isUndoing}
          onClick={() => void undoLastTurn()}
          title="Undo last turn"
          type="button"
        >
          <span aria-hidden="true">↶</span>
        </button>
        {onAskGameMaster ? (
          <button
            aria-label="Ask the game master"
            className="rpg-undo-button rpg-ask-button"
            onClick={onAskGameMaster}
            title="Ask the game master: a question changes nothing in the story"
            type="button"
          >
            <span aria-hidden="true">?</span>
          </button>
        ) : null}
      </form>
      <div role="group" className="rpg-quick-actions" aria-label="Quick RPG actions">
        {talk?.people.length ? (
          <div role="group" className="rpg-addressees" aria-label="Say it to">
            {talk.people.map((person) => (
              <button
                aria-pressed={person.id === talk.addressee}
                className="rpg-addressee"
                key={person.id}
                onClick={() => talk.pick(person.id)}
                title={person.id === talk.addressee ? `Talking to ${person.name}: click to stop` : `Say your next line to ${person.name}`}
                type="button"
              >
                <span className="rpg-quick-action-icon" aria-hidden="true">{person.id === talk.addressee ? '●' : '○'}</span>
                <span className="rpg-quick-action-label">{person.name}</span>
              </button>
            ))}
          </div>
        ) : null}
        {quickActions.map((action) => (
          <button key={`${action.label}:${action.command}`} title={action.label} type="button" onClick={() => onQuickAction(action)}>
            <span className="rpg-quick-action-icon" aria-hidden="true">{action.icon}</span>
            <span className="rpg-quick-action-label">{action.label}</span>
          </button>
        ))}
      </div>
    </>
  );
}
