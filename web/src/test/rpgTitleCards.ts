import type { RpgTitleCard, RpgTitleResponse } from '../features/rpg/api/rpgTitleClient';

/** A campaign's card as the title route gives it, played yesterday. */
export function titleCard(id: string, changes: Partial<RpgTitleCard> = {}): RpgTitleCard {
  return {
    id,
    title: `Campaign ${id}`,
    last_played: new Date(Date.now() - 86_400_000).toISOString(),
    turns: 12,
    level: 3,
    readable: true,
    style: 'medieval',
    hero: { name: `Hero ${id}`, look: {} },
    companions: [],
    place_id: `place:${id}`,
    place: `Place ${id}`,
    day: 4,
    part_of_day: 'evening',
    scene: { ground: 'room', light: 'night', sky: 'clear', season: 'summer' },
    days_left: null,
    ...changes,
  };
}

/** What the title route answers for these campaigns, one of them remembered. */
export function titleAnswer(cards: RpgTitleCard[], rememberedId = ''): RpgTitleResponse {
  return {
    ok: true,
    state: cards.length ? 'returning' : 'first_visit',
    cards: cards.slice(0, 5),
    remembered: cards.find((card) => card.id === rememberedId) ?? null,
  };
}
