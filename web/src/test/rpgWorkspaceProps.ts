import type { RpgWorkspaceProps } from '../features/rpg/RpgWorkspace';

/** What the opening hands the play screen, with nothing behind its callbacks: a test gives the ones it looks at. */
export function rpgWorkspaceProps(sessionId: string, title?: string): Omit<RpgWorkspaceProps, 'module'> {
  const nothing = () => undefined;
  return {
    campaign: { id: sessionId, title, lastPlayedMs: Date.now() },
    onEnterCampaign: nothing,
    onFailed: nothing,
    onNewCampaign: nothing,
    onOpenWorlds: nothing,
    onReady: nothing,
    onTitleScreen: nothing,
  };
}
