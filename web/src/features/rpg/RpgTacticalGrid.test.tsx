import { act, fireEvent, screen, waitFor, within } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { renderWithProviders } from '../../test/renderWithProviders';
import { rpgTacticalGridClient } from './api/rpgTacticalGridClient';
import type { RpgMapDefinition } from './api/rpgMapClient';
import drawnFixture from './mapArt/drawnMaps.fixture.json';
import fixture from './rpgTacticalGrid.fixture.json';
import { RpgTacticalGrid } from './RpgTacticalGrid';
import type { RpgGridView } from './rpgTacticalGridModel';

const PLAYER = 'player:rpg_fixture';
const MAP = 'rpg_fixture:map:map:aurelia:arrival-grove:1';

function view(tactical: RpgGridView['tactical']): RpgGridView {
  return { ...(fixture.observe as unknown as RpgGridView), tactical };
}

afterEach(() => vi.restoreAllMocks());

describe('RpgTacticalGrid', () => {
  it('shows the local map, fog of war, who is here and the map key while exploring', async () => {
    vi.spyOn(rpgTacticalGridClient, 'observe').mockResolvedValue(view({ combat_active: false }));
    const { container } = renderWithProviders(<RpgTacticalGrid heroName="Alyndra" mapInstanceId={MAP} playerActorId={PLAYER} />);

    expect(await screen.findByRole('img', { name: 'Arrival Grove grid, 12 by 8 cells' })).toBeInTheDocument();
    expect(screen.getByText('Exploration')).toBeInTheDocument();
    expect(container.querySelectorAll('.rpg-grid-terrain-unknown').length).toBeGreaterThan(0);
    expect(container.querySelectorAll('.rpg-grid-reachable')).toHaveLength(0);
    const roster = screen.getByRole('region', { name: 'Who is here' });
    expect(within(roster).getByText('Alyndra (you)')).toBeInTheDocument();
    expect(within(roster).getByText('Liora Fen')).toBeInTheDocument();

    fireEvent.click(container.querySelector('[data-cell="5,6"]')!);
    const selected = screen.getByRole('region', { name: 'Selected cell' });
    expect(within(selected).getByText('To Starfall Village')).toBeInTheDocument();
    expect(within(selected).queryByRole('button', { name: 'Move here' })).toBeNull();
  });

  it('lights reachable cells on your turn and moves with the revisions the server checks', async () => {
    vi.spyOn(rpgTacticalGridClient, 'observe').mockResolvedValue(view({
      combat_active: true, round: 1, current_actor_id: PLAYER, your_turn: true, movement_remaining: 20, actions_remaining: 1,
      hostile_actor_ids: ['npc:liora-fen'],
    }));
    const move = vi.spyOn(rpgTacticalGridClient, 'move').mockResolvedValue({ ok: true });
    const attack = vi.spyOn(rpgTacticalGridClient, 'attack').mockResolvedValue({ rolls: [] });
    const { container } = renderWithProviders(<RpgTacticalGrid heroName="Alyndra" mapInstanceId={MAP} playerActorId={PLAYER} />);

    expect(await screen.findByText('Your turn · 20 movement · 1 action')).toBeInTheDocument();
    expect(container.querySelectorAll('.rpg-grid-reachable').length).toBeGreaterThan(0);
    fireEvent.click(container.querySelector('[data-cell="4,3"]')!);
    fireEvent.click(screen.getByRole('button', { name: 'Move here' }));
    await waitFor(() => expect(move).toHaveBeenCalledWith(MAP, {
      actorId: PLAYER, destination: [4, 3], campaignRevision: 3, mapStateRevision: fixture.observe.projection.map_state_revision }));

    fireEvent.click(screen.getByRole('button', { name: 'Attack Liora Fen' }));
    await waitFor(() => expect(attack).toHaveBeenCalledWith(MAP, expect.objectContaining({ targetId: 'npc:liora-fen' })));
  });

  it('shows the attack’s roll first, and Roll makes it and lands its dice (dice.md)', async () => {
    vi.spyOn(rpgTacticalGridClient, 'observe').mockResolvedValue(view({
      combat_active: true, round: 1, current_actor_id: PLAYER, your_turn: true, movement_remaining: 20, actions_remaining: 1,
      hostile_actor_ids: ['npc:liora-fen'],
    }));
    const attack = vi.spyOn(rpgTacticalGridClient, 'attack')
      .mockResolvedValueOnce({ turn_taken: false, roll_offer: { label: 'Attack · Liora Fen', low: 1, high: 20, bonus: 3, against: 12,
        against_label: 'Defense', card: {} } })
      .mockResolvedValueOnce({ rolls: [
        { label: 'Attack · Liora Fen', low: 1, high: 20, natural: 15, bonus: 3, total: 18, against: 12, against_label: 'Defense',
          result: 'hit', chosen: true },
        { label: 'Damage', low: 2, high: 7, natural: 5, bonus: 0, total: 5, against: null, against_label: '', result: '' },
      ] });
    renderWithProviders(<RpgTacticalGrid heroName="Alyndra" mapInstanceId={MAP} playerActorId={PLAYER} />);

    fireEvent.click(await screen.findByRole('button', { name: 'Attack Liora Fen' }));
    await waitFor(() => expect(attack).toHaveBeenCalledWith(MAP, expect.objectContaining({ rollFirst: true })));
    const offer = await screen.findByRole('group', { name: 'Attack · Liora Fen: roll d20' });
    expect(within(offer).getByText('Defense')).toBeInTheDocument();
    expect(within(offer).getByText('+3')).toBeInTheDocument();

    fireEvent.click(within(offer).getByRole('button', { name: 'Roll d20' }));
    await waitFor(() => expect(attack).toHaveBeenLastCalledWith(MAP, expect.objectContaining({ rollFirst: false })));
    const dice = await screen.findByRole('group', { name: 'Dice' });
    expect(within(dice).getByText('Damage')).toBeInTheDocument();
    expect(screen.queryByRole('group', { name: 'Attack · Liora Fen: roll d20' })).toBeNull();
  });

  it('waits on another actor’s turn without offering moves', async () => {
    vi.spyOn(rpgTacticalGridClient, 'observe').mockResolvedValue(view({
      combat_active: true, round: 2, current_actor_id: 'npc:liora-fen', your_turn: false, movement_remaining: 60, actions_remaining: 1,
    }));
    const { container } = renderWithProviders(<RpgTacticalGrid heroName="Alyndra" mapInstanceId={MAP} playerActorId={PLAYER} />);

    expect(await screen.findByText("Liora Fen's turn")).toBeInTheDocument();
    expect(container.querySelectorAll('.rpg-grid-reachable')).toHaveLength(0);
  });
});

describe('RpgTacticalGrid as the world rail’s minimap', () => {
  it('zooms toward the hero and back to the whole map, and pans with the arrow keys once zoomed', async () => {
    vi.spyOn(rpgTacticalGridClient, 'observe').mockResolvedValue(view({ combat_active: false }));
    renderWithProviders(<RpgTacticalGrid compact heroName="Alyndra" mapInstanceId={MAP} playerActorId={PLAYER} />);
    const board = await screen.findByRole('img', { name: 'Arrival Grove grid, 12 by 8 cells' });
    const minimap = screen.getByRole('group', { name: /^Minimap/ });
    const transform = () => board.querySelector(':scope > g')!.getAttribute('transform');

    expect(transform()).toBe('matrix(1 0 0 1 0 0)');
    expect(within(minimap).getByRole('button', { name: 'Zoom out' })).toBeDisabled();
    expect(within(minimap).queryByRole('button', { name: 'Show the whole map' })).toBeNull();

    fireEvent.click(within(minimap).getByRole('button', { name: 'Zoom in' }));
    // 1.25x about the hero's square (5,3): its centre, 308,196 in board units, stays where it was.
    expect(transform()).toBe('matrix(1.25 0 0 1.25 -77 -49)');
    fireEvent.keyDown(minimap, { key: 'ArrowRight' });
    expect(transform()).not.toBe('matrix(1.25 0 0 1.25 -77 -49)');

    fireEvent.click(within(minimap).getByRole('button', { name: 'Show the whole map' }));
    expect(transform()).toBe('matrix(1 0 0 1 0 0)');
    expect(screen.queryByRole('heading', { name: 'Who is here' })).toBeNull();  // still the compact card, no side panel
  });

  it('names whoever the pointer is over, and the hero as you', async () => {
    vi.spyOn(rpgTacticalGridClient, 'observe').mockResolvedValue(view({ combat_active: false }));
    const { container } = renderWithProviders(<RpgTacticalGrid compact heroName="Alyndra" mapInstanceId={MAP} playerActorId={PLAYER} />);
    const board = await screen.findByRole('img', { name: 'Arrival Grove grid, 12 by 8 cells' });

    fireEvent.pointerEnter(container.querySelector('[data-actor="npc:liora-fen"]')!);
    expect(screen.getByRole('status')).toHaveTextContent('Liora Fen');
    fireEvent.pointerEnter(container.querySelector(`[data-actor="${PLAYER}"]`)!);
    expect(screen.getByRole('status')).toHaveTextContent('Alyndra (you)');
    fireEvent.pointerEnter(container.querySelector('[data-cell="5,6"]')!);  // the exit
    expect(screen.getByRole('status')).toHaveTextContent('Exit to Starfall Village');
    fireEvent.pointerLeave(board);
    expect(screen.queryByRole('status')).toBeNull();
  });
});

describe('RpgTacticalGrid in a drawn room', () => {
  it('lays the grid over the room’s own drawing, square for square (maps.md, "One layout")', async () => {
    const room = drawnFixture.interior as unknown as RpgMapDefinition;
    const rows = room.terrain!.rows;
    const floor = (code: string) => code !== 'x' && code !== '#';
    const heroRow = rows.findIndex((row) => [...row].some(floor));
    const hero: [number, number] = [[...rows[heroRow]!].findIndex(floor), heroRow];
    const base = fixture.observe as unknown as RpgGridView;
    const drawnView: RpgGridView = {
      ...base,
      tactical: { combat_active: false },
      projection: {
        ...base.projection,
        grid: {
          width: rows[0]!.length, height: rows.length, terrain_rows: rows, unknown_code: '?', drawn_from: room.map_id,
          terrain_palette: [
            { code: 'x', terrain_id: 'outside', walkable: false, movement_cost: 10, blocks_sight: true },
            { code: '#', terrain_id: 'wall', walkable: false, movement_cost: 10, blocks_sight: true },
            ...['.', ',', 'k', 'r', 'y', 'n'].map((code) => ({ code, terrain_id: 'floor_plank', walkable: true, movement_cost: 10, blocks_sight: false })),
          ],
        },
        visible_cells: rows.flatMap((row, y) => [...row].map((_code, x) => [x, y] as [number, number])),
        portals: [], zones: [],
        actors: [{ actor_id: PLAYER, cell: hero }],
      },
    };
    vi.spyOn(rpgTacticalGridClient, 'observe').mockResolvedValue(drawnView);
    const fetched: string[] = [];
    vi.stubGlobal('fetch', vi.fn(async (input: RequestInfo | URL) => {
      const path = typeof input === 'string' ? input : input instanceof URL ? input.href : input.url;
      fetched.push(path);
      if (path.includes('/api/rpg/maps/')) return Response.json({ ok: true, map_id: room.map_id, definition_revision: room.definition_revision, definition: room });
      return new Response('not found', { status: 404 });
    }));
    const { container } = renderWithProviders(
      <RpgTacticalGrid heroName="Alyndra" mapInstanceId="s:map:drawn:s:interior:1" playerActorId={PLAYER} sessionId="s" />);

    await waitFor(() => expect(container.querySelector('.rpg-grid-drawn-art .rpg-interior-art')).not.toBeNull());
    expect(fetched.some((path) => path.includes(encodeURIComponent(room.map_id)) || path.includes(room.map_id))).toBe(true);
    const board = screen.getByRole('img', { name: /grid, 24 by 16 cells/ });
    expect(board.getAttribute('viewBox')).not.toBe(`0 0 ${24 * 56} ${16 * 56}`);  // cropped to the building
    expect(container.querySelectorAll('.rpg-grid-terrain-over').length).toBe(24 * 16);
    expect(container.querySelectorAll('rect.rpg-grid-terrain-floor')).toHaveLength(0);  // no flat colours over the art
    expect(container.querySelector(`[data-actor="${PLAYER}"]`)).not.toBeNull();
    // Its furniture is named on every square it stands on (a 2x2 table at 1600,2400, 200 to a square): on hover…
    for (const square of ['7,10', '8,10', '7,11', '8,11']) {
      expect(container.querySelector(`[data-cell="${square}"] > title`)?.textContent).toBe('Table');
    }
    expect(container.querySelector('[data-cell="9,10"] > title')).toBeNull();
    // …and when the square is selected.
    fireEvent.click(container.querySelector('[data-cell="8,11"]')!);
    expect(within(screen.getByRole('region', { name: 'Selected cell' })).getByRole('heading', { name: 'Table' })).toBeTruthy();
    vi.unstubAllGlobals();
  });

  it('draws an authored site’s ground under the world’s own grid when the map chain says it is drawn from it (Q-77)', async () => {
    const room = drawnFixture.interior as unknown as RpgMapDefinition;
    const groundId = 'interior:generated:location:aurelia:arrival-grove';
    const ground: RpgMapDefinition = {
      ...room, map_id: groundId, objects: [], pieces: [],
      labels: [{ id: 'label:grove:scar', text: 'Meridian Scar', x: 1100, y: 500, priority: 40 }],
      bounds: { x: 0, y: 0, width: 12 * 200, height: 8 * 200 },
      terrain: { cell: 200, rows: Array.from({ length: 8 }, () => 'g'.repeat(12)) },
    };
    vi.spyOn(rpgTacticalGridClient, 'observe').mockResolvedValue(view({ combat_active: false }));
    const fetched: string[] = [];
    const chain = (drawnFromGrid: string) => vi.fn(async (input: RequestInfo | URL) => {
      const path = typeof input === 'string' ? input : input instanceof URL ? input.href : input.url;
      fetched.push(path);
      if (path.endsWith('/map-chain')) {
        return Response.json({ ok: true, session_id: 's', location_id: 'location:aurelia:arrival-grove', chain: ['world:generated', groundId], drawn_from_grid: drawnFromGrid });
      }
      if (path.includes('/api/rpg/maps/')) return Response.json({ ok: true, map_id: groundId, definition_revision: ground.definition_revision, definition: ground });
      return new Response('not found', { status: 404 });
    });
    vi.stubGlobal('fetch', chain('map:aurelia:arrival-grove'));
    const { container } = renderWithProviders(<RpgTacticalGrid heroName="Alyndra" mapInstanceId={MAP} playerActorId={PLAYER} sessionId="s" />);
    await waitFor(() => expect(container.querySelector('.rpg-grid-drawn-art .rpg-interior-art')).not.toBeNull());
    expect(screen.getByRole('img', { name: 'Arrival Grove grid, 12 by 8 cells' })).toBeInTheDocument();
    expect(container.querySelector('.rpg-grid-drawn-art .rpg-map-label')?.textContent).toBe('Meridian Scar');  // its areas named
    vi.unstubAllGlobals();

    fetched.length = 0;  // a chain whose last map is drawn from another grid: this grid stays plain
    vi.stubGlobal('fetch', chain('map:elsewhere'));
    const other = renderWithProviders(<RpgTacticalGrid heroName="Alyndra" mapInstanceId={MAP} playerActorId={PLAYER} sessionId="t" />);
    await waitFor(() => expect(fetched.some((path) => path.endsWith('/map-chain'))).toBe(true));
    // Long enough for the chain's answer to be read and, were it a yes, the drawing asked for and drawn (above it is).
    await act(async () => { await new Promise((resolve) => setTimeout(resolve, 150)); });
    expect(await screen.findAllByRole('img', { name: 'Arrival Grove grid, 12 by 8 cells' })).toHaveLength(2);
    expect(other.container.querySelector('.rpg-grid-drawn-art')).toBeNull();
    expect(fetched.some((path) => path.includes('/api/rpg/maps/'))).toBe(false);
    vi.unstubAllGlobals();
  });

  it('keeps the plain grid where the place has no drawing', async () => {
    vi.spyOn(rpgTacticalGridClient, 'observe').mockResolvedValue(view({ combat_active: false }));
    const { container } = renderWithProviders(<RpgTacticalGrid heroName="Alyndra" mapInstanceId={MAP} playerActorId={PLAYER} sessionId="s" />);
    expect(await screen.findByRole('img', { name: 'Arrival Grove grid, 12 by 8 cells' })).toBeInTheDocument();
    expect(container.querySelector('.rpg-grid-drawn-art')).toBeNull();
  });
});
