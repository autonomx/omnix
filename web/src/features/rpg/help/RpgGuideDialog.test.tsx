import { fireEvent, screen, waitFor } from '@testing-library/react';
import { describe, expect, it, vi } from 'vitest';
import { renderWithProviders } from '../../../test/renderWithProviders';
import { OpeningTop } from '../opening/OpeningTop';
import { guideBlocks, guideWords } from './guideText';
import { RpgGuideDialog } from './RpgGuideDialog';
import guide from './player-guide.md?raw';

describe('How to play', () => {
  it('reads headings, wrapped paragraphs, lists and bold words', () => {
    expect(guideBlocks('# A\n\nOne\ntwo.\n\n- x\n  y\n- z\n\n## B\nThree')).toEqual([
      { kind: 'title', texts: ['A'] }, { kind: 'paragraph', texts: ['One two.'] }, { kind: 'list', texts: ['x y', 'z'] },
      { kind: 'heading', texts: ['B'] }, { kind: 'paragraph', texts: ['Three'] },
    ]);
    expect(guideWords('Press **Roll** now')).toEqual([
      { text: 'Press ', isBold: false }, { text: 'Roll', isBold: true }, { text: ' now', isBold: false },
    ]);
  });

  it('shows the whole guide with no mark left over', () => {
    renderWithProviders(<RpgGuideDialog onClose={vi.fn()} />);
    const dialog = screen.getByRole('dialog', { name: 'How to play' });
    expect(dialog.querySelectorAll('h4')).toHaveLength(guide.match(/^## /gm)?.length ?? 0);
    expect(dialog.textContent).not.toMatch(/\*\*|^#|\]\(|`/);
  });

  it('opens from the title screen, holds the keyboard, and gives it back when closed', async () => {
    renderWithProviders(<OpeningTop disabled={false} onWorlds={vi.fn()} />, { route: '/rpg' });
    const button = await screen.findByRole('button', { name: 'How to play' });
    button.focus();
    fireEvent.click(button);
    const dialog = screen.getByRole('dialog', { name: 'How to play' });
    await waitFor(() => expect(dialog.contains(document.activeElement)).toBe(true));
    fireEvent.keyDown(dialog, { key: 'Escape' });
    expect(screen.queryByRole('dialog')).toBeNull();
    await waitFor(() => expect(button).toHaveFocus());
  });
});
