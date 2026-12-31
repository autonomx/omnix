import { useEffect, useRef } from 'react';
import type { RpgPlay } from '../useRpgPlay';
import { changeTips, setTips, tipClosed, TIPS, tipShown, type TipId } from './tips';
import { useRpgTips } from './useRpgTips';
import './RpgTipCard.css';

/** How long a tip is on the screen before it counts as seen. */
const SEEN_AFTER_MS = 1_000;

/** Counts the tip as seen once it was in view for a moment, with nothing over it. */
function useSeen(id: TipId, isCovered: boolean) {
  const card = useRef<HTMLElement>(null);
  useEffect(() => {
    const element = card.current;
    if (isCovered || !element) return undefined;
    let timer: ReturnType<typeof setTimeout> | undefined;
    let isInView = typeof IntersectionObserver === 'undefined';
    const look = () => {
      clearTimeout(timer);
      if (isInView && document.visibilityState === 'visible') {
        timer = setTimeout(() => changeTips((memory) => tipShown(memory, id)), SEEN_AFTER_MS);
      }
    };
    const observer = isInView ? null : new IntersectionObserver((rows) => {
      isInView = Boolean(rows.at(-1)?.isIntersecting);
      look();
    });
    observer?.observe(element);
    document.addEventListener('visibilitychange', look);
    look();
    return () => {
      clearTimeout(timer);
      observer?.disconnect();
      document.removeEventListener('visibilitychange', look);
    };
  }, [id, isCovered]);
  return card;
}

function TipCard({ id, isCovered }: { id: TipId; isCovered: boolean }) {
  const card = useSeen(id, isCovered);
  return (
    <section aria-label="Tip" className="rpg-tip-card" ref={card}>
      <p>{TIPS[id]}</p>
      <div>
        <button onClick={() => changeTips(tipClosed)} type="button">Got it</button>
        <button className="is-quiet" onClick={() => setTips(false)} type="button">No more tips</button>
      </div>
    </section>
  );
}

/** One short tip above the box, in the page's own flow: it covers nothing and never takes the cursor. On a small screen
 *  with something waiting above the box there is no room for both: the tip isn't shown, so it isn't seen, and it comes
 *  with a later turn. */
export function RpgTips({ hasNoRoom = false, play }: { hasNoRoom?: boolean; play: RpgPlay }) {
  const chosen = useRpgTips(play);
  const id = hasNoRoom ? null : chosen;
  const isCovered = play.screen.isNarrow && Boolean(play.screen.openPanel);
  return (
    <>
      {id ? <TipCard id={id} isCovered={isCovered} key={id} /> : null}
      <p className="rpg-visually-hidden" role="status">{id ? `Tip: ${TIPS[id]}` : ''}</p>
    </>
  );
}
