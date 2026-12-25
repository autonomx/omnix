import { fireEvent, screen, within } from '@testing-library/react';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import type { OmnixModuleDefinition } from '../../app/modules';
import { RpgCampaignMenu } from './RpgCampaignMenu';
import { RpgWorkspaceHeader } from './RpgWorkspaceHeader';
import { resetRpgLauncherSlotsForTests } from './rpgLauncherSlots';
import { previewSessionSummary } from '../../test/rpgUiFixtures';
import { renderWithProviders } from '../../test/renderWithProviders';

const rpgModule: OmnixModuleDefinition = {
  id: 'rpg',
  label: 'RPG',
  route: '/rpg',
  summary: 'Run deterministic RPG campaigns.',
};

const headerProps = {
  isLiveDataExpanded: false,
  isPlayerRailCollapsed: false,
  module: rpgModule,
  onOpenWorlds: () => undefined,
  onTitleScreen: () => undefined,
  onToggleLiveData: () => undefined,
  onTogglePlayerRail: () => undefined,
  selectedSessionSummary: previewSessionSummary,
  submitStatus: 'ready',
};

describe('RpgWorkspaceHeader', () => {
  beforeEach(() => {
    window.localStorage.clear();
    resetRpgLauncherSlotsForTests();
  });

  it('offers the campaign settings under More when a campaign is open, and opens them', () => {
    const onOpenSettings = vi.fn();
    const { unmount } = renderWithProviders(<RpgWorkspaceHeader {...headerProps} onOpenSettings={onOpenSettings} />);
    fireEvent.click(screen.getByRole('button', { name: 'More' }));
    fireEvent.click(screen.getByRole('button', { name: 'Settings' }));
    expect(onOpenSettings).toHaveBeenCalledTimes(1);
    unmount();

    renderWithProviders(<RpgWorkspaceHeader {...headerProps} />);  // no campaign: nothing to set
    fireEvent.click(screen.getByRole('button', { name: 'More' }));
    expect(screen.queryByRole('button', { name: 'Settings' })).not.toBeInTheDocument();
  });

  it('offers Prompts under More only where the prompt inspector is on for this person', () => {
    const onOpenPrompts = vi.fn();
    const { unmount } = renderWithProviders(<RpgWorkspaceHeader {...headerProps} onOpenPrompts={onOpenPrompts} />);
    fireEvent.click(screen.getByRole('button', { name: 'More' }));
    fireEvent.click(screen.getByRole('button', { name: 'Prompts' }));
    expect(onOpenPrompts).toHaveBeenCalledTimes(1);
    unmount();

    renderWithProviders(<RpgWorkspaceHeader {...headerProps} />);
    fireEvent.click(screen.getByRole('button', { name: 'More' }));
    expect(screen.queryByRole('button', { name: 'Prompts' })).not.toBeInTheDocument();
  });

  it('replaces runtime status options with a full world lore view', () => {
    renderWithProviders(<RpgWorkspaceHeader {...headerProps} />);

    expect(screen.queryByLabelText('RPG runtime status')).not.toBeInTheDocument();
    expect(screen.queryByText('Replay-preserving')).not.toBeInTheDocument();
    expect(screen.queryByText('/rpg')).not.toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: 'More' }));
    expect(screen.getByRole('button', { name: 'World Lore' })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Hide player rail' })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Expand live data' })).toHaveAttribute('aria-expanded', 'false');

    fireEvent.click(screen.getByRole('button', { name: 'World Lore' }));

    const loreDialog = screen.getByRole('dialog', { name: previewSessionSummary.title });
    expect(within(loreDialog).getByRole('heading', { name: previewSessionSummary.title })).toBeInTheDocument();

    fireEvent.click(within(loreDialog).getByRole('button', { name: 'Back to Play' }));
    expect(screen.queryByRole('dialog', { name: previewSessionSummary.title })).not.toBeInTheDocument();
  });

  it('leaves for the title screen, and for the worlds from the campaign menu it does not own', async () => {
    const onOpenWorlds = vi.fn();
    const onTitleScreen = vi.fn();
    renderWithProviders(
      <>
        <RpgCampaignMenu
          isPending={false}
          liveSessionId=""
          onEnterCampaign={vi.fn()}
          onNewCampaign={vi.fn()}
          onTitleScreen={vi.fn()}
          onTurnApplied={vi.fn()}
          sessionSummaries={[previewSessionSummary]}
        />
        <RpgWorkspaceHeader {...headerProps} onOpenWorlds={onOpenWorlds} onTitleScreen={onTitleScreen} />
      </>
    );
    fireEvent.click(screen.getByRole('button', { name: 'Title screen' }));
    expect(onTitleScreen).toHaveBeenCalledTimes(1);

    fireEvent.click(screen.getByRole('button', { name: 'Campaign Menu' }));
    const launcher = await screen.findByRole('dialog', { name: 'Campaign Menu' });
    fireEvent.click(await within(launcher).findByRole('button', { name: /^Worlds & Campaigns/ }));
    expect(onOpenWorlds).toHaveBeenCalledTimes(1);
  });
});
