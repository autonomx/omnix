import { useEffect, useRef, useState } from 'react';
import { api } from './api/gateway';
import type { components } from './api/generated';
import { RpgLinkedText, useRpgLoreLinks } from './rpgLoreLinks';
import { useRpgItemDescription } from './useRpgItemDescription';
import './RpgLoreEntryPanel.css';

type LoreEntry = components['schemas']['RpgLoreEntryView'];
type WithYou = components['schemas']['RpgLoreWithYou'];

const LORE_LABELS: Record<string, string> = {
  role: 'Role', description: 'About', appearance: 'Appearance', background: 'Background', region_name: 'Region',
  kind: 'Kind', objective: 'Objective', type: 'Type', rarity: 'Rarity', threat: 'Threat', habitat: 'Habitat',
};
const REGARD: Record<string, string> = { friendly: 'Friendly towards you', neutral: 'Neither warm nor cold to you', wary: 'Wary of you' };
const PROMISE: Record<string, string> = { open: 'promise still open', kept: 'promise kept', broken: 'promise broken' };
const QUEST_STATUS: Record<string, string> = {
  active: 'under way', available: 'on offer', inactive: 'set aside', awaiting_chapter: 'waiting', completed: 'done',
  complete: 'done', failed: 'failed', abandoned: 'abandoned', expired: 'expired',
};

/** A person and the hero (the lore view's ``with_you``): how they take the hero, what they remember, the dealings. */
function WithYouSection({ name, withYou }: { name: string; withYou: WithYou }) {
  return (
    <section className="rpg-lore-entry-with-you" aria-label={`You and ${name}`}>
      <h3>You and {name}</h3>
      <p className="rpg-lore-entry-regard" data-regard={withYou.regard}>
        {REGARD[withYou.regard] ?? withYou.regard}
        {' · '}
        {withYou.knows_your_name ? 'knows your name' : 'does not know your name'}
        {withYou.grieving ? ' · grieving' : ''}
      </p>
      {withYou.family ? <p className="rpg-lore-entry-family">{withYou.family.charAt(0).toUpperCase() + withYou.family.slice(1)}</p> : null}
      {withYou.kin?.length ? <p className="rpg-lore-entry-kin"><strong>Family</strong> {withYou.kin.join('; ')}</p> : null}
      {withYou.sells.length ? <p><strong>Sells</strong> {withYou.sells.join(', ')}</p> : null}
      {withYou.quests.length ? (
        <ul aria-label={`Quests from ${name}`}>
          {withYou.quests.map((quest) => (
            <li key={quest.title}>{quest.title} <small>({QUEST_STATUS[quest.status] ?? quest.status})</small></li>
          ))}
        </ul>
      ) : null}
      {withYou.remembers.length ? (
        <details>
          <summary>What {name} remembers of you</summary>
          <ul>
            {withYou.remembers.map((memory, index) => (
              <li key={`${memory.day}:${index}`}>
                <span className="rpg-lore-entry-day">Day {memory.day}</span> {memory.text}
                {memory.promise ? ` (${PROMISE[memory.promise] ?? memory.promise})` : ''}
              </li>
            ))}
          </ul>
        </details>
      ) : null}
      {withYou.dealings.length ? (
        <details>
          <summary>Your dealings</summary>
          <ul>{withYou.dealings.map((line, index) => <li key={`${index}:${line}`}>{line}</li>)}</ul>
        </details>
      ) : null}
    </section>
  );
}

const KNOWN_AS: Record<string, string> = { visited: 'You have been here.', met: 'You have met them.', heard_of: 'You have heard of it.' };

/**
 * The entry a lore link opened (evolution roadmap EV-12), beside the story: its public lore, what the hero has learned
 * of it, and links onward (its lore's names). Reading it changes nothing in the campaign.
 */
export function RpgLoreEntryPanel() {
  const links = useRpgLoreLinks();
  const [entry, setEntry] = useState<LoreEntry | null>(null);
  const [failed, setFailed] = useState(false);
  const heading = useRef<HTMLHeadingElement | null>(null);
  const entryId = links?.openEntryId ?? '';
  const sessionId = links?.sessionId ?? '';

  useEffect(() => {
    let active = true;
    setEntry(null);
    setFailed(false);
    if (!entryId || !sessionId) return () => { active = false; };
    void api.GET('/api/rpg/sessions/{session_id}/lore/entries/{entry_id}', {
      params: { path: { session_id: sessionId, entry_id: entryId } },
    }).then(({ data, error }) => {
      if (!active) return;
      if (error || !data?.entry) setFailed(true);
      else setEntry(data.entry as LoreEntry);
    }).catch(() => { if (active) setFailed(true); });
    return () => { active = false; };
  }, [entryId, sessionId]);

  useEffect(() => {
    if (entry) heading.current?.focus();
  }, [entry]);

  useEffect(() => {
    if (!entryId) return undefined;
    const onKey = (event: KeyboardEvent) => { if (event.key === 'Escape') links?.close(); };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [entryId, links]);

  // A thing that came with no description of its own: the one written once for its world (Q-129).
  const written = useRpgItemDescription(sessionId, entryId, entry?.family === 'item' && !entry.lore.description);
  if (!links || !entryId) return null;
  const learned = entry?.learned;
  return (
    <aside className="rpg-lore-entry" aria-label="Lore">
      <div className="rpg-lore-entry-head">
        <h2 ref={heading} tabIndex={-1}>{entry?.name ?? (failed ? 'Not known' : 'Opening…')}</h2>
        <button className="rpg-lore-entry-close" onClick={links.close} type="button" aria-label="Close the lore">×</button>
      </div>
      {failed ? <p>There is nothing to tell of this yet.</p> : null}
      {entry ? (
        <>
          <dl className="rpg-lore-entry-lore">
            {written.description || written.pending ? (
              <div className="rpg-lore-entry-written">
                <dt>{LORE_LABELS.description ?? 'Description'}</dt>
                <dd>{written.description || <span role="status">Writing a description…</span>}</dd>
              </div>
            ) : null}
            {Object.entries(entry.lore).map(([key, value]) => (
              <div key={key}>
                <dt>{LORE_LABELS[key] ?? key}</dt>
                <dd><RpgLinkedText text={value} /></dd>
              </div>
            ))}
          </dl>
          {entry.with_you ? <WithYouSection name={entry.name} withYou={entry.with_you} /> : null}
          {learned && (learned.known_as || learned.told.length || learned.facts.length) ? (
            <section className="rpg-lore-entry-learned" aria-label="What you have learned">
              <h3>What you have learned</h3>
              {learned.known_as ? <p>{KNOWN_AS[learned.known_as] ?? learned.known_as}</p> : null}
              {[...learned.told, ...learned.facts].length ? (
                <ul>{[...learned.told, ...learned.facts].map((line) => <li key={line}><RpgLinkedText text={line} /></li>)}</ul>
              ) : null}
            </section>
          ) : null}
        </>
      ) : null}
    </aside>
  );
}
