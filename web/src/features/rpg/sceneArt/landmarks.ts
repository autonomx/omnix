import { glow, line, num, outward, oval, shape, type Kit } from './kit';

/** Far marks of a world of machines: what stands in open country there instead of towers and farms. */
export function pylon(kit: Kit, x: number, y: number, high: number, colour = '#2a3262') {
  const half = high * .16;
  const at = (up: number) => y - high * up;
  let body = line([[x - half, y], [x - half * .24, at(.72)], [x, at(1)], [x + half * .24, at(.72)], [x + half, y]], colour, 4);
  for (let rung = 0; rung < 5; rung += 1) {
    const [low, up] = [rung * .15, (rung + 1) * .15];
    const wide = (share: number) => half * (1 - share * 1.05);
    body += line([[x - wide(low), at(low)], [x + wide(up), at(up)]], colour, 2) + line([[x + wide(low), at(low)], [x - wide(up), at(up)]], colour, 2);
  }
  for (const [up, long] of [[.72, 1.5], [.86, 1.1]] as const) body += line([[x - half * long, at(up)], [x + half * long, at(up)]], colour, 4);
  return body + oval(x, at(1), 4, 4, '#ff5a4a') + glow(x, at(1), 22, 22, 'glow', .5);
}

/** Wires from mast to mast. */
export function wires(points: readonly (readonly [number, number])[], sag: number, colour = '#1c2348') {
  return points.slice(1).map(([x, y], index) => {
    const [fromX, fromY] = points[index];
    return `<path d="M${num(fromX)} ${num(fromY)}Q${num((fromX + x) / 2)} ${num((fromY + y) / 2 + sag)} ${num(x)} ${num(y)}" stroke="${colour}" stroke-width="2" fill="none"/>`;
  }).join('');
}

export function turbine(kit: Kit, x: number, y: number, high: number, colour = '#7f8fc4') {
  const turn = kit.between(0, 120);
  const blade = `M0 0C${num(high * .03)} ${num(-high * .1)} ${num(high * .02)} ${num(-high * .3)} 0 ${num(-high * .46)}C${num(-high * .02)} ${num(-high * .24)} ${num(-high * .02)} ${num(-high * .08)} 0 0Z`;
  return shape([[x - high * .022, y], [x - high * .01, y - high], [x + high * .01, y - high], [x + high * .022, y]], colour)
    + `<g transform="translate(${num(x)} ${num(y - high)})">${[0, 120, 240].map((at) => `<path d="${blade}" transform="rotate(${num(turn + at)})" fill="${colour}"/>`).join('')}<circle r="${num(high * .022)}" fill="${colour}"/></g>`;
}

/** The great city as a glow and a line of towers behind the land. */
export function farCity(kit: Kit, x: number, y: number, wide: number, high: number) {
  const haze = kit.nextId('city');
  let body = `<defs>${outward(haze, [0, '#c65ab0', .6 * kit.light.lamps], [.5, '#8a4aa8', .28 * kit.light.lamps], [1, '#6a3d96', 0])}</defs><ellipse cx="${num(x)}" cy="${num(y - high * .3)}" rx="${num(wide)}" ry="${num(high * 1.7)}" fill="url(#${haze})"/>`;
  for (let across = -wide / 2; across < wide / 2;) {
    const broad = kit.between(12, 32);
    const tall = high * (1 - (Math.abs(across) / wide) * 1.5) * kit.between(.45, 1);
    body += `<rect x="${num(x + across)}" y="${num(y - tall)}" width="${num(broad)}" height="${num(tall + 60)}" fill="${kit.pick(['#352c66', '#403474', '#2c2658'])}"/>`
      + kit.repeat(tall / 13, () => (kit.chance() < .6 ? `<rect x="${num(x + across + kit.between(2, broad - 5))}" y="${num(y - kit.between(4, tall - 3))}" width="3" height="4" fill="${kit.pick(['#ffd27a', '#3fe0ff', '#ff6ac0'])}" opacity="${num(kit.between(.5, 1))}"/>` : ''));
    across += broad + kit.between(1, 8);
  }
  return body;
}

/** Old stones set upright in a ring or a row. */
export function standingStone(kit: Kit, x: number, y: number, wide: number, high: number, colour = '#4b567f') {
  const lean = kit.between(-.14, .14) * wide;
  return oval(x + wide * .3, y, wide * 1.1, wide * .22, '#04050b', 'opacity=".45" filter="url(#soft4)"')
    + shape([[x - wide / 2, y], [x - wide * .42 + lean, y - high * .92], [x - wide * .1 + lean, y - high], [x + wide * .36 + lean, y - high * .9], [x + wide / 2, y]], colour)
    + shape([[x - wide / 2, y], [x - wide * .42 + lean, y - high * .92], [x - wide * .1 + lean, y - high], [x - wide * .06, y]], '#8d9ccb', 'opacity=".5"');
}

/** Posts beside a way, with a board that points along it. */
export function signpost(kit: Kit, x: number, y: number, high: number) {
  const board = (up: number, long: number, turn: number, colour: string) =>
    `<path d="M${num(x - 10)} ${num(y - high * up)}l${num(long)} ${num(turn)}l${num(Math.sign(long) * 20)} ${num(high * .05)}l${num(-Math.sign(long) * 20)} ${num(high * .06)}l${num(-long)} ${num(-turn)}Z" fill="${colour}" stroke="#150d10" stroke-width="2"/>`
    + `<path d="M${num(x - 10 + long * .2)} ${num(y - high * up + high * .05 + turn * .2)}l${num(long * .6)} ${num(turn * .6)}" stroke="#2a1a14" stroke-width="4" stroke-dasharray="14 6 22 7" opacity=".7"/>`;
  return oval(x, y, high * .16, high * .03, '#04050b', 'opacity=".6" filter="url(#soft4)"')
    + `<rect x="${num(x - high * .025)}" y="${num(y - high)}" width="${num(high * .05)}" height="${num(high)}" fill="#4a3024" stroke="#150d10" stroke-width="2"/><path d="M${num(x - high * .02)} ${num(y - high)}V${num(y)}" stroke="#b57a48" stroke-width="2" opacity=".6"/>`
    + board(.94, high * .5, 12, kit.vary('#7a5638', .1)) + board(.78, -high * .42, 9, kit.vary('#6b4a32', .1));
}
