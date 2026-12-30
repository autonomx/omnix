import { useState } from 'react';
import type { GameMasterTab } from './RpgGameMasterPanel';
import type { RpgCharacterTab } from './RpgLoadoutTabs';
import type { RpgNarrativeTab } from './RpgNarrativeTabs';
import type { RpgPlayPanelId } from './RpgPlayPanels';

interface PanelTabs {
  character?: RpgCharacterTab;
  /** Unnamed, the game master's panel opens on the tab the player last chose. */
  gameMaster?: GameMasterTab;
  journal?: RpgNarrativeTab;
  /** Whose Inventory and Character panels: a companion's id, or '' for the hero. Unnamed, the one last chosen. */
  person?: string;
}

/** The play bar's open panel, and the tab the Journal, Character and Game master panels open on. */
export function useRpgPlayPanel() {
  const [openPanel, setOpenPanel] = useState<RpgPlayPanelId | null>(null);
  const [journalTab, setJournalTab] = useState<RpgNarrativeTab>('journal');
  const [characterTab, setCharacterTab] = useState<RpgCharacterTab>('status');
  const [person, setPerson] = useState('');
  const [gameMasterTab, setGameMasterTab] = useState<GameMasterTab | undefined>(undefined);
  /** Opens a panel (or closes them, with null), on its first tab unless one is named. */
  const openPanelAt = (panel: RpgPlayPanelId | null, tab: PanelTabs = {}) => {
    setJournalTab(tab.journal ?? 'journal');
    setCharacterTab(tab.character ?? 'status');
    setGameMasterTab(tab.gameMaster);
    if (tab.person !== undefined) setPerson(tab.person);
    setOpenPanel(panel);
  };
  return { characterTab, gameMasterTab, journalTab, openPanel, openPanelAt, person, setOpenPanel, setPerson };
}
