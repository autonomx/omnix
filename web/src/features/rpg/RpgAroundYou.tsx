import { useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { useLiveCallOpen } from '../assistant';
import { rpgTalkClient, type RpgAroundYouState, type RpgTalkThread } from './api/rpgTalkClient';
import { isUnread, markRead } from './rpgTalkRead';
import './RpgAroundYou.css';

/** How often the strip reads again while a thread's lines are still being written. */
export const PENDING_REFETCH_MS = 4000;

export function aroundYouQueryKey(sessionId: string) {
  return ['feature', 'rpg', 'around-you', sessionId] as const;
}

/** Re-read every few seconds while a thread the player can see is still waiting for its lines; else not at all. */
export function aroundYouRefetch(state: RpgAroundYouState | undefined): number | false {
  return (state?.threads ?? []).some((thread) => thread.state === 'pending') ? PENDING_REFETCH_MS : false;
}

function clock(minute: number): string {
  const inDay = ((minute % 1440) + 1440) % 1440;
  return `${String(Math.floor(inDay / 60)).padStart(2, '0')}:${String(inDay % 60).padStart(2, '0')}`;
}

/** A thread's lines, each under its speaker's name, or its gist while they are written, or for good. */
export function RpgTalkLines({ thread }: { thread: RpgTalkThread }) {
  const names = Object.fromEntries(thread.speakers.map((speaker) => [speaker.id, speaker.name]));
  if (thread.state === 'written' && thread.lines.length) {
    return (
      <ol className="rpg-talk-lines">
        {thread.lines.map((line, index) => (
          <li className={line.speaker === thread.lead_speaker ? 'rpg-talk-line rpg-talk-lead' : 'rpg-talk-line'}
            key={`${thread.id}:${index}`}>
            <strong>{names[line.speaker] ?? line.speaker}</strong> {line.text}
          </li>
        ))}
      </ol>
    );
  }
  return (
    <p className="rpg-talk-gist">
      {thread.gist}
      {thread.state === 'pending' ? <span className="rpg-talk-waiting"> (listening…)</span> : null}
    </p>
  );
}

function Marks({ thread }: { thread: RpgTalkThread }) {
  const marked = thread.work || thread.lead === 'pending' || thread.lead === 'story';
  return marked ? <span className="rpg-talk-flag" title="This may lead to work" aria-label="may lead to work">⚑</span> : null;
}

interface RpgAroundYouProps {
  sessionId: string;
  /** Join in (ambient-talk.md, 6): a talk turn to the thread's lead, or to the other speaker. */
  onJoin?: (thread: RpgTalkThread, addressee: string) => void;
  /** Plays a thread's written lines in its speakers' voices (Q-442); only when the player presses it. */
  onPlay?: (thread: RpgTalkThread) => void;
}

/**
 * "Around you" (docs/rpg/design/ambient-talk.md, 5): the conversations going on where the hero is, under the hero's
 * card. It never opens on its own and never takes focus; reading a thread changes nothing in the campaign.
 */
export function RpgAroundYou({ sessionId, onJoin, onPlay }: RpgAroundYouProps) {
  const state = useQuery({
    queryKey: aroundYouQueryKey(sessionId),
    queryFn: () => rpgTalkClient.aroundYou(sessionId),
    enabled: Boolean(sessionId),
    refetchInterval: (query) => aroundYouRefetch(query.state.data as RpgAroundYouState | undefined),
  });
  const callOpen = useLiveCallOpen();  // never read aloud during a live call (Q-442)
  const [openId, setOpenId] = useState('');
  const [, setReadTick] = useState(0);  // a mark changed: draw the dots again
  const strip = state.data;
  const threads = strip?.threads ?? [];
  if (!strip?.shown || !threads.length) {
    return null;
  }
  const toggle = (thread: RpgTalkThread) => {
    markRead(sessionId, thread.id, thread.lines.length);  // on closing too: lines that came while it was open are seen
    setReadTick((tick) => tick + 1);
    setOpenId(openId === thread.id ? '' : thread.id);
  };
  return (
    <section className="rpg-card rpg-around-you" aria-label="Around you">
      <p className="eyebrow">Around you</p>
      <ul className="rpg-list-stack">
        {threads.map((thread) => {
          const open = openId === thread.id;
          const unread = !open && isUnread(sessionId, thread.id, thread.lines.length);
          const [lead, other] = [thread.speakers.find((speaker) => speaker.id === thread.lead_speaker),
            thread.speakers.find((speaker) => speaker.id !== thread.lead_speaker)];
          return (
            <li className="rpg-talk-thread" key={thread.id}>
              <button aria-expanded={open} className="rpg-talk-row" onClick={() => toggle(thread)} type="button">
                {unread ? <span className="rpg-talk-unread" aria-label="unread" /> : null}
                <strong>{thread.speakers.map((speaker) => speaker.name).join(' and ')}</strong>
                <Marks thread={thread} />
                <span className="rpg-talk-row-gist">{thread.gist}</span>
              </button>
              {open ? (
                <div className="rpg-talk-open">
                  <p className="rpg-talk-when">{thread.place_name} · {clock(thread.minute)}</p>
                  <RpgTalkLines thread={thread} />
                  <div className="rpg-talk-actions">
                    {onPlay && thread.state === 'written' && thread.lines.length ? (
                      <button disabled={callOpen} onClick={() => onPlay(thread)}
                        title={callOpen ? 'Not during a live call' : 'Hear it in their voices'} type="button">Play</button>
                    ) : null}
                    {onJoin && lead ? <button onClick={() => onJoin(thread, lead.id)} type="button">Join in</button> : null}
                    {onJoin && other ? (
                      <button onClick={() => onJoin(thread, other.id)} type="button">Speak to {other.name}</button>
                    ) : null}
                  </div>
                </div>
              ) : null}
            </li>
          );
        })}
      </ul>
    </section>
  );
}

/**
 * The journal's *Overheard* (ambient-talk.md, 4): what the hero overheard, newest first, the conversations that gave
 * them something before those that didn't, with their lines where written. Read when it opens; read again while a
 * thread's lines are still being written. Lines that come late appear here; they never reopen a thread.
 */
export function RpgOverheard({ sessionId }: { sessionId?: string }) {
  const state = useQuery({
    queryKey: ['feature', 'rpg', 'overheard', sessionId],
    queryFn: () => rpgTalkClient.overheard(sessionId as string),
    enabled: Boolean(sessionId),
    refetchInterval: (query) => aroundYouRefetch({ threads: query.state.data as RpgTalkThread[] | undefined }),
  });
  const threads = state.data ?? [];
  return (
    <div aria-labelledby="rpg-overheard-tab" className="rpg-overheard" id="rpg-overheard-panel" role="tabpanel">
      {!threads.length ? (
        <p className="rpg-overheard-empty">Nothing overheard yet. What people say around you is kept here.</p>
      ) : (
        <ul className="rpg-list-stack">
          {threads.map((thread) => (
            <li className="rpg-talk-thread" key={thread.id}>
              <p className="rpg-talk-when">
                <strong>{thread.speakers.map((speaker) => speaker.name).join(' and ')}</strong>
                {' · '}{thread.place_name} · {clock(thread.minute)} <Marks thread={thread} />
              </p>
              <RpgTalkLines thread={thread} />
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
