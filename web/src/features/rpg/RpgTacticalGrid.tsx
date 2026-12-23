import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useMemo, useState, type KeyboardEvent } from 'react';
import { ApiError } from '../../api/errors';
import { rpgTacticalGridClient, type RpgTacticalResult } from './api/rpgTacticalGridClient';
import { pointsWords, pricePointer, RpgActionPoints, RpgShotsLeft } from './RpgActionPoints';
import { RpgGridKey, RpgGridRoster, RpgGridTurn, drawsWords, initials, titleCase, toneOf, type RpgGridAsk } from './RpgGridTurn';
import {
  actorLabel,
  adjacentActors,
  cellKey,
  gridCells,
  terrainFamily,
  type RpgGridActor,
  type RpgGridCell,
  type RpgGridPoint,
  type RpgGridSquare,
  type RpgGridTactical,
} from './rpgTacticalGridModel';
import { RpgGridMinimap } from './RpgGridMinimap';
import { DrawnRoomArt, drawnThingsByCell, drawnViewBox, useDrawnRoom, useGridArtSource, type DrawnThing } from './RpgTacticalGridArt';
import { RpgDiceTray, RpgRollOfferCard } from './RpgDice';
import { useRpgDiceSettings } from './rpgDiceSettings';
import { recordRpgTurnOffers } from './rpgTurnOffers';
import { showRpgTurnCharacter } from './rpgTurnUiStore';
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
  /** Plays one of the fight's own actions, as its card does: ending the turn, stepping clear. */
  onCommand?: (command: string, card: Record<string, unknown>) => void;
}

export const rpgTacticalGridQueryKey = (mapInstanceId: string, actorId: string) => ['feature', 'rpg', 'tactical-grid', mapInstanceId, actorId];

function mapName(mapId: string): string {
  return titleCase(mapId.slice(mapId.lastIndexOf(':') + 1));
}

function errorText(error: unknown): string {
  const text = error instanceof Error ? error.message : String(error);
  return text.replace(/^.*?(tactical_[a-z_]+|destination_[a-z_]+|stale_[a-z_]+).*$/, '$1').replaceAll('_', ' ');
}

/** What the fight said no to, in its own words, and the foes it asks about first ("Go anyway?"). */
function fightRefusal(error: unknown): { said: string; asks: string[] } | null {
  if (!(error instanceof ApiError)) return null;
  try {
    const detail = JSON.parse(error.detail) as { error?: string; detail?: string; asks?: string[] };
    return detail.error === 'fight_refused' && detail.detail ? { said: detail.detail, asks: detail.asks ?? [] } : null;
  } catch {
    return null;
  }
}

/**
 * The local map as a tactical grid: terrain, what the hero has seen (fog of war), portals, zones and who is where.
 * In combat, on the hero's turn, the squares their points reach light up, those they could still strike from apart,
 * and one a foe would strike them for leaving to says how many would (action-points.md, 8). Outside combat
 * the grid shows the place; moving around it happens through the story's turns. In a drawn room the grid lies over
 * the room's drawing, square for square.
 */
export function RpgTacticalGrid({ mapInstanceId, playerActorId, heroName, compact = false, sessionId = '', onCommand }: RpgTacticalGridProps) {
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
  const reachable = new Map<string, RpgGridSquare>((yourTurn ? tactical.squares ?? [] : []).map((square) => [cellKey(square.cell), square]));
  // The squares a foe's gathered power will strike, by what it is called (powers.md, 7).
  const threatened = new Map<string, string>((tactical.gathering ?? []).flatMap((power) => power.cells.map((cell): [string, string] => [cellKey(cell), power.name])));
  const hostile = new Set(tactical.hostile_actor_ids ?? []);
  const actors = view?.projection.actors.filter((actor) => !actor.hidden) ?? [];
  const actorAt = new Map<string, RpgGridActor>();
  for (const actor of actors) actorAt.set(cellKey(actor.cell), actor);
  const nameOf = (actorId: string) => actorLabel(actorId, playerActorId, heroName, tactical.actor_names);
  const player = actors.find((actor) => actor.actor_id === playerActorId);
  const beside = Boolean(view && yourTurn && adjacentActors(view.projection, playerActorId).some((actor) => hostile.has(actor.actor_id)));
  const [asked, setAsked] = useState<RpgGridAsk | null>(null);

  const settle = (text: string, done?: RpgTacticalResult) => {
    setMessage([text, ...(done?.notices ?? [])].filter(Boolean).join(' '));
    setAsked(null);
    if (done?.suggestions && sessionId) recordRpgTurnOffers(sessionId, { suggestions: done.suggestions });
    showRpgTurnCharacter(sessionId, done?.your_character ?? null);
    void queryClient.invalidateQueries({ queryKey });
    void queryClient.invalidateQueries({ queryKey: ['feature', 'rpg', 'session'] });
  };
  const move = useMutation({
    mutationFn: ({ destination, leaving }: { destination: RpgGridPoint; leaving?: string[] }) => rpgTacticalGridClient.move(mapInstanceId, {
      actorId: playerActorId, destination, ...(leaving ? { leaving } : {}), campaignRevision: view?.campaign_revision ?? 0,
      mapStateRevision: view?.projection.map_state_revision ?? 0,
    }),
    onSuccess: (done) => settle(done.lines?.join(' ') || 'Moved.', done),
    onError: (error, { destination }) => {
      const refusal = fightRefusal(error);
      settle(refusal ? (refusal.asks.length ? '' : refusal.said) : `The move was refused: ${errorText(error)}.`);
      if (refusal?.asks.length) setAsked({ destination, ...refusal });
    },
  });
  // With Click to roll on, the attack's roll is shown first and Roll makes it (dice.md, Q-124); its dice show after.
  const [offer, setOffer] = useState<{ target: RpgGridActor; roll: RpgRollOfferPreview } | null>(null);
  const [rolled, setRolled] = useState<{ id: string; dice: RpgDiceRollPreview[] } | null>(null);
  const diceSettings = useRpgDiceSettings();
  const attack = useMutation({
    mutationFn: ({ target, rollFirst, keep = false }: { target: RpgGridActor; rollFirst: boolean; keep?: boolean }) => rpgTacticalGridClient.attack(mapInstanceId, {
      actorId: playerActorId, targetId: target.actor_id, campaignRevision: view?.campaign_revision ?? 0,
      mapStateRevision: view?.projection.map_state_revision ?? 0, rollFirst, keep,
    }),
    onSuccess: (result, { target }) => {
      if (result?.turn_taken === false && result.roll_offer) {
        setOffer({ target, roll: { ...result.roll_offer, command: '' } });
        setMessage('');
        return;
      }
      setOffer(null);
      setRolled(result?.rolls?.length ? { id: `grid:${target.actor_id}:${Date.now()}`, dice: result.rolls } : null);
      settle(result?.lines?.join(' ') || `Attacked ${nameOf(target.actor_id)}.`, result);
    },
    onError: (error) => {
      setOffer(null);
      settle(fightRefusal(error)?.said ?? `The attack was refused: ${errorText(error)}.`);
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
    setAsked(null);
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
      move.mutate({ destination: selected });
    }
  };
  const statusLabel = !tactical.combat_active
    ? 'Exploring'
    : yourTurn
      ? 'Your turn'
      : `${nameOf(tactical.current_actor_id ?? '')}'s turn`;

  const squarePointer = (square: RpgGridSquare) => {
    const { onPointerEnter, onPointerLeave } = pricePointer(square.cost);
    return { onPointerEnter, onPointerLeave };
  };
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
            {...(compact ? { onPointerEnter: () => setHovered(cellCaption(cell)) } : reachable.has(key) ? squarePointer(reachable.get(key)!) : {})}
            onDoubleClick={compact || !canMoveTo(cell.point) ? undefined : () => move.mutate({ destination: cell.point })}>
            {thing ? <title>{thing.label}</title> : null}
            <rect width={CELL} height={CELL} className={terrainClass}
              fill={!drawn && family === 'unknown' ? 'url(#rpg-grid-unknown)' : undefined} />
            {cell.terrain && !cell.visible ? <rect width={CELL} height={CELL} className={drawn ? 'rpg-grid-remembered-over' : 'rpg-grid-remembered'} /> : null}
            {cell.zone && !drawn ? <rect width={CELL} height={CELL} className="rpg-grid-zone" /> : null}
            {reachable.has(key) ? (
              <rect x={3} y={3} width={CELL - 6} height={CELL - 6} rx={6}
                className={`rpg-grid-reachable${reachable.get(key)!.strikes ? ' rpg-grid-strikes' : ''}`} />
            ) : null}
            {threatened.has(key) ? <rect x={1} y={1} width={CELL - 2} height={CELL - 2} className="rpg-grid-threatened"><title>{threatened.get(key)} strikes here next</title></rect> : null}
            {reachable.get(key)?.blows ? (
              <text x={CELL - 8} y={17} className="rpg-grid-draws"><title>{drawsWords(reachable.get(key)!.blows)}</title>⚔{reachable.get(key)!.blows}</text>
            ) : null}
            {cell.portal ? <text x={CELL / 2} y={CELL / 2 + 7} className="rpg-grid-portal" aria-hidden="true">⇲</text> : null}
            {key === selectedKey ? <rect x={1.5} y={1.5} width={CELL - 3} height={CELL - 3} rx={5} className="rpg-grid-selected" /> : null}
          </g>
        );
      })}
      {actors.map((actor) => {
        const label = nameOf(actor.actor_id);
        const tone = toneOf(actor.actor_id, playerActorId, hostile);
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

  const selectedSquare = selectedCell ? reachable.get(selectedKey) ?? null : null;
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
        {yourTurn && tactical.max_points ? <RpgActionPoints from={tactical.from} left={tactical.points_left ?? 0} most={tactical.max_points} quiet /> : null}
        {tactical.combat_active && tactical.ammunition?.text ? <RpgShotsLeft low={Boolean(tactical.ammunition.low)} text={tactical.ammunition.text} /> : null}
        <small>{tactical.combat_active
          ? yourTurn ? `Lit squares are as far as your points go, and the gold ones are where you could still ${tactical.shoots ? 'shoot' : 'strike'} from: double-click one, or select it and choose Move here.` : 'Waiting for the other side to act.'
          : 'This is what your character has seen. Move around it through your turns; in combat, you move here.'}</small>
      </header>
      <div className="rpg-grid-layout">
        <div className="rpg-grid-board-frame">{board}</div>
        <aside className="rpg-grid-side">
          <section className="rpg-grid-card" aria-label="Selected cell">
            {selectedCell ? (
              <>
                <h4>{selectedActor ? nameOf(selectedActor.actor_id) : selectedThing ? selectedThing.label : selectedCell.terrain ? titleCase(selectedCell.terrain.terrain_id) : 'Unexplored'}</h4>
                <dl>
                  <div><dt>Cell</dt><dd>{selectedCell.point[0] + 1}, {selectedCell.point[1] + 1}</dd></div>
                  {selectedCell.terrain ? <div><dt>Terrain</dt><dd>{titleCase(selectedCell.terrain.terrain_id)}{selectedCell.terrain.walkable ? ` · cost ${selectedCell.terrain.movement_cost}` : ' · impassable'}{selectedCell.terrain.blocks_sight ? ' · blocks sight' : ''}</dd></div> : null}
                  {selectedThing ? <div><dt>Here</dt><dd>{selectedThing.description || selectedThing.label}</dd></div> : null}
                  {selectedCell.zone ? <div><dt>Area</dt><dd>{selectedCell.zone.name}</dd></div> : null}
                  {selectedCell.portal ? <div><dt>Exit</dt><dd>To {mapName(selectedCell.portal.target.map_id)}{selectedCell.portal.state && selectedCell.portal.state !== 'open' ? ` (${selectedCell.portal.state})` : ''}</dd></div> : null}
                  {selectedSquare ? <div><dt>To walk there</dt><dd>{pointsWords(selectedSquare.cost)}{selectedSquare.strikes ? `, with enough left to ${tactical.shoots ? 'shoot' : 'strike'}` : ''}</dd></div> : null}
                  {threatened.has(selectedKey) ? <div><dt>Danger</dt><dd>{threatened.get(selectedKey)} strikes here on its user's next turn</dd></div> : null}
                  {selectedSquare?.blows ? <div><dt>As you go</dt><dd>{drawsWords(selectedSquare.blows)}</dd></div> : null}
                </dl>
                {selectedSquare && !asked && canMoveTo(selectedCell.point) ? (
                  <button type="button" className="rpg-grid-action" aria-label={`Move here, ${pointsWords(selectedSquare.cost)}`}
                    onClick={() => move.mutate({ destination: selectedCell.point })} {...pricePointer(selectedSquare.cost)}>
                    Move here · {selectedSquare.cost}
                  </button>
                ) : null}
              </>
            ) : <p className="rpg-grid-hint">Select a cell to see its terrain, area and exits.</p>}
            {yourTurn ? (
              <RpgGridTurn asked={asked} beside={beside} busy={busy} nameOf={nameOf} onAsked={setAsked} onCommand={onCommand}
                onAttack={(target, keep) => attack.mutate({ target, rollFirst: !keep && diceSettings.clickToRoll, keep })}
                onMove={(destination, leaving) => move.mutate({ destination, leaving })}
                tactical={tactical} targets={actors.filter((actor) => tactical.targets?.includes(actor.actor_id))} />
            ) : null}
            {offer ? (
              <RpgRollOfferCard offer={offer.roll} disabled={busy}
                onRoll={() => attack.mutate({ target: offer.target, rollFirst: false })} />
            ) : null}
            {rolled ? <RpgDiceTray key={rolled.id} id={rolled.id} dice={rolled.dice} animate={diceSettings.animation} /> : null}
            {message ? <p className="rpg-grid-message" role="status">{message}</p> : null}
          </section>
          <RpgGridRoster actors={actors} hostile={hostile} nameOf={nameOf} onChoose={choose} playerActorId={playerActorId} />
          <RpgGridKey palette={view.projection.grid.terrain_palette} tactical={tactical} />
        </aside>
      </div>
    </section>
  );
}

