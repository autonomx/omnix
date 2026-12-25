import type { RpgTitleCard } from '../api/rpgTitleClient';

const DAY_MS = 86_400_000;

/** "Rusty Flagon Tavern · Day 4, evening"; what the saved campaign doesn't say is left out. */
export function placeLine(card: Pick<RpgTitleCard, 'place' | 'day' | 'part_of_day'>): string {
  const when = [card.day === null ? '' : `Day ${card.day}`, card.part_of_day].filter(Boolean).join(', ');
  return [card.place, when].filter(Boolean).join(' · ');
}

/** When they played last, by the calendar's days: "today", "yesterday", "5 days ago". */
export function playedLine(lastPlayed: string, now: number): string {
  const then = Date.parse(lastPlayed);
  if (Number.isNaN(then)) return '';
  const midnight = (time: number) => new Date(time).setHours(0, 0, 0, 0);
  const days = Math.max(0, Math.round((midnight(now) - midnight(then)) / DAY_MS));
  if (days === 0) return 'You played today.';
  return days === 1 ? 'You played yesterday.' : `You played ${days} days ago.`;
}

/** What the workspace needs to know of a campaign, from its card. */
export function entryOf(card: RpgTitleCard): { id: string; title: string; lastPlayedMs?: number } {
  const played = Date.parse(card.last_played);
  return { id: card.id, title: card.title, ...(Number.isNaN(played) ? {} : { lastPlayedMs: played }) };
}
