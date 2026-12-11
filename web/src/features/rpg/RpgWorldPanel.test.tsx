import { fireEvent, screen } from '@testing-library/react';
import { describe, expect, it, vi } from 'vitest';
import { RpgWorldPanel } from './RpgWorldPanel';
import { renderWithProviders } from '../../test/renderWithProviders';

describe('RpgWorldPanel', () => {
  it('shows what the weather does under the Weather row of the conditions', () => {
    const hint = 'You tire faster (×1.25): you are soaked by the storm.';
    renderWithProviders(
      <RpgWorldPanel
        npcRelationships={[]}
        onSelectCommand={vi.fn()}
        partyMembers={[]}
        worldStateRows={[
          { icon: '≋', label: 'Weather', value: 'Heavy Storm', hint },
          { icon: '°', label: 'Temperature', value: '4°C' },
        ]}
      />,
    );
    fireEvent.click(screen.getByRole('tab', { name: 'Conditions' }));

    const weather = screen.getByText('Weather').closest('.rpg-world-state-row');
    expect(weather).toHaveAttribute('title', hint);
    expect(screen.getByText(hint)).toHaveClass('rpg-world-state-hint');
    expect(screen.getByText('Temperature').closest('.rpg-world-state-row')?.querySelector('.rpg-world-state-hint')).toBeNull();
  });
});
