import { useEffect, useRef, useState } from 'react';
import { sceneThumb } from './scenePictures';
import { sceneKey, type SceneView } from './sceneView';
import './DrawnScene.css';

/** The same place, small and still: a campaign's card. */
export function SceneThumb({ view }: { view: SceneView }) {
  const key = sceneKey(view);
  const latest = useRef(view);
  useEffect(() => { latest.current = view; });
  const [picture, setPicture] = useState<{ key: string; url: string } | null>(null);
  useEffect(() => {
    let isGone = false;
    sceneThumb(latest.current).then((url) => { if (!isGone) setPicture({ key, url }); }, () => undefined);
    return () => { isGone = true; };
  }, [key]);
  return <span aria-hidden="true" className="rpg-scene-thumb">{picture?.key === key && <img alt="" draggable={false} src={picture.url} />}</span>;
}
