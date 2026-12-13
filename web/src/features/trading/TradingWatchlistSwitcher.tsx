import { useEffect, useMemo, useRef, useState } from 'react';
import { TradingIcon } from './icons/tradingIcons';
import {
  WATCHLIST_FLAG_COLORS,
  WATCHLIST_FLAG_LABELS,
  flagListId,
  flaggedInstrumentIds,
  upgradeWatchlistPayload,
  watchlistSymbolIds,
  type WatchlistFlagColor,
  type WatchlistFlagsPayload,
} from './tradingWatchlistModel';
import type { TradingDocument } from './tradingTypes';

export type WatchlistSwitcherList = { id: string; name: string; count: number };

export function flagListName(color: WatchlistFlagColor): string {
  return `${WATCHLIST_FLAG_LABELS[color]} flags`;
}

/** The switcher's entries: every saved list, then each flag colour in use (or open), with their symbol counts. */
export function useWatchlistSwitcherLists(
  records: readonly TradingDocument[],
  flagsPayload: WatchlistFlagsPayload,
  flagColor: WatchlistFlagColor | null,
): { lists: WatchlistSwitcherList[]; flagLists: WatchlistSwitcherList[] } {
  return useMemo(() => ({
    lists: records.map((record) => {
      const payload = upgradeWatchlistPayload(record.payload);
      return { id: record.record_id, name: payload.name, count: watchlistSymbolIds(payload).length };
    }),
    flagLists: WATCHLIST_FLAG_COLORS
      .filter((color) => color === flagColor || flagsPayload.flags.some((flag) => flag.color === color))
      .map((color) => ({ id: flagListId(color), name: flagListName(color), count: flaggedInstrumentIds(flagsPayload, color).length })),
  }), [flagColor, flagsPayload, records]);
}

/**
 * FirstChartView's watchlist heading (FCV-6): the open list's name is a button whose menu lists every
 * watchlist with its symbol count, the generated flag lists, and the list actions.
 */
export function TradingWatchlistSwitcher({
  lists,
  flagLists,
  activeId,
  activeName,
  canEdit,
  canDelete,
  onSelect,
  onCreate,
  onRename,
  onDelete,
}: {
  lists: readonly WatchlistSwitcherList[];
  flagLists: readonly WatchlistSwitcherList[];
  activeId: string;
  activeName: string;
  canEdit: boolean;
  canDelete: boolean;
  onSelect: (id: string) => void;
  onCreate: () => void;
  onRename: () => void;
  onDelete: () => void;
}) {
  const [open, setOpen] = useState(false);
  const rootRef = useRef<HTMLDivElement>(null);
  const triggerRef = useRef<HTMLButtonElement>(null);
  const menuRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!open) return;
    menuRef.current?.querySelector<HTMLButtonElement>('[aria-checked=true]')?.focus();
    const onPointer = (event: PointerEvent) => {
      if (event.target instanceof Node && !rootRef.current?.contains(event.target)) setOpen(false);
    };
    const onKey = (event: KeyboardEvent) => {
      if (event.key === 'Escape') {
        setOpen(false);
        triggerRef.current?.focus();
        return;
      }
      if (event.key !== 'ArrowDown' && event.key !== 'ArrowUp') return;
      const items = Array.from(menuRef.current?.querySelectorAll<HTMLButtonElement>('button') ?? []).filter((item) => !item.disabled);
      if (items.length === 0) return;
      const index = items.indexOf(document.activeElement as HTMLButtonElement);
      const step = event.key === 'ArrowDown' ? 1 : items.length - 1;
      items[index < 0 ? 0 : (index + step) % items.length]?.focus();
      event.preventDefault();
    };
    window.addEventListener('pointerdown', onPointer);
    window.addEventListener('keydown', onKey);
    return () => {
      window.removeEventListener('pointerdown', onPointer);
      window.removeEventListener('keydown', onKey);
    };
  }, [open]);

  const run = (action: () => void) => {
    setOpen(false);
    action();
  };

  const choice = (list: WatchlistSwitcherList) => (
    <button
      key={list.id}
      type="button"
      role="menuitemradio"
      aria-checked={list.id === activeId}
      aria-label={`Select watchlist ${list.name}`}
      onClick={() => run(() => onSelect(list.id))}
    >
      <span className="trading-watchlist-switcher-name">{list.name}</span>
      <span className="trading-watchlist-switcher-count">{list.count}</span>
      {list.id === activeId ? <TradingIcon name="check" size={16} /> : <span aria-hidden="true" />}
    </button>
  );

  return (
    <div className="trading-watchlist-switcher" ref={rootRef}>
      <button
        ref={triggerRef}
        type="button"
        className="trading-watchlist-switcher-trigger"
        aria-label="Switch watchlist"
        aria-haspopup="menu"
        aria-expanded={open}
        title="Switch watchlist"
        onClick={() => setOpen((value) => !value)}
      >
        <span className="trading-watchlist-switcher-current">{activeName}</span>
        <TradingIcon name="chevron-down" size={14} />
      </button>
      {open ? (
        <div ref={menuRef} className="trading-watchlist-switcher-menu" role="menu" aria-label="Watchlists">
          <div className="trading-watchlist-switcher-caption" aria-hidden="true">
            <span>Your watchlists</span>
            <span>{lists.length}</span>
          </div>
          <div role="group" aria-label="Your watchlists">{lists.map(choice)}</div>
          {flagLists.length ? (
            <div role="group" aria-label="Flagged lists">
              <div className="trading-watchlist-switcher-caption" aria-hidden="true"><span>Flagged lists</span></div>
              {flagLists.map(choice)}
            </div>
          ) : null}
          <div className="trading-watchlist-switcher-actions" role="group" aria-label="Watchlist actions">
            <button type="button" role="menuitem" onClick={() => run(onCreate)}>Create new list</button>
            <button type="button" role="menuitem" onClick={() => run(onRename)} disabled={!canEdit}>Rename</button>
            <button type="button" role="menuitem" onClick={() => run(onDelete)} disabled={!canDelete}>Delete</button>
          </div>
        </div>
      ) : null}
    </div>
  );
}
