import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useMemo, useState, type KeyboardEvent } from 'react';
import { rpgTacticalGridClient } from './api/rpgTacticalGridClient';
import {
  actorLabel,
  adjacentActors,
  cellKey,
  gridCells,
  reachableCells,
  terrainFamily,
  type RpgGridActor,
  type RpgGridCell,
  type RpgGridPoint,
  type RpgGridTactical,
} from './rpgTacticalGridModel';
import { RpgGridMinimap } from './RpgGridMinimap';
import { DrawnRoomArt, drawnThingsByCell, drawnViewBox, useDrawnRoom, useGridArtSource, type DrawnThing } from './RpgTacticalGridArt';
import { RpgDiceTray, RpgRollOfferCard } from './RpgDice';
import { useRpgDiceSettings } from './rpgDiceSettings';
import type { RpgDiceRollPreview, RpgRollOfferPreview } from './rpgUiTypes';
import './RpgTacticalGrid.css';

const CELL = 56;

interface RpgTacticalGridProps {
  mapInstanceId: string;
  playerActorId: string;
  heroName: string;
  /** A small, read-only preview (the world rail's card). */
  compact?: boolean;
  /** The campaign: a drawn room's grid is drawn over the room's own drawing (maps.md, "One layout"). */
  sessionId?: string;
}

export const rpgTacticalGridQueryKey = (mapInstanceId: string, actorId: string) => ['feature', 'rpg', 'tactical-grid', mapInstanceId, actorId];

function initials(label: string): string {
  return label.split(/\s+/).filter(Boolean).slice(0, 2).map((part) => part[0]!.toUpperCase()).join('') || '?';
}

function titleCase(value: string): string {
  return value.split(/[-_]/).filter(Boolean).map((part) => part[0]!.toUpperCase() + part.slice(1)).join(' ');
}

function mapName(mapId: string): string {
  return titleCase(mapId.slice(mapId.lastIndexOf(':') + 1));
}

function errorText(error: unknown): string {
  const text = error instanceof Error ? error.message : String(error);
  return text.replace(/^.*?(tactical_[a-z_]+|destination_[a-z_]+|stale_[a-z_]+).*$/, '$1').replaceAll('_', ' ');
}

/**
 * The local map as a tactical grid: terrain, what the hero has seen (fog of war), portals, zones and who is where.
 * In combat, on the hero's turn, reachable cells light up: move there, or attack an adjacent enemy. Outside combat
 * the grid shows the place; moving around it happens through the story's turns. In a drawn room the grid lies over
 * the room's drawing, square for square.
 */
export function RpgTacticalGrid({ mapInstanceId, playerActorId, heroName, compact = false, sessionId = '' }: RpgTacticalGridProps) {
  const queryClient = useQueryClient();
  const queryKey = rpgTacticalGridQueryKey(mapInstanceId, playerActorId);
  const viewQuery = useQuery({
    queryKey,
    queryFn: () => rpgTacticalGridClient.observe(mapInstanceId, playerActorId),
    retry: false,
  });
  const view = viewQuery.data;
  const [selected, setSelected] = useState<RpgGridPoint | null>(null);
  const [message, setMessage] = useState('');
  const [hovered, setHovered] = useState('');

  const cells = useMemo(() => (view ? gridCells(view.projection) : []), [view]);
  const tactical: RpgGridTactical = view?.tactical ?? { combat_active: false };
  const yourTurn = Boolean(tactical.combat_active && tactical.your_turn);
  const reachable = useMemo(
    () => (view && yourTurn ? reachableCells(view.projection, playerActorId, tactical.movement_remaining ?? 0) : new Map<string, number>()),
    [view, yourTurn, playerActorId, tactical.movement_remaining],
  );
  const hostile = new Set(tactical.hostile_actor_ids ?? []);
  const actors = view?.projection.actors.filter((actor) => !actor.hidden) ?? [];
  const actorAt = new Map<string, RpgGridActor>();
  for (const actor of actors) actorAt.set(cellKey(actor.cell), actor);
  const player = actors.find((actor) => actor.actor_id === playerActorId);
  const attackable = view && yourTurn && (tactical.actions_remaining ?? 0) > 0
    ? adjacentActors(view.projection, playerActorId).filter((actor) => hostile.has(actor.actor_id))
    : [];

  const settle = (text: string) => {
    setMessage(text);
    void queryClient.invalidateQueries({ queryKey });
    void queryClient.invalidateQueries({ queryKey: ['feature', 'rpg', 'session'] });
  };
  const move = useMutation({
    mutationFn: (destination: RpgGridPoint) => rpgTacticalGridClient.move(mapInstanceId, {
      actorId: playerActorId, destination, campaignRevision: view?.campaign_revision ?? 0,
      mapStateRevision: view?.projection.map_state_revision ?? 0,
    }),
    onSuccess: () => settle('Moved.'),
    onError: (error) => settle(`The move was refused: ${errorText(error)}.`),
  });
  // With Click to roll on, the attack's roll is shown first and Roll makes it (dice.md, Q-124); its dice show after.
  const [offer, setOffer] = useState<{ target: RpgGridActor; roll: RpgRollOfferPreview } | null>(null);
  const [rolled, setRolled] = useState<{ id: string; dice: RpgDiceRollPreview[] } | null>(null);
  const diceSettings = useRpgDiceSettings();
  const attack = useMutation({
    mutationFn: ({ target, rollFirst }: { target: RpgGridActor; rollFirst: boolean }) => rpgTacticalGridClient.attack(mapInstanceId, {
      actorId: playerActorId, targetId: target.actor_id, campaignRevision: view?.campaign_revision ?? 0,
      mapStateRevision: view?.projection.map_state_revision ?? 0, rollFirst,
    }),
    onSuccess: (result, { target }) => {
      if (result?.turn_taken === false && result.roll_offer) {
        setOffer({ target, roll: { ...result.roll_offer, command: '' } });
        setMessage('');
        return;
      }
      setOffer(null);
      setRolled(result?.rolls?.length ? { id: `grid:${target.actor_id}:${Date.now()}`, dice: result.rolls } : null);
      settle(`Attacked ${actorLabel(target.actor_id, playerActorId, heroName, tactical.actor_names)}.`);
    },
    onError: (error) => {
      setOffer(null);
      settle(`The attack was refused: ${errorText(error)}.`);
    },
  });
  const busy = move.isPending || attack.isPending;
  const drawn = useDrawnRoom(sessionId, useGridArtSource(sessionId, view?.projection.map_id ?? '', view?.projection.grid.drawn_from ?? '', view?.campaign_revision ?? 0));
  const things = useMemo(() => (drawn ? drawnThingsByCell(drawn) : new Map<string, DrawnThing>()), [drawn]);

  if (viewQuery.isLoading) return <div className="rpg-grid-empty" role="status">Loading the local map…</div>;
  if (viewQuery.isError || !view) {
    return <div className="rpg-grid-empty" role="alert">The local map could not be loaded: {errorText(viewQuery.error)}.</div>;
  }

  const { width, height } = view.projection.grid;
  const selectedCell: RpgGridCell | null = selected ? cells[selected[1]]?.[selected[0]] ?? null : null;
  const selectedKey = selected ? cellKey(selected) : '';
  const selectedActor = selected ? actorAt.get(selectedKey) ?? null : null;
  // What stands on a square the hero has seen: a drawn room's furniture is named on hover and when selected.
  const thingAt = (cell: RpgGridCell) => (cell.terrain ? things.get(cellKey(cell.point)) ?? null : null);
  const selectedThing = selectedCell ? thingAt(selectedCell) : null;
  const canMoveTo = (point: RpgGridPoint) => reachable.has(cellKey(point)) && !busy;
  const choose = (point: RpgGridPoint) => {
    setSelected(point);
    setMessage('');
  };
  const onBoardKey = (event: KeyboardEvent<SVGSVGElement>) => {
    const current = selected ?? player?.cell ?? [0, 0];
    const step: Record<string, RpgGridPoint> = { ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1] };
    const delta = step[event.key];
    if (delta) {
      event.preventDefault();
      choose([Math.min(width - 1, Math.max(0, current[0] + delta[0])), Math.min(height - 1, Math.max(0, current[1] + delta[1]))]);
    } else if (event.key === 'Enter' && selected && canMoveTo(selected)) {
      event.preventDefault();
      move.mutate(selected);
    }
  };
  const statusLabel = !tactical.combat_active
    ? 'Exploring'
    : yourTurn
      ? `Your turn · ${tactical.movement_remaining ?? 0} movement · ${tactical.actions_remaining ?? 0} action${tactical.actions_remaining === 1 ? '' : 's'}`
      : `${actorLabel(tactical.current_actor_id ?? '', playerActorId, heroName, tactical.actor_names)}'s turn`;

  // The minimap names what the pointer is over: a person, a thing in the room, the area, an exit.
  const cellCaption = (cell: RpgGridCell) => thingAt(cell)?.label
    || (cell.terrain && cell.zone ? cell.zone.name : '')
    || (cell.portal ? `Exit to ${mapName(cell.portal.target.map_id)}` : '');
  const viewBox = drawn ? drawnViewBox(drawn, CELL, width, height) : `0 0 ${width * CELL} ${height * CELL}`;
  const contents = (
    <>
      <defs>
        <pattern id="rpg-grid-unknown" width="12" height="12" patternUnits="userSpaceOnUse" patternTransform="rotate(45)">
          <line x1="0" y1="0" x2="0" y2="12" className="rpg-grid-hatch" />
        </pattern>
      </defs>
      {drawn ? <DrawnRoomArt cell={CELL} definition={drawn} /> : null}
      {cells.flat().map((cell) => {
        const key = cellKey(cell.point);
        const family = terrainFamily(cell.terrain);
        const thing = thingAt(cell);
        // Over a drawing the squares are outlines: open floor framed, the rest left to the art; fog darkens.
        const terrainClass = !drawn ? `rpg-grid-terrain rpg-grid-terrain-${family}`
          : `rpg-grid-terrain-over${family === 'unknown' ? ' rpg-grid-terrain-over-unknown' : cell.terrain?.walkable ? '' : ' rpg-grid-terrain-over-solid'}`;
        return (
          <g key={key} transform={`translate(${cell.point[0] * CELL} ${cell.point[1] * CELL})`}
            className="rpg-grid-cell" data-cell={key}
            onClick={compact ? undefined : () => choose(cell.point)}
            onPointerEnter={compact ? () => setHovered(cellCaption(cell)) : undefined}
            onDoubleClick={compact || !canMoveTo(cell.point) ? undefined : () => move.mutate(cell.point)}>
            {thing ? <title>{thing.label}</title> : null}
            <rect width={CELL} height={CELL} className={terrainClass}
              fill={!drawn && family === 'unknown' ? 'url(#rpg-grid-unknown)' : undefined} />
            {cell.terrain && !cell.visible ? <rect width={CELL} height={CELL} className={drawn ? 'rpg-grid-remembered-over' : 'rpg-grid-remembered'} /> : null}
            {cell.zone && !drawn ? <rect width={CELL} height={CELL} className="rpg-grid-zone" /> : null}
            {reachable.has(key) ? <rect x={3} y={3} width={CELL - 6} height={CELL - 6} rx={6} className="rpg-grid-reachable" /> : null}
            {cell.portal ? <text x={CELL / 2} y={CELL / 2 + 7} className="rpg-grid-portal" aria-hidden="true">⇲</text> : null}
            {key === selectedKey ? <rect x={1.5} y={1.5} width={CELL - 3} height={CELL - 3} rx={5} className="rpg-grid-selected" /> : null}
          </g>
        );
      })}
      {actors.map((actor) => {
        const label = actorLabel(actor.actor_id, playerActorId, heroName, tactical.actor_names);
        const tone = actor.actor_id === playerActorId ? 'player' : hostile.has(actor.actor_id) ? 'hostile' : 'other';
        const sizeX = (actor.footprint_width ?? 1) * CELL;
        const sizeY = (actor.footprint_height ?? 1) * CELL;
        return (
          <g key={actor.actor_id} className={`rpg-grid-token rpg-grid-token-${tone}`} data-actor={actor.actor_id}
            transform={`translate(${actor.cell[0] * CELL + sizeX / 2} ${actor.cell[1] * CELL + sizeY / 2})`}
            onClick={compact ? undefined : () => choose(actor.cell)}
            onPointerEnter={compact ? () => setHovered(actor.actor_id === playerActorId ? `${label} (you)` : label) : undefined}>
            <title>{label}</title>
            <circle r={Math.min(sizeX, sizeY) * 0.36} className="rpg-grid-token-disc" />
            <text y={6} className="rpg-grid-token-label">{initials(label)}</text>
          </g>
        );
      })}
    </>
  );
  const boardLabel = `${mapName(view.projection.map_id)} grid, ${width} by ${height} cells`;

  if (compact) {
    const focus = player ? { x: (player.cell[0] + 0.5) * CELL, y: (player.cell[1] + 0.5) * CELL } : null;
    return (
      <div className="rpg-grid rpg-grid-compact">
        <RpgGridMinimap caption={hovered} focus={focus} viewBox={viewBox}>
          {(transform) => (
            <svg aria-label={boardLabel} className="rpg-grid-board" onPointerLeave={() => setHovered('')} role="img" viewBox={viewBox}>
              <g transform={transform}>{contents}</g>
            </svg>
          )}
        </RpgGridMinimap>
      </div>
    );
  }

  const board = (
    <svg aria-label={boardLabel} className="rpg-grid-board" onKeyDown={onBoardKey} role="img" tabIndex={0} viewBox={viewBox}>
      {contents}
    </svg>
  );

  return (
    <section className="rpg-grid" aria-label="Local tactical map">
      <header className="rpg-grid-status">
        <span className={`rpg-grid-mode${tactical.combat_active ? ' rpg-grid-mode-combat' : ''}`}>{tactical.combat_active ? `Combat · round ${tactical.round ?? 1}` : 'Exploration'}</span>
        <strong>{statusLabel}</strong>
        <small>{tactical.combat_active
          ? yourTurn ? 'Lit cells are within reach: double-click one, or select it and choose Move here.' : 'Waiting for the other side to act.'
          : 'This is what your character has seen. Move around it through your turns; in combat, you move here.'}</small>
      </header>
      <div className="rpg-grid-layout">
        <div className="rpg-grid-board-frame">{board}</div>
        <aside className="rpg-grid-side">
          <section className="rpg-grid-card" aria-label="Selected cell">
            {selectedCell ? (
              <>
                <h4>{selectedActor ? actorLabel(selectedActor.actor_id, playerActorId, heroName, tactical.actor_names) : selectedThing ? selectedThing.label : selectedCell.terrain ? titleCase(selectedCell.terrain.terrain_id) : 'Unexplored'}</h4>
                <dl>
                  <div><dt>Cell</dt><dd>{selectedCell.point[0] + 1}, {selectedCell.point[1] + 1}</dd></div>
                  {selectedCell.terrain ? <div><dt>Terrain</dt><dd>{titleCase(selectedCell.terrain.terrain_id)}{selectedCell.terrain.walkable ? ` · cost ${selectedCell.terrain.movement_cost}` : ' · impassable'}{selectedCell.terrain.blocks_sight ? ' · blocks sight' : ''}</dd></div> : null}
                  {selectedThing ? <div><dt>Here</dt><dd>{selectedThing.description || selectedThing.label}</dd></div> : null}
                  {selectedCell.zone ? <div><dt>Area</dt><dd>{selectedCell.zone.name}</dd></div> : null}
                  {selectedCell.portal ? <div><dt>Exit</dt><dd>To {mapName(selectedCell.portal.target.map_id)}{selectedCell.portal.state && selectedCell.portal.state !== 'open' ? ` (${selectedCell.portal.state})` : ''}</dd></div> : null}
                  {reachable.has(selectedKey) ? <div><dt>Move cost</dt><dd>{reachable.get(selectedKey)}</dd></div> : null}
                </dl>
                {canMoveTo(selectedCell.point) ? <button type="button" className="rpg-grid-action" onClick={() => move.mutate(selectedCell.point)}>Move here</button> : null}
              </>
            ) : <p className="rpg-grid-hint">Select a cell to see its terrain, area and exits.</p>}
            {attackable.map((target) => (
              <button key={target.actor_id} type="button" className="rpg-grid-action rpg-grid-action-danger" disabled={busy}
                onClick={() => attack.mutate({ target, rollFirst: diceSettings.clickToRoll })}>
                Attack {actorLabel(target.actor_id, playerActorId, heroName, tactical.actor_names)}
              </button>
            ))}
            {offer ? (
              <RpgRollOfferCard offer={offer.roll} disabled={busy}
                onRoll={() => attack.mutate({ target: offer.target, rollFirst: false })} />
            ) : null}
            {rolled ? <RpgDiceTray key={rolled.id} id={rolled.id} dice={rolled.dice} animate={diceSettings.animation} /> : null}
            {message ? <p className="rpg-grid-message" role="status">{message}</p> : null}
          </section>
          <section className="rpg-grid-card" aria-label="Who is here">
            <h4>Who is here</h4>
            <ul className="rpg-grid-roster">
              {actors.map((actor) => {
                const label = actorLabel(actor.actor_id, playerActorId, heroName, tactical.actor_names);
                const tone = actor.actor_id === playerActorId ? 'player' : hostile.has(actor.actor_id) ? 'hostile' : 'other';
                return (
                  <li key={actor.actor_id}>
                    <button type="button" onClick={() => choose(actor.cell)}>
                      <span className={`rpg-grid-roster-dot rpg-grid-token-${tone}`} aria-hidden="true">{initials(label)}</span>
                      <span>{label}{actor.actor_id === playerActorId ? ' (you)' : hostile.has(actor.actor_id) ? ' · hostile' : ''}</span>
                    </button>
                  </li>
                );
              })}
            </ul>
          </section>
          <section className="rpg-grid-card rpg-grid-legend" aria-label="Map key">
            <h4>Key</h4>
            <ul>
              {[...new Map(view.projection.grid.terrain_palette.map((rule) => [terrainFamily(rule), rule])).entries()].map(([family, rule]) => (
                <li key={family}><i className={`rpg-grid-swatch rpg-grid-terrain-${family}`} aria-hidden="true" />{titleCase(rule.terrain_id)}{rule.walkable ? '' : ' (blocked)'}</li>
              ))}
              <li><i className="rpg-grid-swatch rpg-grid-swatch-remembered" aria-hidden="true" />Seen before, not in view</li>
              <li><i className="rpg-grid-swatch rpg-grid-swatch-unknown" aria-hidden="true" />Unexplored</li>
              <li><span className="rpg-grid-portal-key" aria-hidden="true">⇲</span>Exit to another map</li>
            </ul>
          </section>
        </aside>
      </div>
    </section>
  );
}

