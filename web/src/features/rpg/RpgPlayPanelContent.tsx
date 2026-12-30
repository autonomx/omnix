import { lazy, Suspense, type ComponentProps, type ReactNode } from 'react';
import { FeatureSubmitFeedback } from '../../shared/FeatureSubmitFeedback';
import { RpgCompanionCharacter } from './RpgCompanionCharacter';
import { RpgCompanionPack } from './RpgCompanionPack';
import { companionChosen, RpgPersonTabs } from './RpgPersonTabs';
import { RpgCharacterStatsCard } from './RpgCharacterStatsCard';
import { RpgGameMasterPanel, type GameMasterTab } from './RpgGameMasterPanel';
import { RpgLoadoutTabs, type RpgCharacterTab } from './RpgLoadoutTabs';
import { RpgNarrativeTabs, type RpgNarrativeTab } from './RpgNarrativeTabs';
import type { RpgPlayPanelId } from './RpgPlayPanels';
import { RpgPromptsPanel } from './RpgPromptsPanel';
import { RpgSurvivalCard } from './RpgSurvivalCard';
import { RpgTableThemePicker } from './RpgTableThemePicker';
import type { RpgTableThemeId } from './rpgTableThemes';
import type { RpgHeroSummaryPreview, RpgSurvivalPreview } from './rpgUiTypes';
import { RpgVoicesPanel } from './RpgVoicesPanel';
import { RpgWorldPanel } from './RpgWorldPanel';
import { RpgGuiseCard, RpgHearingCard } from './RpgIntrigueCards';
import { RpgOwnedCard } from './RpgOwned';
import { RpgYourCharacterCard } from './RpgYourCharacter';

// Downloaded when the settings are opened.
const RpgSettingsPanel = lazy(async () => ({ default: (await import('./RpgSettingsPanel')).RpgSettingsPanel }));

interface RpgPlayPanelContentProps {
  /** The tab the Character panel opens on. */
  characterTab?: RpgCharacterTab;
  /** The tab the Game master panel opens on; unnamed, the one the player last chose. */
  gameMasterTab?: GameMasterTab;
  heroSummary: RpgHeroSummaryPreview;
  journal: Omit<ComponentProps<typeof RpgNarrativeTabs>, 'initialTab'>;
  journalTab: RpgNarrativeTab;
  loadout: Omit<ComponentProps<typeof RpgLoadoutTabs>, 'section' | 'statusPanel' | 'statsPanel' | 'initialTab'>;
  loadoutFeedback: Pick<ComponentProps<typeof FeatureSubmitFeedback>, 'error' | 'isError' | 'isPending'>;
  /** Plays a button's reading as a turn; absent while one runs. */
  onCardAction?: (command: string, card: Record<string, unknown>) => void;
  onSelectCommand: (command: string) => void;
  /** After a turn the panel itself ran (the settings changed): the story and the sheet as it left them. */
  onTurnApplied?: () => void;
  /** Whose Inventory and Character panels are shown: a companion's id, or '' for the hero. */
  person?: string;
  onPickPerson?: (npcId: string) => void;
  panel: RpgPlayPanelId | null;
  /** The campaign being played: what every panel reads and changes. */
  sessionId: string;
  survival: RpgSurvivalPreview;
  /** The theme this world dresses itself in, for the table theme row's Follow the world (6.7). */
  tableThemeFollows?: RpgTableThemeId;
  /** The map and who is here, on a screen too narrow to keep them beside the story. */
  worldHere?: ReactNode;
  world: Omit<ComponentProps<typeof RpgWorldPanel>, 'animal' | 'here' | 'onCardAction' | 'onSelectCommand' | 'sessionId'>;
}

/** What each of the play bar's panels holds. */
export function RpgPlayPanelContent({
  characterTab = 'status', gameMasterTab, heroSummary, journal, journalTab, loadout, loadoutFeedback, onCardAction, onPickPerson, onSelectCommand, onTurnApplied, panel, person = '',
  sessionId, survival, tableThemeFollows, world, worldHere,
}: RpgPlayPanelContentProps) {
  const members = loadout.partyMembers ?? [];
  const companion = companionChosen(members, person);
  const theirs = companion?.companion ? { ...companion, companion: companion.companion } : undefined;
  const forThem = { isApplying: loadout.isApplyingLoadoutAction, onApply: loadout.onApplyLoadoutAction };
  const heroPack = <RpgLoadoutTabs {...loadout} section="pack" />;
  const heroCharacter = (
    <RpgLoadoutTabs
      {...loadout}
      initialTab={characterTab}
      key={characterTab}
      section="character"
      statsPanel={(
        <RpgCharacterStatsCard hero={heroSummary} />
      )}
      statusPanel={(
        <div className="rpg-character-status">
          <p>{heroSummary.subtitle} · {heroSummary.origin}</p>
          {heroSummary.yourCharacter ? <RpgYourCharacterCard card={heroSummary.yourCharacter} /> : null}
          {heroSummary.owned ? <RpgOwnedCard onCardAction={onCardAction} onSelectCommand={onSelectCommand} owned={heroSummary.owned} /> : null}
          <RpgGuiseCard intrigue={heroSummary.intrigue} />
          <RpgHearingCard intrigue={heroSummary.intrigue} />
          <RpgSurvivalCard onSelectCommand={onSelectCommand} survival={survival} />
        </div>
      )}
    />
  );
  return (
    <>
      {panel === 'pack' || panel === 'character' ? (
        <RpgPersonTabs members={members} onPick={(npcId) => onPickPerson?.(npcId)} person={person}>
          {panel === 'pack' ? (theirs ? <RpgCompanionPack {...forThem} member={theirs} /> : heroPack) : null}
          {panel === 'character' ? (theirs ? <RpgCompanionCharacter {...forThem} member={theirs} /> : heroCharacter) : null}
        </RpgPersonTabs>
      ) : null}
      {panel === 'pack' || panel === 'character' ? (
        <FeatureSubmitFeedback
          {...loadoutFeedback}
          errorPrefix="Your inventory"
          pendingMessage="Working on it…"
          successPrefix="Done"
        />
      ) : null}
      {panel === 'journal' ? <RpgNarrativeTabs {...journal} initialTab={journalTab} key={journalTab} /> : null}
      {panel === 'world' ? (
        <RpgWorldPanel {...world} sessionId={sessionId} animal={heroSummary.animal} here={worldHere} onCardAction={onCardAction} onSelectCommand={onSelectCommand} />
      ) : null}
      {panel === 'game-master' ? <RpgGameMasterPanel initialTab={gameMasterTab} key={gameMasterTab ?? 'last'} sessionId={sessionId} onApplied={onTurnApplied} /> : null}
      {panel === 'voices' ? <RpgVoicesPanel sessionId={sessionId} /> : null}
      {panel === 'settings' ? (
        <>
          <RpgTableThemePicker follows={tableThemeFollows} />
          <Suspense fallback={null}><RpgSettingsPanel sessionId={sessionId} onApplied={onTurnApplied} /></Suspense>
        </>
      ) : null}
      {panel === 'prompts' ? <RpgPromptsPanel sessionId={sessionId} /> : null}
    </>
  );
}
