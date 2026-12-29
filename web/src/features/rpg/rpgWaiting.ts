/** What waits on the player, as the server's view of the campaign has it (docs/rpg/design/after-hollowmere-plan.md, 1):
 * the question the game asked and is still open, and the acts of a line it hasn't done yet. Kept with the campaign, so
 * they are there after a reload and on another device. */
import type { RpgTurnSuggestion } from './rpgTurnOffers';
import { firstArray, firstString, recordValue } from './rpgUiRecords';

export interface RpgWaitingCard {
  label: string;
  command: string;
  /** The act by its card; none when only its words are sent. */
  card?: Record<string, unknown>;
  /** Why it can't be done now, or paid for. */
  refused?: string;
}

export interface RpgWaitingPreview {
  question?: { text: string; line: string; choices: RpgWaitingCard[] };
  acts: Array<{ said: string; card: RpgWaitingCard }>;
}

function cardOf(value: unknown): RpgWaitingCard | undefined {
  const row = recordValue(value) as Partial<RpgTurnSuggestion> | undefined;
  const command = firstString(row?.command);
  if (!command) return undefined;
  const card = recordValue(row?.action);
  const refused = firstString(row?.refused);
  return {
    label: firstString(row?.label) ?? command,
    command,
    ...(card && Object.keys(card).length ? { card } : {}),
    ...(refused ? { refused } : {}),
  };
}

/** All of it for a campaign; undefined when nothing waits. */
export function waitingOf(session: unknown): RpgWaitingPreview | undefined {
  const view = recordValue(recordValue(session)?.unfinished);
  const question = recordValue(view?.question);
  const text = firstString(question?.question);
  const acts = firstArray(view?.acts).flatMap((one) => {
    const row = recordValue(one);
    const said = firstString(row?.said);
    const card = cardOf(row?.card);
    return said && card ? [{ said, card }] : [];
  });
  if (!text && !acts.length) return undefined;
  return {
    ...(text ? { question: {
      text, line: firstString(question?.line) ?? '',
      choices: firstArray(question?.choices).flatMap((row) => cardOf(row) ?? []),
    } } : {}),
    acts,
  };
}
