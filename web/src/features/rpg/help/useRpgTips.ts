import { useEffect } from 'react';
import { recordValue } from '../rpgUiRecords';
import { useDiceLanded } from '../RpgDice';
import type { RpgTurnUiEntry } from '../rpgTurnEntries';
import { useRpgTurnUiEntries } from '../rpgTurnUiStore';
import type { RpgPlay } from '../useRpgPlay';
import { changeTips, turnTold, useTipsMemory, type TipId } from './tips';

/** What of a turn's own rows calls for a tip. */
function momentsOf(entries: readonly RpgTurnUiEntry[]): TipId[] {
  const facts = entries.flatMap((entry) => entry.facts ?? []);
  const dice = entries.flatMap((entry) => entry.dice ?? []);
  const isBad = facts.some((fact) => fact.tone === 'loss' && (fact.kind === 'health' || fact.kind === 'condition'))
    || dice.some((roll) => roll.result === 'failure' && !roll.contested);
  return [
    ...(isBad ? ['undo' as const] : []),
    ...(dice.length ? ['roll' as const] : []),
    ...(facts.some((fact) => fact.kind === 'item' && fact.tone === 'gain') ? ['pack' as const] : []),
  ];
}

/** The tip to show now, or none: never while a turn is played or told, its dice roll, or a roll waits on the player. */
export function useRpgTips(play: RpgPlay): TipId | null {
  const { fight, reads, sessionId, state, story, turn } = play;
  const memory = useTipsMemory();
  const entries = useRpgTurnUiEntries(sessionId);
  const failed = new Set(entries.filter((entry) => entry.status === 'failed').map((entry) => entry.interactionId));
  const known = [...new Set(story.flatMap(({ interactionId }) => (interactionId && !failed.has(interactionId) ? [interactionId] : [])))];
  const last = known.at(-1) ?? '';
  const told = entries.filter((entry) => entry.interactionId === last && entry.status === 'complete');
  const hasLanded = useDiceLanded(told.filter((entry) => entry.dice?.length).map((entry) => entry.id));
  const isTelling = turn.isWaiting || !hasLanded
    || entries.some((entry) => entry.status !== 'complete' && entry.status !== 'failed');

  const isFighting = Boolean(fight);
  const isHardcore = recordValue(reads.session)?.hardcore === true;
  const isNearSomebody = Boolean(state.here.people.length || state.here.talkTo?.length);
  const toldMoments = momentsOf(told);
  // Undo takes back the turn told last: its tip comes with a turn that went badly, never with a good one after it.
  const fits = (id: TipId) => (id === 'fight' ? isFighting : id === 'undo' ? !isHardcore && toldMoments.includes('undo') : true);
  const moments: TipId[] = [
    ...(isFighting ? ['fight' as const] : []), ...toldMoments, ...(isNearSomebody ? ['type' as const] : []),
  ];
  const isReady = memory.on && !isTelling && reads.isLoaded && !reads.isReading;

  useEffect(() => {  // looked at whenever the screen settles: the same turn twice changes nothing
    if (isReady) changeTips((kept) => turnTold(kept, { campaign: sessionId, last, known, moments, fits }));
  });

  const { current } = memory;
  const isOfThisTurn = memory.turn?.campaign === sessionId && memory.turn.last === last;
  return memory.on && current && isOfThisTurn && !isTelling && fits(current.id) ? current.id : null;
}
