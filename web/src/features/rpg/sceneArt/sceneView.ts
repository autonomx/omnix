/** What a scene is drawn from: the closed words a campaign's card gives (`rules/places/scenery.py`), and a seed. */
export interface SceneView {
  ground: string;
  light: string;
  sky: string;
  season: string;
  /** The world's art style: `cyber`, or anything else for the older drawings. */
  style: string;
  /** Small differences (which windows are lit, where the trees stand), so two villages aren't one picture. */
  seed: string;
}

export interface SceneSource {
  id: string;
  place_id: string;
  style: string;
  scene: { ground: string; light: string; sky: string; season: string };
}

/** The scene while there is no campaign to draw. */
export const ROAD_AT_NIGHT: SceneView = { ground: 'road', light: 'night', sky: 'clear', season: 'none', style: '', seed: 'road' };

export function sceneViewOf(card: SceneSource): SceneView {
  return { ...card.scene, style: card.style, seed: card.place_id || card.id };
}

/** Views with one key are one picture. */
export function sceneKey(view: SceneView): string {
  return [view.ground, view.light, view.sky, view.season, view.style === 'cyber' ? 'cyber' : '', view.seed].join('|');
}
