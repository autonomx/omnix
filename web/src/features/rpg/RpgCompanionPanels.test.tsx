import { fireEvent, screen, within } from '@testing-library/react';
import { useState } from 'react';
import { describe, expect, it, vi } from 'vitest';
import { renderWithProviders } from '../../test/renderWithProviders';
import { partyCompanion } from './rpgCompanion';
import { RpgCompanionCharacter } from './RpgCompanionCharacter';
import { RpgCompanionPack } from './RpgCompanionPack';
import { companionChosen, RpgPersonTabs } from './RpgPersonTabs';
import type { RpgPartyMemberPreview } from './rpgUiTypes';

const ROW = {
  level: 5, role: 'Soldier', purpose: 'Here to see the mill road safe.',
  fights: [{ label: 'chance to hit', total: '+9', from: [{ name: 'calling', amount: '+2' }, { name: 'level', amount: '+5' }] }],
  checks: [{ label: 'intimidate', total: '+1', from: [] }],
  picks: [{ level: 3, gives: '+1 to hit' }], next_pick: 7,
  places: [
    { slot: 'weapon', name: 'Ash Bow', item_id: 'bow', lent: true, card: { kind: 'bow', now: ['damage 5-12'] } },
    { slot: 'armour' },
    { slot: 'trinket', name: 'Tin Ring', item_id: 'ring', lent: false },
  ],
  spare: [{ slot: 'weapon', name: 'Old Knife' }],
  from_pack: [{ slot: 'weapon', name: 'Long Sword', item_id: 'sword', change: 'damage 5-12 → 10-24', better: true }],
  can_change: true,
};

function member(npcId: string, name: string, row: Record<string, unknown> = ROW): RpgPartyMemberPreview {
  return { avatar: name[0], name, role: 'Lv. 5 Soldier', hp: '12 / 20', percent: 60, npcId, bond: 'Friend', ...partyCompanion({ companion: row }) };
}
const whole = (one: RpgPartyMemberPreview) => {
  if (!one.companion) throw new Error('no sheet');
  return { ...one, companion: one.companion };
};

function Panels({ members }: { members: RpgPartyMemberPreview[] }) {
  const [person, setPerson] = useState('');
  const chosen = companionChosen(members, person);
  return <RpgPersonTabs members={members} onPick={setPerson} person={person}>{chosen ? `${chosen.name}'s panel` : 'the hero'}</RpgPersonTabs>;
}

describe('the row of names', () => {
  it('is not there without companions', () => {
    renderWithProviders(<Panels members={[]} />);
    expect(screen.queryByRole('tablist')).toBeNull();
    expect(screen.getByText('the hero')).toBeVisible();
  });

  it('moves with the arrow keys, round the ends, and one tab at a time is in the tab order', () => {
    renderWithProviders(<Panels members={[member('ana', 'Ana'), member('bo', 'Bo')]} />);
    const you = screen.getByRole('tab', { name: 'You' });
    expect(you).toHaveAttribute('aria-selected', 'true');
    fireEvent.keyDown(you, { key: 'ArrowRight' });
    expect(screen.getByRole('tabpanel', { name: 'Ana' })).toHaveTextContent("Ana's panel");
    expect(screen.getByRole('tab', { name: 'Ana' })).toHaveFocus();
    fireEvent.keyDown(screen.getByRole('tab', { name: 'Ana' }), { key: 'End' });
    expect(screen.getByRole('tabpanel', { name: 'Bo' })).toBeVisible();
    fireEvent.keyDown(screen.getByRole('tab', { name: 'Bo' }), { key: 'ArrowRight' });
    expect(you).toHaveFocus();
    expect(screen.getAllByRole('tab').filter((tab) => tab.tabIndex === 0)).toEqual([you]);
  });

  it('gives the panel back to the hero when the companion chosen leaves', () => {
    const view = renderWithProviders(<Panels members={[member('ana', 'Ana'), member('bo', 'Bo')]} />);
    fireEvent.click(screen.getByRole('tab', { name: 'Bo' }));
    view.rerender(<Panels members={[member('ana', 'Ana')]} />);
    expect(screen.getByRole('tabpanel', { name: 'You' })).toHaveTextContent('the hero');
  });
});

describe("a companion's pack", () => {
  it('shows the three places, takes back what is lent and hands over what fits', () => {
    const onApply = vi.fn();
    renderWithProviders(<RpgCompanionPack member={whole(member('ana', 'Ana'))} onApply={onApply} />);
    expect(screen.getByRole('article', { name: 'Ash Bow' })).toHaveTextContent('yours, lent');
    expect(screen.getByText('damage 5-12')).toBeVisible();
    expect(screen.getByText('No armour')).toBeVisible();
    expect(within(screen.getByRole('article', { name: 'Tin Ring' })).queryByRole('button')).toBeNull();
    expect(within(screen.getByRole('article', { name: 'Old Knife' })).queryByRole('button')).toBeNull();
    fireEvent.click(screen.getByRole('button', { name: 'Take back Ash Bow' }));
    fireEvent.click(screen.getByRole('button', { name: 'Hand Ana the Long Sword' }));
    expect(screen.getByText('damage 5-12 → 10-24')).toBeVisible();
    expect(onApply.mock.calls).toEqual([
      [{ action: 'take_back', item_name: 'Ash Bow', target: 'ana' }],
      [{ action: 'hand', item_name: 'Long Sword', target: 'ana' }],
    ]);
  });

  it('can be read when nothing changes hands, and says why', () => {
    const closed = 'Ana is waiting here: nothing changes hands until you go on together.';
    renderWithProviders(<RpgCompanionPack member={whole(member('ana', 'Ana', { ...ROW, can_change: false, closed }))} onApply={vi.fn()} />);
    expect(screen.getByText(closed)).toBeVisible();
    expect(screen.getByRole('article', { name: 'Ash Bow' })).toBeVisible();
    expect(screen.queryByRole('button')).toBeNull();
  });
});

describe("a companion's character", () => {
  it('says where each number comes from and what is learned, with the picks waiting', () => {
    const onApply = vi.fn();
    renderWithProviders(<RpgCompanionCharacter member={{ ...whole(member('ana', 'Ana')), learn: 1, canPick: ['hit'] }} onApply={onApply} />);
    expect(screen.getByText('Here to see the mill road safe.')).toBeVisible();
    expect(screen.getByText('Friend')).toBeVisible();
    fireEvent.click(screen.getByRole('tab', { name: 'Stats' }));
    expect(screen.getByLabelText('chance to hit +9: calling +2, level +5')).toBeVisible();
    fireEvent.click(screen.getByRole('tab', { name: 'Growth' }));
    expect(screen.getByLabelText('Learned so far')).toHaveTextContent('Level 3 +1 to hit');
    expect(screen.getByText('Learns something next at level 7')).toBeVisible();
    fireEvent.click(screen.getByRole('button', { name: '+1 to hit' }));
    expect(onApply).toHaveBeenCalledWith({ action: 'grow', choice: 'member:ana:hit', ability_name: 'Ana learns +1 to hit' });
  });

  it('says of one who is away only how they were last seen', () => {
    const away = { role: 'Soldier', level: 4, away: { where: 'Waiting at the mill', now: "You don't know how she is now.",
      seen: { when: 'When you last saw her, two days ago:', lines: ['Badly hurt'], gear: [{ name: 'Ash Bow', lent: true }] } } };
    const ana = whole({ ...member('ana', 'Ana', away), hp: '1 / 20' });
    const view = renderWithProviders(<RpgCompanionCharacter member={ana} onApply={vi.fn()} />);
    expect(screen.getByText('Badly hurt')).toBeVisible();
    expect(screen.queryByText(/1 \/ 20/)).toBeNull();
    view.rerender(<RpgCompanionPack member={ana} onApply={vi.fn()} />);
    expect(screen.getByText('Ash Bow (yours, lent)')).toBeVisible();
    expect(screen.queryByRole('button')).toBeNull();
  });
});
