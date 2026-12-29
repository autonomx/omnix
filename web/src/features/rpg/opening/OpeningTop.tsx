import { useNavigate } from '@tanstack/react-router';
import { useState, type ReactNode } from 'react';
import { RpgGuideDialog } from '../help/RpgGuideDialog';
import { OpeningIcon } from './openingIcons';

/** The line over every opening page: the way back, where there is one, and what stands beside the game. */
export function OpeningTop({ children, disabled, onBack, onWorlds }: { children?: ReactNode; disabled: boolean; onBack?: () => void; onWorlds: () => void }) {
  const navigate = useNavigate();
  const [isGuideOpen, setIsGuideOpen] = useState(false);
  return (
    <header className={`rpg-opening-top${onBack ? ' has-back' : ''}${children ? ' has-more' : ''}`}>
      <span className="rpg-opening-brand">Omnix RPG</span>
      <span className="rpg-opening-rule" aria-hidden="true" />
      <nav aria-label="Beside the game">
        {onBack ? (
          <button type="button" className="rpg-opening-link" disabled={disabled} onClick={onBack}>
            <OpeningIcon name="back" /> Title screen
          </button>
        ) : null}
        <button type="button" className="rpg-opening-link" disabled={disabled} onClick={() => void navigate({ to: '/settings', search: { category: 'rpg' } })}>
          <OpeningIcon name="settings" /> Settings
        </button>
        <button type="button" className="rpg-opening-link" disabled={disabled} onClick={onWorlds}>
          <OpeningIcon name="worlds" /> Worlds
        </button>
        <button type="button" className="rpg-opening-link" disabled={disabled} onClick={() => setIsGuideOpen(true)}>
          <OpeningIcon name="guide" /> How to play
        </button>
        {children}
      </nav>
      {isGuideOpen ? <RpgGuideDialog onClose={() => setIsGuideOpen(false)} /> : null}
    </header>
  );
}
