import { useState } from 'react';
import type { RpgHerePreview, RpgPersonHerePreview } from './rpgUiTypes';

interface RpgAddresseePick {
  sessionId: string;
  /** Whom the hero was talking with when the player picked: a new conversation since then sets the pick aside. */
  focus: string;
  /** The person picked; '' when the player cleared the pick. */
  id: string;
}

/** The people a typed line can be said to, the one it goes to ('' for none), and how to pick another. */
export interface RpgTalkTo {
  addressee: string;
  people: RpgPersonHerePreview[];
  pick: (id: string) => void;
}

/**
 * Whom the player's typed line is said to (the play screen's names): the person they picked from those here, else
 * the one the hero is talking with. Picking the one picked clears it, and the game then reads whom a line is for
 * from its words. A pick holds over turns until the hero starts talking with someone else, or the person leaves.
 * ``onPicked`` runs after each pick (the workspace puts the cursor in the command box).
 */
export function useRpgAddressee(here: RpgHerePreview, sessionId: string, onPicked?: () => void): RpgTalkTo {
  const [picked, setPicked] = useState<RpgAddresseePick | null>(null);
  const focus = here.talkingWith ?? '';
  const current = Boolean(picked && picked.sessionId === sessionId && picked.focus === focus);
  if (picked && !current) setPicked(null); // the conversation moved on, or another campaign: the pick is spent
  const chosen = current && picked ? picked.id : focus;
  const people = here.talkTo ?? [];
  const addressee = people.some((person) => person.id === chosen) ? chosen : '';
  const pick = (id: string) => {
    setPicked({ sessionId, focus, id: id === addressee ? '' : id });
    onPicked?.();
  };
  return { addressee, people, pick };
}
