import type { RpgInventoryItemPreview } from './rpgUiTypes';
import type { RpgItemDetailPreview, RpgItemUiAction } from './rpgItemUiState';
import { buildItemDetailPreview } from './rpgItemUiState';
import { useRpgItemDescription } from './useRpgItemDescription';
import './RpgItemPanel.css';

interface RpgItemPanelProps {
  actions: RpgItemUiAction[];
  isPending?: boolean;
  item?: RpgInventoryItemPreview;
  onApplyAction?: (action: RpgItemUiAction) => void;
  /** The campaign: a thing with no description of its own is shown the one written for its world (Q-129). */
  sessionId?: string;
}

const actionIcons: Record<string, string> = {
  use: '✨',
  equip: '🛡️',
  unequip: '🎒',
  drop: '⬇️',
  sell: '🪙',
  hand: '🤝',
};

/** The selected item: what the world says of it, and what the hero can do with it. */
export function RpgItemPanel({ actions, isPending = false, item, onApplyAction, sessionId = '' }: RpgItemPanelProps) {
  const written = useRpgItemDescription(sessionId, item?.itemId ?? '', Boolean(item && !item.description));
  const detail = buildItemDetailPreview(item && written.description ? { ...item, description: written.description } : item,
    { writing: written.pending });

  return (
    <section className="rpg-item-panel" aria-label="Selected item">
      {detail ? <ItemDetailCard detail={detail} /> : null}

      {actions.length ? (
        <div role="group" className="rpg-item-actions" aria-label="Selected item actions">
          <div className="rpg-item-action-toolbar" role="toolbar" aria-label="Selected item contextual actions">
            {actions.map((action) => {
              const disabledReason = isPending
                ? 'Another action is on its way.'
                : action.disabled
                  ? 'Start or load a campaign first.'
                  : null;
              return (
                <button
                  aria-label={action.label}
                  className={`rpg-item-action-icon-button rpg-item-action-${action.kind}`}
                  disabled={Boolean(disabledReason)}
                  key={action.id}
                  onClick={() => onApplyAction?.(action)}
                  title={`${action.label}: ${disabledReason ?? action.detail}`}
                  type="button"
                >
                  <span aria-hidden="true">{actionIcons[action.kind] ?? '•'}</span>
                  <span aria-hidden="true">{action.label}</span>
                </button>
              );
            })}
          </div>
        </div>
      ) : (
        <p className="rpg-item-empty">Select something you carry.</p>
      )}
    </section>
  );
}

function ItemDetailCard({ detail }: { detail: RpgItemDetailPreview }) {
  return (
    <article className="rpg-item-detail-card" aria-label={`Selected item details: ${detail.itemName}`}>
      <header>
        <span className="rpg-item-detail-icon" aria-hidden="true">{detail.icon}</span>
        <div>
          {detail.category ? <p className="eyebrow">{detail.category}</p> : null}
          {detail.size ? <p className="rpg-item-size">{detail.size}</p> : null}
          <h4>{detail.itemName}</h4>
        </div>
        <small>{detail.countLabel}</small>
      </header>
      <p>{detail.summary}</p>
      <dl>
        <div>
          <dt>Status</dt>
          <dd>{detail.status}</dd>
        </div>
      </dl>
    </article>
  );
}
