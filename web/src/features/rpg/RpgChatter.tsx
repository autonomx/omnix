import { useState } from 'react';
import type { RpgChatterConversation } from './api/rpgChatterClient';
import type { RpgChatterShown } from './rpgChatterPlayer';
import { Initial, tints } from './RpgTalkFaces';
import './RpgChatter.css';

function names(conversation: RpgChatterConversation): string {
  return conversation.speakers.map((speaker) => speaker.name).join(' and ');
}

function Line({ conversation, index }: { conversation: RpgChatterConversation; index: number }) {
  const line = conversation.lines[index];
  const tint = tints(conversation.speakers.map((speaker) => speaker.npc_id));
  return (
    <>
      <Initial name={line.name} tint={tint[line.npc_id]} />
      <strong>{line.name}</strong>
      <span className="rpg-talk-words">{line.text}</span>
    </>
  );
}

/**
 * Who is talking in passing just now (docs/rpg/design/npc-chatter.md, 6), a line at a time, in a space that keeps its
 * height so nothing under it moves. A screen reader isn't read the lines; it can be told once that a conversation has
 * begun. On a phone it is one line with the latest words, which opens on a tap.
 */
export function RpgChatterNow({ shown, announce }: { shown: RpgChatterShown | null; announce: boolean }) {
  const [open, setOpen] = useState(false);
  const line = shown?.conversation.lines[shown.lines - 1];
  return (
    <div className="rpg-chatter" data-live={shown?.live || undefined} data-open={open || undefined}>
      <button aria-expanded={open} className="rpg-chatter-strip" onClick={() => setOpen(!open)} type="button">
        {line ? <><strong>{line.name}</strong> {line.text}</> : 'No one near you is talking just now.'}
      </button>
      <div className="rpg-chatter-now">
        {shown && line ? (
          <>
            <p className="rpg-talk-when">{names(shown.conversation)}</p>
            <p className="rpg-talk-line motion-live-in" key={`${shown.conversation.id}:${shown.lines}`}>
              <Line conversation={shown.conversation} index={shown.lines - 1} />
            </p>
          </>
        ) : <p className="rpg-talk-quiet">No one near you is talking just now.</p>}
      </div>
      {announce ? (
        <p aria-live="polite" className="visually-hidden" role="status">
          {shown?.live ? 'Two people are talking nearby' : ''}
        </p>
      ) : null}
    </div>
  );
}

/** The last conversations here, folded. They are kept for a while and never go into the Journal. */
export function RpgChatterEarlier({ conversations }: { conversations: RpgChatterConversation[] }) {
  if (!conversations.length) return null;
  return (
    <details className="rpg-chatter-earlier">
      <summary>Earlier</summary>
      <ul className="rpg-list-stack">
        {conversations.map((conversation) => (
          <li key={conversation.id}>
            <ol aria-label={names(conversation)} className="rpg-talk-lines">
              {conversation.lines.map((_line, index) => (
                <li className="rpg-talk-line" key={index}><Line conversation={conversation} index={index} /></li>
              ))}
            </ol>
          </li>
        ))}
      </ul>
    </details>
  );
}
