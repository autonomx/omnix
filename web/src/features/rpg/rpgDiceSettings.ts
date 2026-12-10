/**
 * The dice's two display settings (docs/rpg/design/dice.md, Q-127): Click to roll (the game shows a roll first and the
 * player rolls it) and Dice animation. They are kept on this device, like the narration style: they change how a
 * turn is shown, never what happens, so they are not part of the campaign and changing one is not a turn.
 */
import { useEffect, useState } from 'react';

const CLICK_TO_ROLL_KEY = 'omnix:rpg:click-to-roll';
const DICE_ANIMATION_KEY = 'omnix:rpg:dice-animation';

export interface RpgDiceSettings {
  clickToRoll: boolean;
  animation: boolean;
}

// The choices made on this page, kept here too: where storage fails (a private window) they last the page.
const chosen: Partial<RpgDiceSettings> = {};
const listeners = new Set<() => void>();

function stored(key: string): boolean | null {
  try {
    const value = window.localStorage.getItem(key);
    return value === 'on' ? true : value === 'off' ? false : null;
  } catch {
    return null;
  }
}

function reducedMotion(): boolean {
  try {
    return typeof window.matchMedia === 'function' && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  } catch {
    return false;
  }
}

/** On unless the player turned it off. */
export function rpgClickToRoll(): boolean {
  return chosen.clickToRoll ?? stored(CLICK_TO_ROLL_KEY) ?? true;
}

/** On unless the player turned it off; off at first when the system asks for less motion. */
export function rpgDiceAnimation(): boolean {
  return chosen.animation ?? stored(DICE_ANIMATION_KEY) ?? !reducedMotion();
}

export function rpgDiceSettings(): RpgDiceSettings {
  return { clickToRoll: rpgClickToRoll(), animation: rpgDiceAnimation() };
}

function keep(key: string, on: boolean): void {
  try {
    window.localStorage.setItem(key, on ? 'on' : 'off');
  } catch {
    // a private window: the setting lasts the page
  }
  for (const listener of listeners) listener();
}

export function setRpgClickToRoll(on: boolean): void {
  chosen.clickToRoll = on;
  keep(CLICK_TO_ROLL_KEY, on);
}

export function setRpgDiceAnimation(on: boolean): void {
  chosen.animation = on;
  keep(DICE_ANIMATION_KEY, on);
}

/** The settings, kept current when the player changes one. */
export function useRpgDiceSettings(): RpgDiceSettings {
  const [settings, setSettings] = useState(rpgDiceSettings);
  useEffect(() => {
    const listener = () => setSettings(rpgDiceSettings());
    listeners.add(listener);
    return () => {
      listeners.delete(listener);
    };
  }, []);
  return settings;
}

export function resetRpgDiceSettingsForTests(): void {
  delete chosen.clickToRoll;
  delete chosen.animation;
  listeners.clear();
}
