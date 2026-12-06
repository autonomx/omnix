/* eslint-disable react-hooks/exhaustive-deps -- baseline WP-9.x */
import { useEffect, useLayoutEffect, useRef, useState } from 'react';
import type { DrawingTool } from './drawings/drawingCommands';
import { DRAWING_TOOL_DEFINITIONS } from './drawings/tools/registry';
import { TradingDrawingFavoritesBar, TradingDrawingToolToggles, type FavoriteTool } from './TradingDrawingToolToggles';
import { TradingIcon, type TradingIconName } from './icons/tradingIcons';
import './TradingDrawingTools.css';

type DrawingToolItem = {
  label: string;
  icon: TradingIconName;
  tool?: DrawingTool;
  shortcut?: string;
  /** Marks a catalogue placeholder; a registered tool with the same label makes it available. */
  available?: boolean;
};

type DrawingToolGroup = {
  id: string;
  label: string;
  icon: TradingIconName;
  items: DrawingToolItem[];
};

/** The toolbar catalogue. Items without a `tool` light up once a registered tool has their label. */
export const drawingToolGroups: DrawingToolGroup[] = [
  {
    id: 'cursor',
    label: 'Cursor',
    icon: 'pointer',
    items: [
      { label: 'Cross', icon: 'cross', tool: 'cursor' },
      { label: 'Dot', icon: 'dot', tool: 'dot' },
      { label: 'Arrow', icon: 'arrow', tool: 'arrow' },
      { label: 'Demonstration', icon: 'demonstration', available: false },
      { label: 'Magic', icon: 'magic', available: false },
      { label: 'Eraser', icon: 'eraser', tool: 'eraser' },
    ],
  },
  {
    id: 'lines',
    label: 'Lines',
    icon: 'trend-line',
    items: [
      { label: 'Trend line', icon: 'trend-line', tool: 'trend-line', shortcut: 'Alt + T' },
      { label: 'Ray', icon: 'ray', tool: 'ray' },
      { label: 'Info line', icon: 'info-line', available: false },
      { label: 'Extended line', icon: 'extended-line', available: false },
      { label: 'Trend angle', icon: 'trend-angle', available: false },
      { label: 'Horizontal line', icon: 'horizontal-line', tool: 'horizontal-line', shortcut: 'Alt + H' },
      { label: 'Horizontal ray', icon: 'horizontal-ray', tool: 'horizontal-ray', shortcut: 'Alt + J' },
      { label: 'Vertical line', icon: 'vertical-line', tool: 'vertical-line', shortcut: 'Alt + V' },
      { label: 'Crossline', icon: 'crossline', tool: 'crossline', shortcut: 'Alt + C' },
      { label: 'Price range', icon: 'price-range', tool: 'measurement' },
      { label: 'Date range', icon: 'date-range', available: false },
      { label: 'Date and price range', icon: 'date-price-range', available: false },
    ],
  },
  {
    id: 'channels',
    label: 'Channels',
    icon: 'parallel-channel',
    items: [
      { label: 'Parallel channel', icon: 'parallel-channel', available: false },
      { label: 'Regression trend', icon: 'regression-trend', available: false },
      { label: 'Flat top/bottom', icon: 'flat-top-bottom', available: false },
      { label: 'Disjoint channel', icon: 'disjoint-channel', available: false },
    ],
  },
  {
    id: 'pitchforks',
    label: 'Pitchforks',
    icon: 'pitchfork',
    items: [
      { label: 'Pitchfork', icon: 'pitchfork', available: false },
      { label: 'Schiff pitchfork', icon: 'schiff-pitchfork', available: false },
      { label: 'Modified Schiff pitchfork', icon: 'modified-schiff-pitchfork', available: false },
      { label: 'Inside pitchfork', icon: 'inside-pitchfork', available: false },
    ],
  },
  {
    id: 'fibonacci',
    label: 'Fibonacci',
    icon: 'fib-retracement',
    items: [
      { label: 'Fib retracement', icon: 'fib-retracement', tool: 'fibonacci', shortcut: 'Alt + F' },
      { label: 'Trend-based fib extension', icon: 'fib-extension', available: false },
      { label: 'Fib channel', icon: 'fib-channel', available: false },
      { label: 'Fib time zone', icon: 'fib-time-zone', available: false },
      { label: 'Fib speed resistance fan', icon: 'fib-speed-fan', available: false },
      { label: 'Trend-based fib time', icon: 'fib-time', available: false },
      { label: 'Fib circles', icon: 'fib-circles', available: false },
      { label: 'Fib spiral', icon: 'fib-spiral', available: false },
      { label: 'Fib speed resistance arcs', icon: 'fib-arcs', available: false },
      { label: 'Fib wedge', icon: 'fib-wedge', available: false },
      { label: 'Pitchfan', icon: 'pitchfan', available: false },
    ],
  },
  {
    id: 'gann',
    label: 'Gann',
    icon: 'gann-box',
    items: [
      { label: 'Gann box', icon: 'gann-box', available: false },
      { label: 'Gann square fixed', icon: 'gann-square-fixed', available: false },
      { label: 'Gann square', icon: 'gann-square', available: false },
      { label: 'Gann fan', icon: 'gann-fan', available: false },
    ],
  },
  {
    id: 'chart-patterns',
    label: 'Chart patterns',
    icon: 'xabcd-pattern',
    items: [
      { label: 'XABCD pattern', icon: 'xabcd-pattern', available: false },
      { label: 'Cypher pattern', icon: 'cypher-pattern', available: false },
      { label: 'Head and shoulders', icon: 'head-shoulders', available: false },
      { label: 'ABCD pattern', icon: 'abcd-pattern', available: false },
      { label: 'Triangle pattern', icon: 'triangle-pattern', available: false },
      { label: 'Three drives pattern', icon: 'three-drives', available: false },
    ],
  },
  {
    id: 'elliott-waves',
    label: 'Elliott waves',
    icon: 'elliott-impulse',
    items: [
      { label: 'Elliott impulse wave (1·2·3·4·5)', icon: 'elliott-impulse', available: false },
      { label: 'Elliott correction wave (A·B·C)', icon: 'elliott-correction', available: false },
      { label: 'Elliott triangle wave (A·B·C·D·E)', icon: 'elliott-triangle', available: false },
      { label: 'Elliott double combo wave (W·X·Y)', icon: 'elliott-double-combo', available: false },
      { label: 'Elliott triple combo wave (W·X·Y·X·Z)', icon: 'elliott-triple-combo', available: false },
    ],
  },
  {
    id: 'cycles',
    label: 'Cycles',
    icon: 'sine-line',
    items: [
      { label: 'Cyclic lines', icon: 'cyclic-lines', available: false },
      { label: 'Time cycles', icon: 'time-cycles', available: false },
      { label: 'Sine line', icon: 'sine-line', available: false },
    ],
  },
  {
    id: 'forecasting',
    label: 'Forecasting',
    icon: 'long-position',
    items: [
      { label: 'Long position', icon: 'long-position', available: false },
      { label: 'Short position', icon: 'short-position', available: false },
      { label: 'Position forecast', icon: 'position-forecast', available: false },
      { label: 'Bars pattern', icon: 'bars-pattern', available: false },
      { label: 'Ghost feed', icon: 'ghost-feed', available: false },
      { label: 'Sector', icon: 'sector', available: false },
    ],
  },
  {
    id: 'volume-based',
    label: 'Volume-based',
    icon: 'fixed-range-volume-profile',
    items: [
      { label: 'Anchored VWAP', icon: 'anchored-vwap', available: false },
      { label: 'Fixed range volume profile', icon: 'fixed-range-volume-profile', available: false },
      { label: 'Anchored volume profile', icon: 'anchored-volume-profile', available: false },
    ],
  },
  {
    id: 'measurers',
    label: 'Measurers',
    icon: 'price-range',
    items: [
      { label: 'Price range', icon: 'price-range', tool: 'measurement' },
      { label: 'Date range', icon: 'date-range', available: false },
      { label: 'Date and price range', icon: 'date-price-range', available: false },
      { label: 'AI range', icon: 'ai-range' },
    ],
  },
  {
    id: 'brushes',
    label: 'Brushes',
    icon: 'brush',
    items: [
      { label: 'Brush', icon: 'brush', available: false },
      { label: 'Highlighter', icon: 'highlighter', available: false },
    ],
  },
  {
    id: 'arrows',
    label: 'Arrows',
    icon: 'arrow',
    items: [
      { label: 'Arrow marker', icon: 'arrow-marker', available: false },
      { label: 'Arrow', icon: 'arrow', tool: 'arrow' },
      { label: 'Arrow mark up', icon: 'arrow-mark-up', available: false },
      { label: 'Arrow mark down', icon: 'arrow-mark-down', available: false },
      { label: 'Arrow mark left', icon: 'arrow-mark-left', available: false },
      { label: 'Arrow mark right', icon: 'arrow-mark-right', available: false },
    ],
  },
  {
    id: 'shapes',
    label: 'Shapes',
    icon: 'rectangle',
    items: [
      { label: 'Rectangle', icon: 'rectangle', tool: 'rectangle', shortcut: 'Alt + Shift + R' },
      { label: 'Rotated rectangle', icon: 'rotated-rectangle', available: false },
      { label: 'Path', icon: 'path', available: false },
      { label: 'Circle', icon: 'circle', tool: 'circle' },
      { label: 'Ellipse', icon: 'ellipse', tool: 'ellipse' },
      { label: 'Polyline', icon: 'polyline', available: false },
      { label: 'Triangle', icon: 'triangle', available: false },
      { label: 'Arc', icon: 'arc', available: false },
      { label: 'Curve', icon: 'curve', available: false },
      { label: 'Double curve', icon: 'double-curve', available: false },
    ],
  },
  {
    id: 'text-and-notes',
    label: 'Text and notes',
    icon: 'text',
    items: [
      { label: 'Text', icon: 'text', tool: 'text' },
      { label: 'Note', icon: 'note', available: false },
      { label: 'Anchored note', icon: 'anchored-note', available: false },
      { label: 'Price note', icon: 'price-note', available: false },
      { label: 'Pin', icon: 'pin', available: false },
      { label: 'Table', icon: 'table', available: false },
      { label: 'Callout', icon: 'callout', available: false },
      { label: 'Comment', icon: 'comment', available: false },
      { label: 'Price label', icon: 'price-label', available: false },
      { label: 'Signpost', icon: 'signpost', available: false },
      { label: 'Flag mark', icon: 'flag-mark', available: false },
    ],
  },
  {
    id: 'content',
    label: 'Content',
    icon: 'image',
    items: [
      { label: 'Image', icon: 'image', available: false },
      { label: 'Post', icon: 'post', available: false },
      { label: 'Idea', icon: 'idea', available: false },
    ],
  },
  {
    id: 'emojis',
    label: 'Emojis',
    icon: 'emoji',
    items: [
      { label: 'Emoji picker', icon: 'emoji', available: false },
      { label: 'Stickers', icon: 'stickers', available: false },
      { label: 'Icons', icon: 'icons', available: false },
    ],
  },
  {
    id: 'eraser',
    label: 'Erase',
    icon: 'eraser',
    items: [
      { label: 'Eraser', icon: 'eraser', tool: 'eraser' },
      { label: 'Remove all drawings', icon: 'remove-all', available: false },
    ],
  },
];

const registeredToolsByLabel = new Map<string, DrawingTool>(DRAWING_TOOL_DEFINITIONS.map((definition) => [definition.label, definition.id]));

/** The tool an item selects: its own, or the registered drawing tool with its label. */
export function drawingToolItemTool(item: DrawingToolItem): DrawingTool | undefined {
  return item.tool ?? registeredToolsByLabel.get(item.label);
}

function itemIsAvailable(item: DrawingToolItem): boolean {
  return drawingToolItemTool(item) !== undefined;
}

const favoritesStorageKey = 'omnix.trading.drawing-tool-favorites';

/** The starred tools that can be selected, in toolbar order, for the favourites toolbar (TVP-3.8). */
function favoriteTools(favorites: ReadonlySet<string>): FavoriteTool[] {
  return drawingToolGroups.flatMap((group) => group.items.flatMap((item) => {
    const tool = drawingToolItemTool(item);
    const id = `${group.id}:${item.label}`;
    return tool && favorites.has(id) ? [{ id, label: item.label, icon: item.icon, tool }] : [];
  }));
}

/** TradingView's AI Range has its own button: drag a span, then ask about it (`TradingAiRangePanel`). */
function AiRangeToolButton({ selectedTool, onSelect }: { selectedTool: DrawingTool; onSelect: (tool: DrawingTool) => void }) {
  const active = selectedTool === 'ai-range';
  return (
    <div className="trading-drawing-tool-group">
      <button
        type="button"
        className={`trading-drawing-tool-ai-range${active ? ' active' : ''}`}
        aria-label="AI range"
        aria-pressed={active}
        title="AI range: drag across the chart, then ask about that span"
        onClick={() => onSelect(active ? 'cursor' : 'ai-range')}
      >
        <span aria-hidden="true"><TradingIcon name="ai-range" /></span>
      </button>
    </div>
  );
}

export function TradingDrawingTools({
  selectedTool,
  onSelect,
}: {
  selectedTool: DrawingTool;
  onSelect: (tool: DrawingTool) => void;
}) {
  const rootRef = useRef<HTMLElement | null>(null);
  const menuRef = useRef<HTMLDivElement | null>(null);
  const [openGroup, setOpenGroup] = useState<string | null>(null);
  const [menuPosition, setMenuPosition] = useState({ top: 8, left: 52 });
  const [favorites, setFavorites] = useState<Set<string>>(() => {
    if (typeof window === 'undefined') return new Set<string>();
    try {
      const stored = JSON.parse(window.localStorage.getItem(favoritesStorageKey) ?? '[]') as unknown;
      return new Set(Array.isArray(stored) ? stored.filter((value): value is string => typeof value === 'string') : []);
    } catch {
      return new Set<string>();
    }
  });

  useEffect(() => {
    if (!openGroup) return;
    const closeOnOutsidePointer = (event: PointerEvent) => {
      if (event.target instanceof Node && !rootRef.current?.contains(event.target)) setOpenGroup(null);
    };
    const closeOnEscape = (event: KeyboardEvent) => {
      if (event.key === 'Escape') setOpenGroup(null);
    };
    window.addEventListener('pointerdown', closeOnOutsidePointer);
    window.addEventListener('keydown', closeOnEscape);
    return () => {
      window.removeEventListener('pointerdown', closeOnOutsidePointer);
      window.removeEventListener('keydown', closeOnEscape);
    };
  }, [openGroup]);

  useEffect(() => {
    try {
      window.localStorage.setItem(favoritesStorageKey, JSON.stringify([...favorites]));
    } catch {
      // Favorites remain usable for the current session when storage is unavailable.
    }
  }, [favorites]);

  useLayoutEffect(() => {
    if (!openGroup || !menuRef.current) return;
    const bounds = menuRef.current.getBoundingClientRect();
    const margin = 8;
    const top = Math.max(margin, Math.min(menuPosition.top, window.innerHeight - bounds.height - margin));
    const left = Math.max(margin, Math.min(menuPosition.left, window.innerWidth - bounds.width - margin));
    if (top !== menuPosition.top || left !== menuPosition.left) setMenuPosition({ top, left });
  }, [openGroup]);

  const toggleFavorite = (favoriteId: string) => {
    setFavorites((current) => {
      const next = new Set(current);
      if (next.has(favoriteId)) next.delete(favoriteId);
      else next.add(favoriteId);
      return next;
    });
  };

  return (
    <aside ref={rootRef} className="trading-tools trading-drawing-tools" aria-label="Chart drawing tools">
      {drawingToolGroups.filter((group) => group.id !== 'measurers').map((group) => {
        const isCursorGroup = group.id === 'cursor';
        const selectedItem = group.items.find((item) => drawingToolItemTool(item) === selectedTool);
        const active = selectedTool === 'cursor' && isCursorGroup ? true : selectedItem !== undefined;
        const expanded = openGroup === group.id;
        const activeLabel = selectedItem?.label ?? group.label;
        const activeIcon = selectedItem?.icon ?? group.icon;
        return (
          <div key={group.id} className="trading-drawing-tool-group">
            {isCursorGroup ? (
              <div className="trading-drawing-tool-cursor-control">
                <button
                  type="button"
                  className={active ? 'active' : undefined}
                  aria-label={activeLabel}
                  aria-expanded={expanded}
                  aria-haspopup="menu"
                  title={`${group.label}: ${activeLabel}`}
                  onClick={(event) => {
                    if (openGroup === group.id) {
                      setOpenGroup(null);
                      return;
                    }
                    const bounds = event.currentTarget.getBoundingClientRect();
                    setMenuPosition({ top: bounds.top, left: bounds.right + 7 });
                    setOpenGroup(group.id);
                  }}
                >
                  <span aria-hidden="true"><TradingIcon name={activeIcon} /></span>
                </button>
                <button
                  type="button"
                  className="trading-drawing-tool-cursor-menu-toggle"
                  aria-label="More cursor tools"
                  aria-expanded={expanded}
                  aria-haspopup="menu"
                  title="More cursor tools"
                  onClick={(event) => {
                    if (openGroup === group.id) {
                      setOpenGroup(null);
                      return;
                    }
                    const bounds = event.currentTarget.getBoundingClientRect();
                    setMenuPosition({ top: bounds.top, left: bounds.right + 7 });
                    setOpenGroup(group.id);
                  }}
                >
                  <span aria-hidden="true"><TradingIcon name="chevron-down" size={10} /></span>
                </button>
              </div>
            ) : (
              <button
                type="button"
                className={active ? 'active' : undefined}
                aria-label={activeLabel}
                aria-expanded={expanded}
                aria-haspopup="menu"
                title={`${group.label}: ${activeLabel}`}
                onClick={(event) => {
                  if (openGroup === group.id) {
                    setOpenGroup(null);
                    return;
                  }
                  const bounds = event.currentTarget.getBoundingClientRect();
                  setMenuPosition({ top: bounds.top, left: bounds.right + 7 });
                  setOpenGroup(group.id);
                }}
              >
                <span aria-hidden="true"><TradingIcon name={activeIcon} /></span>
              </button>
            )}
            {expanded ? (
              <div
                ref={menuRef}
                className="trading-drawing-tool-menu"
                role="menu"
                aria-label={group.label}
                style={{ top: menuPosition.top, left: menuPosition.left }}
              >
                <header>{group.label}</header>
                {group.items.map((item) => {
                  const available = itemIsAvailable(item);
                  const favoriteId = `${group.id}:${item.label}`;
                  const favorite = favorites.has(favoriteId);
                  return (
                    <div key={item.label} className={`trading-drawing-tool-row${drawingToolItemTool(item) === selectedTool ? ' selected' : ''}`}>
                      <button
                        type="button"
                        role="menuitem"
                        aria-label={item.label}
                        className="trading-drawing-tool-item"
                        disabled={!available}
                        title={available ? item.label : `${item.label} is not available yet`}
                        onClick={() => {
                          const tool = drawingToolItemTool(item);
                          if (!tool) return;
                          onSelect(tool);
                          setOpenGroup(null);
                        }}
                      >
                        <span className="trading-drawing-tool-glyph" aria-hidden="true"><TradingIcon name={item.icon} /></span>
                        <span className="trading-drawing-tool-label">{item.label}</span>
                        {item.shortcut ? <span className="trading-drawing-tool-shortcut">{item.shortcut}</span> : null}
                        {!available ? <span className="trading-drawing-tool-soon">Soon</span> : null}
                      </button>
                      <button
                        type="button"
                        className="trading-drawing-tool-favorite"
                        aria-label={`${favorite ? 'Remove' : 'Add'} ${item.label} ${favorite ? 'from' : 'to'} favorites`}
                        aria-pressed={favorite}
                        title={favorite ? 'Remove from favorites' : 'Add to favorites'}
                        onClick={(event) => {
                          event.preventDefault();
                          event.stopPropagation();
                          toggleFavorite(favoriteId);
                        }}
                      >
                        <TradingIcon name="star" size={16} filled={favorite} />
                      </button>
                    </div>
                  );
                })}
              </div>
            ) : null}
          </div>
        );
      })}
      <AiRangeToolButton selectedTool={selectedTool} onSelect={onSelect} />
      <TradingDrawingToolToggles />
      <TradingDrawingFavoritesBar tools={favoriteTools(favorites)} selectedTool={selectedTool} onSelect={onSelect} />
    </aside>
  );
}
