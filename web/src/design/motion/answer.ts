/**
 * Every control answers the pointer (play-screen-look.md, 2.3): under a fine pointer a control lifts a little, and a
 * press sinks it and springs it back. One delegated listener set on a motion scope's root, and the Web Animations
 * API on the separate `translate` and `scale` properties, so an element's own transform, transition or animation is
 * never replaced and React state never changes. Installed only by `installMotionScope`, and only while motion is
 * allowed.
 */
const CONTROL = 'button, [role="button"], [role="tab"], [role="menuitem"], a[href], summary';
const MANTINE_PRESS = '.mantine-Button-root, .mantine-ActionIcon-root, .mantine-UnstyledButton-root';
const LIFT = '0 -1px';
const PRESS_SCALE = '0.97';

/** The control an event belongs to, or null when the answer must skip it. Exported for the tests. */
export function answeringControl(target: EventTarget | null, scope: Element): HTMLElement | null {
  if (!(target instanceof Element)) return null;
  const control = target.closest<HTMLElement>(CONTROL);
  if (!control || !scope.contains(control)) return null;
  if (control.closest('[data-no-motion]')) return null;
  if (control.matches(':disabled, [aria-disabled="true"]')) return null;
  if (control.matches(MANTINE_PRESS)) return null;  // Mantine animates its own press
  if (control instanceof SVGElement) return null;
  if (control.matches('a') && control.closest('p, li, td, dd, blockquote')) return null;  // an inline text link
  const style = window.getComputedStyle(control);
  // Its own translate, scale or rotate: animating those would move what positions itself with them (Q-595).
  for (const value of [style.translate, style.scale, style.rotate]) {
    if (value && value !== 'none') return null;
  }
  return control;
}

function finePointer(): boolean {
  return typeof window.matchMedia === 'function' && window.matchMedia('(hover: hover) and (pointer: fine)').matches;
}

export function installAnswer(scope: HTMLElement): () => void {
  const lifted = new WeakMap<HTMLElement, Animation>();
  const timing = (ms: number, easing: string): KeyframeAnimationOptions => ({ duration: ms, easing, fill: 'forwards' });

  const onOver = (event: PointerEvent) => {
    if (event.pointerType !== 'mouse' || !finePointer()) return;
    const control = answeringControl(event.target, scope);
    if (!control || typeof control.animate !== 'function') return;
    if (lifted.has(control) || control.contains(event.relatedTarget as Node | null)) return;
    lifted.set(control, control.animate({ translate: ['0 0', LIFT] }, timing(180, 'cubic-bezier(0.2, 0.9, 0.25, 1)')));
  };
  const onOut = (event: PointerEvent) => {
    const control = answeringControl(event.target, scope);
    if (!control || control.contains(event.relatedTarget as Node | null)) return;
    const animation = lifted.get(control);
    if (!animation) return;
    lifted.delete(control);
    animation.reverse();
    animation.finished.then(() => animation.cancel(), () => undefined);
  };
  const onDown = (event: PointerEvent) => {
    if (event.button !== 0) return;
    const control = answeringControl(event.target, scope);
    if (!control || typeof control.animate !== 'function') return;
    control.animate(
      { scale: ['1', PRESS_SCALE, '1'], offset: [0, 0.35, 1] } as PropertyIndexedKeyframes,
      { duration: 260, easing: 'cubic-bezier(0.34, 1.56, 0.64, 1)' },
    );
  };

  scope.addEventListener('pointerover', onOver);
  scope.addEventListener('pointerout', onOut);
  scope.addEventListener('pointerdown', onDown);
  return () => {
    scope.removeEventListener('pointerover', onOver);
    scope.removeEventListener('pointerout', onOut);
    scope.removeEventListener('pointerdown', onDown);
    const animations = typeof scope.getAnimations === 'function' ? scope.getAnimations({ subtree: true }) : [];
    for (const animation of animations) {
      // Only the script's own: a CSS animation or transition carries its name or property.
      if ('animationName' in animation || 'transitionProperty' in animation) continue;
      animation.cancel();
    }
  };
}
