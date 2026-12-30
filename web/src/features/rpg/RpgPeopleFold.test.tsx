import { fireEvent, render, screen } from '@testing-library/react';
import { describe, expect, it } from 'vitest';
import { PEOPLE_SHOWN, RpgPeopleMore, useRpgPeopleFold } from './RpgPeopleFold';
import type { RpgPersonHerePreview } from './rpgUiTypes';

function List({ keep, people }: { keep?: string; people: RpgPersonHerePreview[] }) {
  const fold = useRpgPeopleFold(people, keep);
  return (
    <>
      {fold.shown.map((person) => <span data-testid="person" key={person.id}>{person.name}</span>)}
      <RpgPeopleMore fold={fold} />
    </>
  );
}

const town = (count: number, more: (index: number) => Partial<RpgPersonHerePreview> = () => ({})): RpgPersonHerePreview[] =>
  Array.from({ length: count }, (_, index) => ({ id: `npc:${index}`, name: `Person ${index}`, ...more(index) }));
const names = () => screen.queryAllByTestId('person').map((row) => row.textContent);

describe('the people here, folded', () => {
  it('shows a small room whole, and eight of a town with the number of the others', () => {
    const { unmount } = render(<List people={town(PEOPLE_SHOWN)} />);
    expect(names()).toHaveLength(8);
    expect(screen.queryByRole('button')).toBeNull();
    unmount();
    render(<List people={town(25)} />);
    expect(names()).toHaveLength(8);
    fireEvent.click(screen.getByRole('button', { name: 'and 17 more' }));
    expect(names()).toHaveLength(25);
    fireEvent.click(screen.getByRole('button', { name: 'Show fewer' }));
    expect(names()).toHaveLength(8);
  });

  it('never folds away someone with something for the hero, nor whoever the hero talks to', () => {
    render(<List keep="npc:20" people={town(25, (index) => ({ forYou: index < 11 }))} />);
    expect(names()).toEqual([...Array.from({ length: 11 }, (_, index) => `Person ${index}`), 'Person 20']);
    expect(screen.getByRole('button', { name: 'and 13 more' })).toBeTruthy();
  });

  it('gives companions no place among the eight', () => {
    render(<List people={town(12, (index) => ({ companion: index < 3 }))} />);
    expect(names()).toHaveLength(11);
    expect(screen.getByRole('button', { name: 'and 1 more' })).toBeTruthy();
  });

  it('finds anyone present by name or trade, the ones already shown too', () => {
    render(<List people={town(25, (index) => ({ trade: index === 2 || index === 19 ? 'Chandler' : 'porter' }))} />);
    fireEvent.click(screen.getByRole('button', { name: 'and 17 more' }));
    const box = screen.getByRole('searchbox', { name: 'Find someone here by name or trade' });
    fireEvent.change(box, { target: { value: ' chand ' } });
    expect(names()).toEqual(['Person 2', 'Person 19']);
    fireEvent.change(box, { target: { value: 'person 24' } });
    expect(names()).toEqual(['Person 24']);
    fireEvent.change(box, { target: { value: 'nobody' } });
    expect(names()).toEqual([]);
    expect(screen.getByRole('status').textContent).toContain('Nobody here');
  });
});
