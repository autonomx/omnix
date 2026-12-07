import { render, screen } from '@testing-library/react';
import { describe, expect, it } from 'vitest';
import { RpgCharacterStatsCard } from './RpgCharacterStatsCard';
import type { RpgAttributePreview } from './rpgUiTypes';

const attributes: RpgAttributePreview[] = [
  { id: 'strength', label: 'Strength', value: 12, modifier: '+1' },
  { id: 'constitution', label: 'Constitution', value: 9, modifier: '-1', growth: 'Health and stamina each level' },
];

describe('RpgCharacterStatsCard', () => {
  it('shows each attribute with its modifier and what it grows', () => {
    render(<RpgCharacterStatsCard hero={{ attributes, pointsWaiting: 0 }} />);

    expect(screen.getByLabelText('Strength 12, modifier +1')).toBeInTheDocument();
    expect(screen.getByText('Health and stamina each level')).toBeInTheDocument();
    expect(screen.queryByRole('status')).not.toBeInTheDocument();  // no points wait
  });

  it('says where waiting points are spent', () => {
    render(<RpgCharacterStatsCard hero={{ attributes, pointsWaiting: 2 }} />);

    expect(screen.getByRole('status')).toHaveTextContent('2 points are waiting. Spend them on the Growth tab');
  });
});
