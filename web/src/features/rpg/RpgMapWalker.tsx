import { useLayoutEffect, useRef, type SVGProps } from 'react';
import { motionReduced } from '../../design/motion/motionReduced';
import { walkKeyframes, walkWay, type WalkGround } from './rpgMapWalk';

interface RpgMapWalkerProps extends Omit<SVGProps<SVGGElement>, 'ref' | 'x' | 'y'> {
  /** What it walks on; none for what never walks (a quest's mark). */
  ground: WalkGround | null;
  /** Where it stands now, in the drawing's units: its contents are drawn there already. */
  x: number;
  y: number;
}

/**
 * A figure on a map or a grid that walks to its new place instead of jumping there. It is drawn where it stands; the
 * walk is only an animation of `translate` over that, so whatever reads the map reads where the figure truly is. With
 * motion reduced it simply stands there. Sent on while walking, it goes on from where it is seen.
 */
export function RpgMapWalker({ children, ground, x, y, ...rest }: RpgMapWalkerProps) {
  const figure = useRef<SVGGElement>(null);
  const stood = useRef<{ ground: string; x: number; y: number } | null>(null);
  const walk = useRef<Animation | null>(null);

  useLayoutEffect(() => {
    const before = stood.current;
    const id = ground?.id ?? '';
    if (before && before.ground === id && before.x === x && before.y === y) return;
    stood.current = { ground: id, x, y };
    const element = figure.current;
    const [aheadX, aheadY] = element && walk.current?.playState === 'running' ? translateOf(element) : [0, 0];
    walk.current?.cancel();
    walk.current = null;
    if (!before || !ground || before.ground !== id || !element || typeof element.animate !== 'function' || motionReduced()) return;
    const way = walkKeyframes(walkWay([before.x + aheadX, before.y + aheadY], [x, y], ground), ground.step);
    if (way) walk.current = element.animate(way.frames, { duration: way.duration, easing: 'ease-in-out' });
  }, [ground, x, y]);

  return <g {...rest} ref={figure}>{children}</g>;
}

/** How far a walking figure is drawn from its place just now. */
function translateOf(element: Element): [number, number] {
  const [x = 0, y = 0] = getComputedStyle(element).translate.split(' ').map((part) => Number.parseFloat(part) || 0);
  return [x, y];
}
