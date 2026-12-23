/**
 * The tactical grid of a local map (settlement, dungeon, interior, encounter), as an observer's projection shows it
 * (GET/POST /api/rpg/map-instances/{id}/observers/{actor}/...). What the hero's points reach is the server's word:
 * each square's price, and what it is worth, come with the view (docs/rpg/design/action-points.md, 8 and 9).
 */

export type RpgGridPoint = [number, number];

export interface RpgGridTerrainRule {
  code: string;
  terrain_id: string;
  walkable: boolean;
  movement_cost: number;
  blocks_sight: boolean;
}

export interface RpgGridActor {
  actor_id: string;
  cell: RpgGridPoint;
  facing?: string;
  footprint_width?: number;
  footprint_height?: number;
  hidden?: boolean;
}

export interface RpgGridPortal {
  portal_id: string;
  source: { map_id: string; cell: RpgGridPoint };
  target: { map_id: string; cell: RpgGridPoint };
  state?: string;
}

export interface RpgGridZone {
  zone_id: string;
  name: string;
  cells: RpgGridPoint[];
}

export interface RpgGridProjection {
  map_instance_id: string;
  map_id: string;
  map_state_revision: number;
  observer_actor_id: string;
  visible_cells: RpgGridPoint[];
  known_cells: RpgGridPoint[];
  grid: {
    width: number;
    height: number;
    terrain_rows: string[];
    terrain_palette: RpgGridTerrainRule[];
    unknown_code: string;
    /** The drawn room this grid is (maps.md, "One layout"): drawn under it. */
    drawn_from?: string;
  };
  portals: RpgGridPortal[];
  zones: RpgGridZone[];
  actors: RpgGridActor[];
}

/** A square the hero's points walk to: its price, whether they could still strike from it, and how many foes would
 * strike them as they go. */
export interface RpgGridSquare {
  cell: RpgGridPoint;
  cost: number;
  strikes: boolean;
  blows: number;
}

/** The observer's turn in combat (read-only; the tactical commands check it again). */
export interface RpgGridTactical {
  combat_active: boolean;
  round?: number;
  current_actor_id?: string;
  your_turn?: boolean;
  /** The hero's points: what is left, of how many, and where they come from in the game's words. */
  points_left?: number;
  max_points?: number;
  from?: string;
  /** Nothing has been done in this turn yet: what takes a whole turn can still be done. */
  first?: boolean;
  /** The defence that ending the turn now would give. */
  end_defence?: number;
  prices?: { blow: number; step_clear?: number };
  shoots?: boolean;
  /** What the weapon in hand has left to shoot; empty for one that uses nothing up (ammunition.md, 9). */
  ammunition?: { text?: string; ready?: number; low?: boolean; uses?: string; reload?: number; can_reload?: boolean };
  /** The foes a blow gets to from where the hero stands. */
  targets?: string[];
  squares?: RpgGridSquare[];
  /** What foes gather, and the squares it strikes when their turn comes (powers.md, 7). */
  gathering?: Array<{ actor_id: string; name: string; cells: RpgGridPoint[] }>;
  hostile_actor_ids?: string[];
  /** The fight's foes by name (their ids are the fight's own). */
  actor_names?: Record<string, string>;
}

export interface RpgGridView {
  projection: RpgGridProjection;
  campaign_revision: number | null;
  tactical: RpgGridTactical;
}

export interface RpgGridCell {
  point: RpgGridPoint;
  /** Null where the observer has never seen the cell. */
  terrain: RpgGridTerrainRule | null;
  visible: boolean;
  zone: RpgGridZone | null;
  portal: RpgGridPortal | null;
}

export const cellKey = ([column, row]: RpgGridPoint): string => `${column},${row}`;

export function gridCells(projection: RpgGridProjection): RpgGridCell[][] {
  const palette = new Map(projection.grid.terrain_palette.map((rule) => [rule.code, rule]));
  const visible = new Set(projection.visible_cells.map(cellKey));
  const zones = new Map<string, RpgGridZone>();
  for (const zone of projection.zones) for (const cell of zone.cells) zones.set(cellKey(cell), zone);
  const portals = new Map(projection.portals.map((portal) => [cellKey(portal.source.cell), portal]));
  return Array.from({ length: projection.grid.height }, (_row, row) => Array.from({ length: projection.grid.width }, (_column, column) => {
    const point: RpgGridPoint = [column, row];
    const code = projection.grid.terrain_rows[row]?.[column] ?? projection.grid.unknown_code;
    const key = cellKey(point);
    return {
      point,
      terrain: code === projection.grid.unknown_code ? null : palette.get(code) ?? null,
      visible: visible.has(key),
      zone: zones.get(key) ?? null,
      portal: portals.get(key) ?? null,
    };
  }));
}

function footprint(actor: RpgGridActor, anchor: RpgGridPoint = actor.cell): RpgGridPoint[] {
  const cells: RpgGridPoint[] = [];
  for (let dy = 0; dy < (actor.footprint_height ?? 1); dy += 1) {
    for (let dx = 0; dx < (actor.footprint_width ?? 1); dx += 1) cells.push([anchor[0] + dx, anchor[1] + dy]);
  }
  return cells;
}

/** The actors next to the given one (touching its footprint, diagonals included). */
export function adjacentActors(projection: RpgGridProjection, actorId: string): RpgGridActor[] {
  const actor = projection.actors.find((item) => item.actor_id === actorId);
  if (!actor) return [];
  const around = new Set(footprint(actor).flatMap(([column, row]) => [-1, 0, 1].flatMap((dx) => [-1, 0, 1].map((dy) => cellKey([column + dx, row + dy])))));
  return projection.actors.filter((item) => item.actor_id !== actorId && !item.hidden && footprint(item).some((cell) => around.has(cellKey(cell))));
}

/** A readable name for an actor id ("npc:liora-fen" is "Liora Fen"). */
export function actorLabel(actorId: string, playerActorId: string, heroName: string, names: Record<string, string> = {}): string {
  if (actorId === playerActorId) return heroName || 'You';
  if (names[actorId]) return names[actorId];
  const name = actorId.includes(':') ? actorId.slice(actorId.lastIndexOf(':') + 1) : actorId;
  return name.split(/[-_]/).filter(Boolean).map((part) => part[0]!.toUpperCase() + part.slice(1)).join(' ') || actorId;
}

/** The colour family a terrain is drawn in, from its id and its rules. */
export function terrainFamily(rule: RpgGridTerrainRule | null): string {
  if (!rule) return 'unknown';
  const id = rule.terrain_id.toLowerCase();
  if (/water|river|lake|sea/.test(id)) return 'water';
  if (/void|chasm|pit|abyss/.test(id)) return 'void';
  if (/wall|cliff|rock|collapsed/.test(id)) return 'wall';
  if (/door|gate|portal/.test(id)) return 'door';
  if (/road|path|bridge|cobble/.test(id)) return 'road';
  if (/forest|tree|wood(?!-floor)|thicket/.test(id)) return 'forest';
  if (/moss|vine|root/.test(id)) return 'moss';
  if (/floor|stone|tile|plank/.test(id)) return 'floor';
  if (/counter|table|furniture|crate/.test(id)) return 'furniture';
  if (/grass|meadow|field|dirt/.test(id)) return 'grass';
  return rule.walkable ? 'grass' : 'wall';
}
