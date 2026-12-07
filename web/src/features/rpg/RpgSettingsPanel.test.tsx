import { fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { RpgSettingsPanel } from './RpgSettingsPanel';

const NEED = (key: string, label: string, value = 'normal') => ({
  key, label, description: `How fast ${label.toLowerCase()} rises as you play.`, value, default: 'normal', harder: 1,
  options: [{ value: 'off', label: 'Off' }, { value: 'slow', label: 'Slow' }, { value: 'normal', label: 'Normal' },
    { value: 'fast', label: 'Fast' }],
});
const SETTINGS = (hardcore = false, thirst = 'normal') => ({
  ok: true, session_id: 'campaign:test', hardcore,
  groups: [
    { id: 'survival', label: 'Survival needs', settings: [NEED('hunger', 'Hunger'), NEED('thirst', 'Thirst', thirst)] },
    { id: 'economy', label: 'Economy & growth', settings: [{
      key: 'experience', label: 'Experience', description: 'How much experience pays.', value: 'normal',
      default: 'normal', harder: -1,
      options: [{ value: 'slow', label: 'Slow' }, { value: 'normal', label: 'Normal' }, { value: 'fast', label: 'Fast' }],
    }] },
  ],
});

function serve(hardcore = false, answer: { status: number; body: unknown } = { status: 200, body: {} }) {
  const posts: unknown[] = [];
  let thirst = 'normal';
  vi.stubGlobal('fetch', vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
    const isRequest = typeof input === 'object' && 'method' in input;
    const method = (isRequest ? (input as Request).method : init?.method) ?? 'GET';
    if (method === 'POST') {
      const text = isRequest ? await (input as Request).clone().text() : String(init?.body ?? '');
      const body = JSON.parse(text) as { settings: Record<string, string> };
      posts.push(body);
      if (answer.status === 200) thirst = body.settings.thirst ?? thirst;
      return new Response(JSON.stringify(answer.body), { status: answer.status });
    }
    return new Response(JSON.stringify(SETTINGS(hardcore, thirst)), { status: 200 });
  }));
  return posts;
}

describe('RpgSettingsPanel', () => {
  afterEach(() => {
    vi.unstubAllGlobals();
    window.localStorage.clear();
  });

  it('shows each setting by group and applies the choices made as one turn', async () => {
    window.localStorage.setItem('omnix:rpg:selected-session-id', 'campaign:test');
    const posts = serve();
    const applied = vi.fn();
    render(<RpgSettingsPanel onApplied={applied} />);

    const thirst = await screen.findByRole('radiogroup', { name: 'Thirst' });
    expect(screen.getByRole('group', { name: 'Survival needs' })).toBeInTheDocument();
    expect(within(thirst).getByRole('radio', { name: 'Normal' })).toBeChecked();
    expect(screen.getByRole('button', { name: 'Apply change' })).toBeDisabled();

    fireEvent.click(within(thirst).getByRole('radio', { name: 'Off' }));
    fireEvent.click(within(screen.getByRole('radiogroup', { name: 'Experience' })).getByRole('radio', { name: 'Fast' }));
    fireEvent.click(screen.getByRole('button', { name: 'Apply 2 changes' }));

    await waitFor(() => expect(screen.getByRole('status')).toHaveTextContent('Settings changed: Thirst Off, Experience Fast.'));
    expect(posts).toEqual([{ command: 'Settings: Thirst Off, Experience Fast.', settings: { thirst: 'off', experience: 'fast' } }]);
    expect(applied).toHaveBeenCalledTimes(1);
    expect(within(screen.getByRole('radiogroup', { name: 'Thirst' })).getByRole('radio', { name: 'Off' })).toBeChecked();
  });

  it('in a hardcore campaign offers only what is harder, and says why the game refused', async () => {
    window.localStorage.setItem('omnix:rpg:selected-session-id', 'campaign:test');
    serve(true, { status: 409, body: { detail: { ok: false, detail: 'The settings are already so.' } } });
    render(<RpgSettingsPanel />);

    const hunger = await screen.findByRole('radiogroup', { name: 'Hunger' });
    expect(screen.getByText(/hardcore campaign: its settings can only get harder/)).toBeInTheDocument();
    expect(within(hunger).getByRole('radio', { name: 'Slow' })).toBeDisabled();
    expect(within(hunger).getByRole('radio', { name: 'Fast' })).toBeEnabled();
    const experience = screen.getByRole('radiogroup', { name: 'Experience' });
    expect(within(experience).getByRole('radio', { name: 'Fast' })).toBeDisabled(); // more experience is easier
    expect(within(experience).getByRole('radio', { name: 'Slow' })).toBeEnabled();

    fireEvent.click(within(hunger).getByRole('radio', { name: 'Fast' }));
    fireEvent.click(screen.getByRole('button', { name: 'Apply change' }));
    await waitFor(() => expect(screen.getByRole('status')).toHaveTextContent('The settings are already so.'));
  });
});
