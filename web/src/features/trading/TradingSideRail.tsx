import type { TradingSideTab } from './TradingSidePanel';
import { TradingIcon, type TradingIconName } from './icons/tradingIcons';
import './TradingSideRail.css';
import { PRODUCT_NAME } from '../../shared/productIdentity';

const railTabs: Array<{ id: TradingSideTab; label: string; icon: TradingIconName }> = [
  { id: 'pine', label: `${PRODUCT_NAME} Scripts`, icon: 'braces' },
  { id: 'objects', label: 'Object tree', icon: 'object-tree' },
  { id: 'paper', label: 'Trade', icon: 'trade' },
  { id: 'intelligence', label: 'Symbol Intelligence', icon: 'symbol-intelligence' },
  { id: 'journal', label: 'Automatic Journal', icon: 'journal' },
  { id: 'prospective', label: 'Evidence', icon: 'evidence' },
  { id: 'watchlist', label: 'Watchlist', icon: 'watchlist' },
  { id: 'alerts', label: 'Alerts', icon: 'alerts' },
  { id: 'indicators', label: 'Indicators', icon: 'indicators' },
  { id: 'news', label: 'News', icon: 'news' },
  { id: 'research', label: 'Research', icon: 'magic' },
  { id: 'layout', label: 'Layout', icon: 'layout' },
];

export function TradingSideRail({
  activeTab,
  collapsed,
  onSelectTab,
  onToggle,
}: {
  activeTab: TradingSideTab;
  collapsed: boolean;
  onSelectTab: (tab: TradingSideTab) => void;
  onToggle: () => void;
}) {
  return (
    <aside className="trading-side-rail" aria-label="Trading side panel rail">
      <button
        type="button"
        className="trading-side-rail-toggle"
        aria-label={collapsed ? 'Expand right panel' : 'Collapse right panel'}
        title={collapsed ? 'Expand right panel' : 'Collapse right panel'}
        onClick={onToggle}
      >
        <TradingIcon name={collapsed ? 'chevron-left' : 'chevron-right'} size={16} />
      </button>
      <nav aria-label="Trading side panel shortcuts">
        {railTabs.map((tab) => (
          <button
            key={tab.id}
            type="button"
            className={activeTab === tab.id ? 'active' : undefined}
            aria-label={tab.label}
            aria-pressed={activeTab === tab.id}
            title={tab.label}
            onClick={() => {
              if (!collapsed && activeTab === tab.id) {
                onToggle();
                return;
              }
              onSelectTab(tab.id);
              if (collapsed) onToggle();
            }}
          >
            <span aria-hidden="true"><TradingIcon name={tab.icon} /></span>
          </button>
        ))}
      </nav>
    </aside>
  );
}
