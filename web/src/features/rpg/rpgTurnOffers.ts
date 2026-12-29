import { useEffect, useState } from 'react';
import type { components } from './api/generated';

/** What the play screen offers after a turn (RQ-7.3): suggestions from the scene, and the game's question's answers. */
export type RpgTurnSuggestion = components['schemas']['Suggestion'];

export interface RpgTurnOffers {
  suggestions: RpgTurnSuggestion[];
  choices: RpgTurnSuggestion[];
}

const offersBySession = new Map<string, RpgTurnOffers>();
const listeners = new Set<() => void>();

export function recordRpgTurnOffers(
  sessionId: string,
  presentation: { suggestions?: RpgTurnSuggestion[]; choices?: RpgTurnSuggestion[] } | null | undefined,
): void {
  if (!presentation) return;
  offersBySession.set(sessionId, {
    suggestions: [...(presentation.suggestions ?? [])],
    choices: [...(presentation.choices ?? [])],
  });
  for (const listener of listeners) listener();
}

/** The last turn is undone: what it offered is refused now, so the scene's own, read again, shows instead. */
export function forgetRpgTurnOffers(sessionId: string): void {
  if (!offersBySession.delete(sessionId)) return;
  for (const listener of listeners) listener();
}

export function latestRpgTurnOffers(sessionId: string): RpgTurnOffers | undefined {
  return offersBySession.get(sessionId);
}

/** What a card holds when the game asked first and the card goes on (roll_offer.py CONFIRMED, professions.md 6.1). */
const ASKED_FIRST = ['agreed', 'confirm_supplies', 'leaving', 'catching', 'cross'];

/** A line that is a yes and nothing more: "Yes", "Go ahead", "Yes, I go ahead and make them." */
const YES = new RegExp(
  "^(?=\\w)(?:(?:yes|yeah|yep|aye|ok|okay|sure|all right|alright|very well)\\b[\\s,.!]*)?"
  + "(?:(?:i(?:'ll| will)?\\s+)?(?:go ahead|go on|do (?:it|so|that))(?:\\s+(?:anyway|all the same|with it|then))?"
  + "(?:\\s+and\\s+(?:do|make|cross|go)(?:\\s+(?:it|them|that|on))?)?)?[\\s.!]*$", 'i');

/** The card a typed yes answers with: the one that goes on with what the last turn asked about first. None when the
 *  line says more, or the turn asked nothing or left several ways to go on. */
export function cardAgreedTo(sessionId: string, line: string): RpgTurnSuggestion | undefined {
  if (!YES.test(line.trim().replaceAll('\u2019', "'"))) return undefined;
  const ways = (latestRpgTurnOffers(sessionId)?.choices ?? []).filter(
    (choice) => !choice.refused && ASKED_FIRST.some((key) => key in (choice.action ?? {})));
  return ways.length === 1 ? ways[0] : undefined;
}

export function useLatestRpgTurnOffers(sessionId: string): RpgTurnOffers | undefined {
  const [, setVersion] = useState(0);
  useEffect(() => {
    const listener = () => setVersion((value) => value + 1);
    listeners.add(listener);
    return () => {
      listeners.delete(listener);
    };
  }, []);
  return latestRpgTurnOffers(sessionId);
}

export function resetRpgTurnOffersForTests(): void {
  offersBySession.clear();
  listeners.clear();
}
