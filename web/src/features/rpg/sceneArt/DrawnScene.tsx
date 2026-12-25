import { useEffect, useMemo, useRef, useState } from 'react';
import { LAYERS } from './layers';
import { markupUrl } from './rasterize';
import { scenePictures } from './scenePictures';
import { sceneKey, type SceneView } from './sceneView';
import { useDepth } from './useDepth';
import { fallingIn, fallingTile } from './weather';
import './DrawnScene.css';

const CROSSFADE_MS = 900;

interface Shown {
  key: string;
  view: SceneView;
  pictures: readonly string[];
}

/** The picture behind the title: a place in layers. Until a new place is drawn, the one before stays. */
export function DrawnScene({ view, isEntering = false }: { view: SceneView; isEntering?: boolean }) {
  const scene = useRef<HTMLDivElement>(null);
  const [shown, setShown] = useState<readonly Shown[]>([]);
  const key = sceneKey(view);
  const latest = useRef(view);
  useEffect(() => { latest.current = view; });
  useDepth(scene);

  useEffect(() => {
    let isGone = false;
    const drawn = latest.current;
    scenePictures(drawn).then((pictures) => {
      if (!isGone) setShown((before) => [...before.filter((one) => one.key !== key).slice(-1), { key, view: drawn, pictures }]);
    }, () => undefined);
    return () => { isGone = true; };
  }, [key]);

  useEffect(() => {
    if (shown.length < 2) return undefined;
    const done = window.setTimeout(() => setShown((all) => all.slice(-1)), CROSSFADE_MS);
    return () => window.clearTimeout(done);
  }, [shown]);

  return (
    <div aria-hidden="true" className={`rpg-scene${isEntering ? ' is-entering' : ''}`} data-scene={key} ref={scene}>
      {shown.map((one) => (
        <div className="rpg-scene-view" key={one.key}>
          {one.pictures.map((picture, index) => (
            <div className={`rpg-scene-layer rpg-scene-${LAYERS[index]}`} key={LAYERS[index]}><img alt="" draggable={false} src={picture} /></div>
          ))}
          <SceneWeather view={one.view} />
        </div>
      ))}
    </div>
  );
}

function SceneWeather({ view }: { view: SceneView }) {
  const falling = fallingIn(view);
  const kind = falling?.kind;
  const tile = useMemo(() => (kind ? `url("${markupUrl(fallingTile(kind))}")` : undefined), [kind]);
  if (!falling) return null;
  return <div className={`rpg-scene-falling is-${falling.kind}${falling.isHard ? ' is-hard' : ''}`}><i style={{ backgroundImage: tile }} /></div>;
}
