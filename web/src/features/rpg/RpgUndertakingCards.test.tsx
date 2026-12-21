import { render, screen } from '@testing-library/react';
import { describe, expect, it } from 'vitest';
import { buildUndertakingCards, RpgUndertakingCards } from './RpgUndertakingCards';
import type { RpgSession } from './rpgUiTypes';

const SESSION = {
  undertakings: [
    {
      id: 'undertaking:1:0', title: 'Something Orik is up to', due: 'in 2 days, at night', since: 2, people: [],
      facts: [
        { fact: 'who', text: 'Orik', from: 'seen', state: 'heard', day: 2 },
        { fact: 'when', text: 'in 2 days, at night', from: 'overheard from Orik', state: 'contradicted', day: 2 },
      ],
      over: {},
    },
    { id: 'undertaking:0:3', title: 'Mara: a stall of their own', due: '', facts: [], over: { result: 'It came to nothing.', why: 'They gave it up.' } },
    { title: 'no id: left out' },
  ],
} as unknown as RpgSession;

describe('RpgUndertakingCards', () => {
  it('reads the cards the server made and shows what the hero knows, from whom and how it stands', () => {
    const cards = buildUndertakingCards(SESSION);
    expect(cards.map((card) => card.id)).toEqual(['undertaking:1:0', 'undertaking:0:3']);
    expect(cards[0].over).toBeUndefined();
    render(<RpgUndertakingCards cards={cards} />);
    expect(screen.getByRole('heading', { name: 'What people are up to' })).toBeTruthy();
    expect(screen.getByRole('article', { name: 'Something Orik is up to' })).toBeTruthy();
    expect(screen.getByText(/overheard from Orik, doubtful/)).toBeTruthy();
    expect(screen.getByText('It came to nothing. They gave it up.')).toBeTruthy();
  });

  it('shows nothing when the hero knows of nobody\'s plans', () => {
    const { container } = render(<RpgUndertakingCards cards={buildUndertakingCards({} as RpgSession)} />);
    expect(container.innerHTML).toBe('');
  });
});
