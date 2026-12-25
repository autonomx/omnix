import { drawCity } from './grounds/city';
import { drawGrove } from './grounds/grove';
import { drawInn } from './grounds/inn';
import type { SceneDrawing } from './layers';
import type { SceneView } from './sceneView';

/** Which drawing shows this place. A place whose ground has no drawing of its own gets the nearest one. */
export function drawScene(view: SceneView): SceneDrawing {
  if (view.style === 'cyber') return drawCity(view);
  if (view.ground === 'forest' || view.ground === 'jungle') return drawGrove(view);
  return drawInn(view);
}
