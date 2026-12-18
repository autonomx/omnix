import { useEffect, useRef, useState, type CSSProperties } from 'react';
import { useMotionScope } from '../../design/motion/useMotionScope';
import type { RpgPlayPanelId } from './rpgPlayPanelList';
import { useRpgColumnWidths } from './useRpgColumnWidths';
import { useRpgLayout } from './useRpgLayout';
import { useRpgPlayPanel } from './useRpgPlayPanel';

/**
 * The play screen's frame (play-screen-look.md, 5): its measured layout, the open panel and its tabs, the column
 * widths the player set, and the motion scope. Docked, the panel column starts on the World view, as the right column
 * did; folding it gives the story the room, and it stays folded until the player opens a panel.
 */
export function useRpgPlayScreen() {
  const workstationRef = useRef<HTMLElement | null>(null);
  const layout = useRpgLayout(workstationRef);
  useMotionScope(workstationRef);
  const widths = useRpgColumnWidths();
  const { openPanelAt, setOpenPanel, ...panels } = useRpgPlayPanel();
  const { openPanel } = panels;
  const [panelFolded, setPanelFolded] = useState(false);
  const [openedQuietly, setOpenedQuietly] = useState(false);
  useEffect(() => {
    if (layout !== 'docked' || openPanel || panelFolded) return;
    setOpenedQuietly(true);
    openPanelAt('world');
  }, [layout, openPanel, panelFolded]); // eslint-disable-line react-hooks/exhaustive-deps
  const choosePanel = (panel: RpgPlayPanelId | null, tabs?: Parameters<typeof openPanelAt>[1]) => {
    setOpenedQuietly(false);
    setPanelFolded(panel === null);
    openPanelAt(panel, tabs);
  };
  const gridStyle = {
    ...(widths.hero ? { '--rpg-hero-w': `${widths.hero}rem` } : {}),
    ...(widths.panel ? { '--rpg-panel-w': `${widths.panel}rem` } : {}),
  } as CSSProperties;
  return {
    ...panels, workstationRef, layout, widths, gridStyle, choosePanel,
    isNarrow: layout === 'sheet',
    focusPanelOnOpen: !openedQuietly,
    /** A sheet covers the story, so a command sent from it closes it; a docked panel stays beside the story. */
    closeSheet: () => { if (layout === 'sheet') setOpenPanel(null); },
  };
}
