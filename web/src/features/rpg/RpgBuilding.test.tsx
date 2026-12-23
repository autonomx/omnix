import { fireEvent, screen } from '@testing-library/react';
import { describe, expect, it, vi } from 'vitest';
import { renderWithProviders } from '../../test/renderWithProviders';
import { RpgOwnedCard } from './RpgOwned';
import { RpgPlotsHere } from './RpgPlotsHere';
import { buildOwned, buildPlots } from './rpgPlaces';

const card = { family: 'build', target_id: 'build:house:lot:3' };
const offer = { label: 'Build a house', command: 'I ask what a house costs.', card };
const plots = { asked: 'Orik', why_not: '', plots: [{ id: 'lot:3', where: 'by the mill', offers: [offer] }, { id: 'lot:4' }],
  kinds: [{ kind: 'house', plot: '2 gold', building: '9 gold', least: '5 gold' }] };

describe('the plots to build on', () => {
  it('says what a building costs and asks for a plot as a turn', () => {
    const onCardAction = vi.fn();
    const { container } = renderWithProviders(
      <RpgPlotsHere onCardAction={onCardAction} onSelectCommand={vi.fn()} plots={buildPlots({ plots })} />);
    expect(container).toHaveTextContent('You ask Orik.');
    expect(container).toHaveTextContent('A house: the plot 2 gold, the building at most 9 gold; at least 5 gold when you order it.');
    fireEvent.click(screen.getByText('Build a house'));
    expect(onCardAction).toHaveBeenCalledWith(offer.command, card);
  });

  it('says why there is none, and shows nothing where nobody answers', () => {
    const { container } = renderWithProviders(
      <RpgPlotsHere onSelectCommand={vi.fn()} plots={buildPlots({ plots: { asked: 'Orik', why_not: 'There is no plot left.', plots: [], kinds: [] } })} />);
    expect(container).toHaveTextContent('There is no plot left.');
    expect(buildPlots({})).toBeUndefined();
  });
});

describe('what the hero owns', () => {
  const session = {
    holdings: [
      { id: 'h1', kind: 'house', tenure: 'own', name: 'The Long House', town: 'Haven', label: 'Damaged', costs: '4 copper a week to keep', owed: '8 copper',
        rooms: 'a stable', offers: [{ label: 'Add a guest room', command: 'I ask what it would cost to add a guest room to The Long House.' }] },
      { id: 'h2', kind: 'stall', tenure: 'rent', name: '', town: 'Haven', costs: 'rent paid for 3 more days' },
    ],
    my_works: [{ id: 'work:haven:1', name: 'the workshop you are having built', town: 'Haven', far: 'half done', paid: '3 gold', more: '2 gold',
      waits: 'waiting for coin', offers: [{ label: 'Give it up', command: 'I give it up.' }] }],
  };

  it('lists the holdings and the works, and puts a line in the composer where no turn can be played', () => {
    const onSelectCommand = vi.fn();
    renderWithProviders(<RpgOwnedCard onSelectCommand={onSelectCommand} owned={buildOwned(session)!} />);
    const group = screen.getByRole('region', { name: 'What you own' });
    expect(group).toHaveTextContent('A house, The Long House in Haven, with a stable: damaged 4 copper a week to keep; you owe 8 copper');
    expect(group).toHaveTextContent('A rented stall in Haven rent paid for 3 more days');
    expect(group).toHaveTextContent('the workshop you are having built in Haven: half done, waiting for coin. You have put in 3 gold; it can still ask for 2 gold.');
    fireEvent.click(screen.getByRole('button', { name: 'Give it up' }));
    expect(onSelectCommand).toHaveBeenCalledWith('I give it up.');
    fireEvent.click(screen.getByRole('button', { name: 'Add a guest room' }));
    expect(onSelectCommand).toHaveBeenCalledWith('I ask what it would cost to add a guest room to The Long House.');
  });

  it('is absent for a hero with nothing', () => { expect(buildOwned({})).toBeUndefined(); });
});
