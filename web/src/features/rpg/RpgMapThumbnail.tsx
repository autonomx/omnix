import { useRef, type ReactNode } from 'react';
import { keepPreviousData, useQuery } from '@tanstack/react-query';
import {
  getRpgMapChain,
  getRpgMapDefinition,
  getRpgMapOverlay,
  type RpgMapDefinition,
  type RpgMapOverlay,
} from './api/rpgMapClient';
import { MapArtLayer, mapArtPackOf, useKnownOnMap, type MapArtPackId } from './mapArt/MapArtLayer';
import { rpgMapDefinitionQueryKey } from './RpgMapHierarchyNav';
import { useDefinitionFollowsOverlay } from './RpgMapSurface';
import './RpgMapThumbnail.css';

interface RpgMapThumbnailProps {
  /** What shows when the campaign has no drawn map here (a campaign without drawn maps, or one still loading). */
  fallback: ReactNode;
  /** Where the hero is, by name: the map's name. */
  place: string;
  /** Changes whenever the campaign does (a turn, a move): the map is asked for again. */
  revision: string | number;
  sessionId: string;
}

/**
 * The map of where the hero stands, small: the deepest map the interactive map opens at (world › region › town ›
 * room, docs/rpg/design/maps.md), drawn in the world's style, with the hero's marker. Looking at it changes nothing.
 */
export function RpgMapThumbnail(props: RpgMapThumbnailProps) {
  // One card per campaign: the last map kept below is never another campaign's.
  return <CampaignThumbnail key={props.sessionId} {...props} />;
}

function CampaignThumbnail({ fallback, place, revision, sessionId }: RpgMapThumbnailProps) {
  // The last map stays drawn while the next is asked for: a move never flashes the empty card.
  const chainQuery = useQuery({
    queryKey: ['feature', 'rpg', 'map-chain', sessionId, 'card', revision],
    queryFn: () => getRpgMapChain(sessionId),
    enabled: Boolean(sessionId),
    placeholderData: keepPreviousData,
    retry: false,
  });
  const chain = chainQuery.data?.chain;
  const mapId = (Array.isArray(chain) ? chain.at(-1) : undefined) ?? '';
  const definitionQuery = useQuery({
    queryKey: rpgMapDefinitionQueryKey(sessionId, mapId),
    queryFn: () => getRpgMapDefinition(mapId, undefined, sessionId),
    enabled: Boolean(sessionId && mapId),
    retry: false,
  });
  const overlayQuery = useQuery({
    queryKey: ['feature', 'rpg', 'map-overlay', sessionId, mapId, 'card', revision],
    queryFn: () => getRpgMapOverlay(sessionId, mapId),
    enabled: Boolean(sessionId && mapId),
    placeholderData: keepPreviousData,
    retry: false,
  });
  useDefinitionFollowsOverlay(definitionQuery, overlayQuery.data?.overlay?.definition_revision);
  // A map and its overlay are drawn together only when they are the same map: while the next is asked for, the
  // last pair stays (never one map's art with another's marker).
  const shown = useRef<{ definition: RpgMapDefinition; overlay: RpgMapOverlay; pack: MapArtPackId } | null>(null);
  const definition = definitionQuery.data?.definition ?? null;
  const overlay = overlayQuery.data?.overlay ?? null;
  const pack = definition ? mapArtPackOf(definition) : null;
  const matched = overlay?.map_id === definition?.map_id && overlay?.definition_revision === definition?.definition_revision;
  if (definition && overlay && pack && matched) shown.current = { definition, overlay, pack };
  else if (chainQuery.isError || (chainQuery.isSuccess && !mapId)) shown.current = null;  // no drawn map here now
  // The hero's map could not be read: never the last map under this place's name.
  else if ((definitionQuery.isError || overlayQuery.isError) && shown.current?.definition.map_id !== mapId) shown.current = null;
  const pair = shown.current;
  if (!pair) return <>{fallback}</>;
  return <DrawnThumbnail definition={pair.definition} overlay={pair.overlay} pack={pair.pack} place={place} />;
}

interface DrawnThumbnailProps {
  definition: RpgMapDefinition;
  overlay: RpgMapOverlay;
  pack: MapArtPackId;
  place: string;
}

function DrawnThumbnail({ definition, overlay, pack, place }: DrawnThumbnailProps) {
  const known = useKnownOnMap(overlay);
  const { x, y, width, height } = definition.bounds;
  const hero = overlay.markers.find((marker) => marker.kind === 'player');
  // The people here, where the room's projection stands them this turn (map_people.py).
  const people = overlay.markers.filter((marker) => marker.kind === 'npc');
  const crowd = overlay.markers.filter((marker) => marker.kind === 'crowd');  // unnamed figures (population.md)
  const radius = Math.max(width, height) / 36;
  return (
    <svg
      aria-label={place ? `Map of ${place}` : 'Map of where you are'}
      className={`rpg-map-thumbnail rpg-map-canvas-illustrated rpg-map-canvas-pack-${pack}`}
      data-map-id={definition.map_id}
      preserveAspectRatio="xMidYMid slice"
      role="img"
      viewBox={`${x} ${y} ${width} ${height}`}
    >
      <MapArtLayer definition={definition} knownRouteIds={known.routes} pack={pack} visibleObjectIds={known.visible} />
      {crowd.length ? (
        <g aria-hidden="true" className="rpg-map-thumbnail-crowd" data-testid="rpg-map-thumbnail-crowd">
          {crowd.map((figure) => (
            <circle className="rpg-map-thumbnail-crowd-figure" cx={figure.x} cy={figure.y} key={figure.id} r={radius * 0.5} />
          ))}
        </g>
      ) : null}
      {people.length ? (
        <g className="rpg-map-thumbnail-people" data-testid="rpg-map-thumbnail-people">
          {people.map((person) => (
            <circle className="rpg-map-thumbnail-person" cx={person.x} cy={person.y} key={person.id} r={radius * 0.8}>
              <title>{person.label}</title>
            </circle>
          ))}
        </g>
      ) : null}
      {hero ? (
        <g className="rpg-map-thumbnail-hero" data-testid="rpg-map-thumbnail-hero">
          <circle cx={hero.x} cy={hero.y} r={radius * 1.8} className="rpg-map-thumbnail-hero-halo" />
          <circle cx={hero.x} cy={hero.y} r={radius} className="rpg-map-thumbnail-hero-dot" />
        </g>
      ) : null}
    </svg>
  );
}
