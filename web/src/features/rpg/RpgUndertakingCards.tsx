import { firstArray, firstString, recordValue } from './rpgUiRecords';
import type { RpgSession } from './rpgUiTypes';
import './RpgUndertakingCards.css';

/** One thing the hero learned of what someone is up to, and how it stands. */
export interface RpgUndertakingFact {
  fact: string;
  text: string;
  from: string;
  state: 'heard' | 'confirmed' | 'contradicted';
}

/** What the world's people are up to, as far as the hero knows (docs/rpg/design/undertakings.md, 8 and 12). */
export interface RpgUndertakingCard {
  id: string;
  title: string;
  facts: RpgUndertakingFact[];
  due: string;
  over?: { result: string; why: string };
}

const FACT_LABELS: Record<string, string> = {
  who: 'Who', what: 'What', where: 'Where', when: 'When', why: 'Why', how: 'How',
};

const STATE_WORDS: Record<string, string> = { confirmed: 'confirmed', contradicted: 'doubtful' };

/** The cards the server made of what the hero knows; nothing else of anyone's plans ever reaches the page. */
export function buildUndertakingCards(session: RpgSession | undefined): RpgUndertakingCard[] {
  if (!session) return [];
  return firstArray((session as Record<string, unknown>).undertakings).flatMap((row) => {
    const card = recordValue(row);
    const id = firstString(card?.id);
    if (!card || !id) return [];
    const over = recordValue(card.over);
    const result = firstString(over?.result);
    return [{
      id,
      title: firstString(card.title) ?? 'Something someone is up to',
      due: firstString(card.due) ?? '',
      facts: firstArray(card.facts).flatMap((item) => {
        const fact = recordValue(item);
        const text = firstString(fact?.text);
        if (!fact || !text) return [];
        const state = firstString(fact.state);
        return [{
          fact: firstString(fact.fact) ?? '',
          text,
          from: firstString(fact.from) ?? '',
          state: state === 'confirmed' || state === 'contradicted' ? state : 'heard',
        }];
      }),
      ...(result ? { over: { result, why: firstString(over?.why) ?? '' } } : {}),
    }];
  });
}

/** *What people are up to*, in the Quests tab: not quests, with no objective; what the hero knows and from whom. */
export function RpgUndertakingCards({ cards }: { cards: RpgUndertakingCard[] }) {
  if (!cards.length) return null;
  return (
    <section aria-label="What people are up to" className="rpg-undertaking-cards">
      <h4 className="rpg-quest-section">What people are up to</h4>
      {cards.map((card) => (
        <article aria-label={card.title} className="rpg-quest-card" data-tone={card.over ? 'done' : 'active'} key={card.id}>
          <header className="rpg-quest-card-head">
            <h3>{card.title}</h3>
            {card.due ? <span className="rpg-quest-status">{card.due}</span> : null}
          </header>
          <ul className="rpg-undertaking-facts">
            {card.facts.map((fact, index) => (
              <li data-state={fact.state} key={`${fact.fact}:${index}`}>
                <strong>{FACT_LABELS[fact.fact] ?? fact.fact}:</strong> {fact.text}
                <small> ({fact.from}{STATE_WORDS[fact.state] ? `, ${STATE_WORDS[fact.state]}` : ''})</small>
              </li>
            ))}
          </ul>
          {card.over ? <p className="rpg-undertaking-over">{card.over.result}{card.over.why ? ` ${card.over.why}` : ''}</p> : null}
        </article>
      ))}
    </section>
  );
}
