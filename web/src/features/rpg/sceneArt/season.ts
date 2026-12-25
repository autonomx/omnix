import { GREENS, NEAR_GREENS } from './plants';
import type { SceneView } from './sceneView';

/** What a season does to growing things. */
export interface Growth {
  leaves: readonly string[];
  /** Leaves right before the eye. */
  near: readonly string[];
  rim: readonly string[];
  /** The few that catch the light there. */
  nearRim: readonly string[];
  flowers: readonly string[];
  hasFlowers: boolean;
  /** Broadleaf trees stand bare. */
  isBare: boolean;
  /** Snow lies on the ground and on the roofs. */
  isSnowy: boolean;
  /** What falls through the air in dry weather. */
  falling: 'leaves' | 'blossom' | null;
}

const SUMMER: Growth = {
  leaves: GREENS, near: NEAR_GREENS, nearRim: ['#4f7a48', '#5c86a8'], rim: ['#c8d070', '#8fb85a'], flowers: ['#ff7a4a', '#ff9a5a', '#ffc46a', '#f06a7a', '#ffe6b0'],
  hasFlowers: true, isBare: false, isSnowy: false, falling: null,
};
const SPRING: Growth = {
  ...SUMMER, leaves: ['#1a3020', '#28502c', '#3f7a38', '#66a048', '#94c45c'], rim: ['#ffd0dc', '#d8e88a'], nearRim: ['#c88aa4', '#6f9a58'],
  flowers: ['#ffb0c8', '#ffd0dc', '#fff0f0', '#f088b0', '#ffe69a'], falling: 'blossom',
};
const AUTUMN: Growth = {
  ...SUMMER, leaves: ['#2a1814', '#54261a', '#8a3c1e', '#c0682a', '#e09a3c'], near: ['#0e0a12', '#221416', '#42201a', '#6a341e', '#8f5226'],
  rim: ['#ffd070', '#ff9a4a'], nearRim: ['#c08040', '#a85a30'], flowers: ['#e0a040', '#c05a3a', '#f0d080'], falling: 'leaves',
};
/** The words are `SEASON_ORDER`'s (`foundation/core/seasons.py`). */
const GROWTH: Record<string, Growth> = {
  early_spring: { ...SPRING, isBare: true },
  spring: SPRING,
  summer: SUMMER,
  early_autumn: AUTUMN,
  late_autumn: { ...AUTUMN, leaves: ['#1f1614', '#3a221a', '#5c3420', '#84502c', '#a87440'], hasFlowers: false, isBare: true },
  winter: {
    ...SUMMER, leaves: ['#1c2830', '#2c3e46', '#4a5e68', '#7f97a8', '#c4d4e4'], near: ['#070d18', '#111c2a', '#1e3040', '#38506a', '#7e96b4'],
    rim: ['#e8f2ff', '#c4d8f0'], nearRim: ['#b4c8e6', '#8fa8cc'], hasFlowers: false, isBare: true,
  },
};

export function growthOf(view: SceneView): Growth {
  const growth = GROWTH[view.season] ?? SUMMER;
  const isSnowy = view.season === 'winter' || view.ground === 'snow' || view.sky === 'snow' || view.sky === 'blizzard';
  return !isSnowy ? growth : { ...growth, isSnowy, hasFlowers: false, falling: null, rim: ['#e8f2ff', '#c4d8f0'], nearRim: ['#b4c8e6', '#8fa8cc'] };
}
