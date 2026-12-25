import { Fragment, useEffect, useMemo, useRef, useState } from 'react';
import { LAYERS } from './layers';
import { markupUrl } from './rasterize';
import { scenePictures } from './scenePictures';
import { ScenePeople, type ScenePerson } from './ScenePeople';
import { sceneKey, type SceneView } from './sceneView';
import { useDepth } from './useDepth';
import { fallingIn, fallingTile } from './weather';
import './DrawnScene.css';

const CROSSFADE_MS = 900;
const NOBODY: readonly ScenePerson[] = [];

interface Shown {
  key: string;
  view: SceneView;
  pictures: readonly string[];
  people: readonly ScenePerson[];
}

/** The picture behind the title: a place in layers. Until a new place is drawn, the one before stays. */
export function DrawnScene({ view, people = NOBODY, isEntering = false }: { view: SceneView; people?: readonly ScenePerson[]; isEntering?: boolean }) {
  const scene = useRef<HTMLDivElement>(null);
  const [shown, setShown] = useState<readonly Shown[]>([]);
  const key = sceneKey(view);
  const latest = useRef({ view, people });
  useEffect(() => { latest.current = { view, people }; });
  useDepth(scene);

  useEffect(() => {
    let isGone = false;
    const drawn = latest.current;
    scenePictures(drawn.view).then((pictures) => {
      if (!isGone) setShown((before) => [...before.filter((one) => one.key !== key).slice(-1), { key, ...drawn, pictures }]);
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
            <Fragment key={LAYERS[index]}>
              {LAYERS[index] === 'near' ? <ScenePeople light={one.view.light} people={one.key === key ? people : one.people} /> : null}
              <div className={`rpg-scene-layer rpg-scene-${LAYERS[index]}`}><img alt="" draggable={false} src={picture} /></div>
            </Fragment>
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
