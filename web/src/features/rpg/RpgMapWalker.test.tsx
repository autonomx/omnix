import { render } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import type { RpgMapMarker } from './api/rpgMapClient';
import { RpgGridTokens } from './RpgGridBoard';
import { RpgMapMarkerLayer } from './RpgMapOverlayLayers';
import { RpgMapWalker } from './RpgMapWalker';
import type { WalkGround } from './rpgMapWalk';

const ground: WalkGround = { id: 'map:one', step: 10 };
const cancel = vi.fn();
const animate = vi.fn<(frames: { translate: string }[]) => unknown>(() => ({ cancel, playState: 'running' }));

beforeEach(() => {
  Object.defineProperty(Element.prototype, 'animate', { configurable: true, value: animate });
});
afterEach(() => {
  Reflect.deleteProperty(Element.prototype, 'animate');
  document.documentElement.classList.remove('omnix-reduce-motion');
  vi.restoreAllMocks();
  animate.mockClear();
  cancel.mockClear();
});

const figure = (x: number, on: WalkGround | null = ground) => <svg><RpgMapWalker ground={on} x={x} y={0} /></svg>;
const starts = () => animate.mock.calls.map(([frames]) => frames[0]!.translate);

describe('RpgMapWalker', () => {
  it('stands where it first is, walks when it moves, and stays put when asked again', () => {
    const view = render(figure(0));
    view.rerender(figure(0, { ...ground }));
    expect(animate).not.toHaveBeenCalled();
    view.rerender(figure(40));
    view.rerender(figure(40, { ...ground }));
    expect(starts()).toEqual(['-40px 0px']);
    expect(cancel).not.toHaveBeenCalled();
  });

  it('goes on from where it is seen when sent on while walking', () => {
    const view = render(figure(0));
    view.rerender(figure(40));
    vi.spyOn(window, 'getComputedStyle').mockReturnValue({ translate: '-15px' } as CSSStyleDeclaration);
    view.rerender(figure(60));
    expect(cancel).toHaveBeenCalledTimes(1);
    expect(starts()).toEqual(['-40px 0px', '-35px 0px']);
  });

  it('is simply there on another map, off any ground, and with motion reduced', () => {
    const view = render(figure(0));
    view.rerender(figure(40, { ...ground, id: 'map:two' }));
    view.rerender(figure(80, null));
    view.rerender(figure(90, null));
    document.documentElement.classList.add('omnix-reduce-motion');
    view.rerender(figure(0));
    view.rerender(figure(40));
    expect(animate).not.toHaveBeenCalled();
  });
});

describe('who walks', () => {
  it('is the hero, the people, the crowd and the foes of a map, not its marks', () => {
    const markers = (x: number) => [
      ['marker:player', 'player'], ['marker:npc:npc:mara', 'npc'], ['marker:crowd:0', 'crowd'], ['marker:foe:rat', 'danger'],
      ['marker:quest:one', 'quest'], ['marker:danger:cave', 'danger'],
    ].map(([id, kind]) => ({ id, kind, label: id, object_id: null, x, y: 0 }) as unknown as RpgMapMarker);
    const layer = (x: number) => <svg><RpgMapMarkerLayer ground={ground} markers={markers(x)} /></svg>;
    const view = render(layer(0));
    view.rerender(layer(20));
    expect(animate).toHaveBeenCalledTimes(4);
  });

  it('is every token of a tactical grid', () => {
    const tokens = (column: number) => (
      <svg>
        <RpgGridTokens actors={[{ actor_id: 'player', cell: [column, 0] }]} aimed={[]} allies={new Set()} chosen="" ground={ground}
          hostile={new Set()} nameOf={(id) => id} playerActorId="player" />
      </svg>
    );
    const view = render(tokens(0));
    view.rerender(tokens(2));
    expect(starts()).toEqual(['-112px 0px']);
  });
});
