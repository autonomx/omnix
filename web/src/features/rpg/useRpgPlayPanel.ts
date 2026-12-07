import { useState } from 'react';
import type { RpgCharacterTab } from './RpgLoadoutTabs';
import type { RpgNarrativeTab } from './RpgNarrativeTabs';
import type { RpgPlayPanelId } from './RpgPlayPanels';

/** The play bar's open panel, and the tab the Journal and Character panels open on. */
export function useRpgPlayPanel() {
  const [openPanel, setOpenPanel] = useState<RpgPlayPanelId | null>(null);
  const [journalTab, setJournalTab] = useState<RpgNarrativeTab>('journal');
  const [characterTab, setCharacterTab] = useState<RpgCharacterTab>('status');
  /** Opens a panel (or closes them, with null), on its first tab unless one is named. */
  const openPanelAt = (panel: RpgPlayPanelId | null, tab: { journal?: RpgNarrativeTab; character?: RpgCharacterTab } = {}) => {
    setJournalTab(tab.journal ?? 'journal');
    setCharacterTab(tab.character ?? 'status');
    setOpenPanel(panel);
  };
  return { characterTab, journalTab, openPanel, openPanelAt, setOpenPanel };
}
