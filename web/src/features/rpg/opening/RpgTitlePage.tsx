import { useQuery } from '@tanstack/react-query';
import { useNavigate } from '@tanstack/react-router';
import { useEffect, useMemo, useRef, useState } from 'react';
import { rpgTitleClient, type RpgTitleCard, type RpgTitleResponse } from '../api/rpgTitleClient';
import { PersonFigure, personLookOf } from '../figures/PersonFigure';
import { DrawnScene } from '../sceneArt/DrawnScene';
import { ROAD_AT_NIGHT, sceneViewOf } from '../sceneArt/sceneView';
import { CampaignCard } from './CampaignCard';
import { OpeningIcon } from './openingIcons';
import { placeLine, playedLine } from './openingWords';
import { RaisedButton } from './RaisedButton';

/** The one in front and up to four others (opening-screen.md, 1.1). */
const CARDS_SHOWN = 5;

export interface RpgTitlePageProps {
  answer: RpgTitleResponse | undefined;
  /** Why the title itself couldn't be read. */
  error: string;
  /** Why the campaign they chose couldn't be entered. */
  failure: string;
  frontId: string;
  stage: 'front' | 'entering' | 'fading';
  onChooseFront: (card: RpgTitleCard) => void;
  onEnter: (card: RpgTitleCard) => void;
  onNewCampaign: () => void;
  onRetry: () => void;
  onWorlds: () => void;
}

/** The answer's cards. A remembered campaign that isn't among the newest stands with them, in front. */
function shownCards(answer: RpgTitleResponse | undefined): RpgTitleCard[] {
  const cards = answer?.cards ?? [];
  const remembered = answer?.remembered;
  if (!remembered || cards.some((card) => card.id === remembered.id)) return cards;
  return [remembered, ...cards].slice(0, CARDS_SHOWN);
}

export function RpgTitlePage({
  answer, error, failure, frontId, stage, onChooseFront, onEnter, onNewCampaign, onRetry, onWorlds,
}: RpgTitlePageProps) {
  const navigate = useNavigate();
  const [now] = useState(() => Date.now());
  const enterRef = useRef<HTMLButtonElement | null>(null);
  const cards = useMemo(() => shownCards(answer), [answer]);
  const isReturning = answer?.state === 'returning';
  const front = isReturning ? cards.find((card) => card.id === frontId) ?? cards[0] : undefined;
  // Its key names the campaign, so an answer that comes late belongs to its own card and is seen under no other.
  const recap = useQuery({
    queryKey: ['feature', 'rpg', 'title-recap', front?.id ?? '', front?.last_played ?? ''],
    queryFn: () => rpgTitleClient.recap(front?.id ?? ''),
    enabled: Boolean(front),
    retry: false,
  });
  const hasFront = Boolean(front);
  useEffect(() => {
    if (hasFront) enterRef.current?.focus({ preventScroll: true });
  }, [hasFront]);

  const isBusy = stage !== 'front';
  const look = personLookOf(front?.hero?.look);
  const view = front ? sceneViewOf(front) : ROAD_AT_NIGHT;
  const problem = failure || error;
  return (
    <section className={`rpg-opening is-${stage}`} data-own-theme aria-label="Omnix RPG title screen" aria-busy={isBusy}>
      <DrawnScene view={view} isEntering={isBusy} />
      <div className="rpg-opening-shade" aria-hidden="true" />
      <div className="rpg-opening-content">
        <header className="rpg-opening-top">
          <span className="rpg-opening-brand">Omnix RPG</span>
          <span className="rpg-opening-rule" aria-hidden="true" />
          <nav aria-label="Beside the game">
            <button type="button" className="rpg-opening-link" disabled={isBusy} onClick={() => void navigate({ to: '/settings', search: { category: 'rpg' } })}>
              <OpeningIcon name="settings" /> Settings
            </button>
            <button type="button" className="rpg-opening-link" disabled={isBusy} onClick={onWorlds}>
              <OpeningIcon name="worlds" /> Worlds
            </button>
          </nav>
        </header>
        <section className="rpg-opening-front" aria-live="polite">
          <h1>{front?.title || 'Omnix RPG'}</h1>
          <span className="rpg-opening-curve" aria-hidden="true" />
          {front ? (
            <div className="rpg-opening-hero">
              {look ? <span className="rpg-opening-round" aria-hidden="true"><PersonFigure bare look={look} seed={front.id} label="" /></span> : null}
              <div>
                {front.hero?.name ? <strong>{front.hero.name}</strong> : null}
                <p>{placeLine(front)}</p>
                <span className="rpg-opening-rule" aria-hidden="true" />
              </div>
            </div>
          ) : null}
          {recap.data ? (
            <div className="rpg-opening-recap">
              <h2>When last we left <i className="rpg-opening-diamond" aria-hidden="true" /></h2>
              <p>{recap.data}</p>
            </div>
          ) : null}
          {answer && !isReturning ? (
            <p className="rpg-opening-lead">
              {answer.state === 'only_deleted' ? 'You have no campaign open.' : 'No campaign yet. The road is waiting.'}
            </p>
          ) : null}
          {problem ? (
            <p className="rpg-opening-problem" role="alert">
              {failure ? 'You are still on the title screen. ' : 'Your campaigns could not be read. '}{problem}
            </p>
          ) : null}
          <div className="rpg-opening-actions">
            {front ? (
              <RaisedButton ref={enterRef} large disabled={isBusy} onClick={() => onEnter(front)}>
                {isBusy ? 'Entering…' : 'Enter the world'}
              </RaisedButton>
            ) : null}
            {answer && !isReturning ? <RaisedButton large disabled={isBusy} onClick={onNewCampaign}>New campaign</RaisedButton> : null}
            {error ? <RaisedButton large onClick={onRetry}>Try again</RaisedButton> : null}
            {front ? <p className="rpg-opening-still">{`${playedLine(front.last_played, now)} Nothing has moved since then.`.trim()}</p> : null}
          </div>
        </section>
        {isReturning ? (
          <section className="rpg-opening-campaigns" aria-label="Your campaigns">
            <h2><i className="rpg-opening-diamond" aria-hidden="true" /> Your campaigns <i className="rpg-opening-diamond" aria-hidden="true" /></h2>
            <div className="rpg-opening-row">
              {cards.map((card) => (
                <CampaignCard key={card.id} card={card} isFront={card.id === front?.id} onChoose={() => { if (!isBusy) onChooseFront(card); }} />
              ))}
              <button type="button" className="rpg-opening-tile" disabled={isBusy} onClick={onNewCampaign}>
                <OpeningIcon name="add" size={34} /> New campaign
              </button>
            </div>
          </section>
        ) : null}
      </div>
    </section>
  );
}
