# The play screen's look: motion, layout, themes and speed

Status: **built and merged to `main` 2026-12-18, steps 1 to 8 and step 9's automatic gates, on every
question's recommended answer; what was built differently is in section 12.** Forwarded reviews 1, 2 and 3 taken
(section 11); Q-610 decided by the owner. Left for the owner: playing on the layout on the desktop app and a phone,
approving the six kits by eye, and the screen-reader check of section 7.2. The owner asked for it on 2026-12-18 after looking at Open Game Master (github.com/Lebbitheplow/open-game-master, MIT,
an AI game master for 5e tabletop play). First came motion ("add them to a new plan file"). Then the owner added
layout, themes and speed ("it has animations for ui elements, fast, responsive and the layout is good. it also has
themes"), with a screenshot of its play screen. Open Game Master gets its feel without an animation library or a
component kit. It uses one set of timing tokens, a few named entrance animations and a crossfade between pages,
plus two short scripts that make every control respond to the pointer. Its columns grow with the window and side
panels sit beside the story. Its table themes follow the campaign's genre. This plan takes those ideas for Omnix's
RPG play screen. It takes the patterns only, not Open Game Master's names, art or code. The tokens and helpers live
in the shared design layer so other modules can adopt them later.

**Presentation only.** Nothing here changes a turn, a state hash, a prompt or what the server stores. The system
map's invariant for `web_play` holds: "Browser state is presentation only; the campaign document is the server's."
No animation may delay a turn's submission, hide a refusal or stand in for a state the server has not confirmed. A
layout width or a theme choice is the player's browser preference, never campaign state.

Question numbers: Q-569 to Q-617. The next free number is Q-618.

**The owner's look (2026-12-18).** After the layout was drawn, the owner asked for a more authentic look and
sent concept images: a carved-wood header and panel rail, worn parchment panels with brass trim, a display face for
headings, a painted portrait and scene, and the same screen in six genre themes (Cyberpunk, Modern, Fantasy, Space,
Medieval, Horror). Section 6 takes them. That reopens Q-583 (which themes), Q-584 (how a theme is chosen) and
Q-585 (CSS only), replaced by Q-601 to Q-610. The concepts also show a mode row on the composer (Do, Say, OOC,
Direct). Omnix has no such modes, and the owner decided to keep Omnix's own composer (Q-610, decided 2026-12-18).

## 0. What Open Game Master does (read from its repository, 2026-12-18)

- **Stack:** Next.js 16, React 19.3, Tailwind v4, Radix UI (dialog, dropdown, tooltip), lucide icons. No
  framer-motion, GSAP or similar.
- **One set of tokens** (`src/app/globals.css`): durations `--dur-instant 90ms`, `--dur-quick 180ms`,
  `--dur-move 260ms`, `--dur-beat 420ms`, `--dur-scene 900ms`, `--dur-linger 1600ms`, and easings
  `--ease-snap cubic-bezier(0.2, 0.9, 0.25, 1)`, `--ease-settle cubic-bezier(0.22, 1, 0.36, 1)`,
  `--ease-drift cubic-bezier(0.45, 0, 0.55, 1)`, `--ease-spring cubic-bezier(0.34, 1.56, 0.64, 1)`. Every
  animation uses them, so the whole app moves at a handful of speeds.
- **Named entrance classes** (`src/app/styles/motion-app.css`): `.reveal` (a block fades up), `.reveal-banner`
  (drops from above), `.reveal-pop` (a badge or chip lands on a spring), `.live-in` (a new row joins a list),
  `.reveal-leave` (the leaving half), `.reveal-height` (a single block opens from no height by animating
  `grid-template-rows` from `0fr` to `1fr`), a breathing pulse for a thinking state, a pop for a number that
  changed, and a flash for a row that updated. They animate transform and opacity only. The height reveal is the
  one exception, and it is never used on list rows. All of it sits in `@layer components`, so a utility class on
  the same element still wins.
- **Page crossfade** (`src/app/template.tsx`): React's `<ViewTransition enter="page-enter" exit="page-exit">`
  around each page, styled with `::view-transition-old/new` rules. Browsers without the View Transitions API, and
  users who prefer reduced motion, get the plain swap.
- **Every control answers the pointer** (`src/lib/motion/answer.ts`): one delegated listener set and the Web
  Animations API on the separate `translate` and `scale` properties. Buttons, tabs, links and menu items lift a
  little under a fine pointer and sink, then spring back, when pressed. No class is needed, React state never
  changes, and an element's own `transform`, `transition` or animation is never replaced. It skips disabled
  controls, inline text links, SVG, anything with its own physics and anything inside `[data-no-motion]`.
- **The travelling pill** (`src/lib/motion/pill.ts`): in a row where one of several is chosen, the highlight is a
  single element that slides to the new choice on a spring. A row opts in with `data-pill-group`, and every
  `role="tablist"` gets it automatically from `aria-selected`. The pill borrows the chosen button's own
  background, so each row keeps its look. With the script absent, under reduced motion, or before the first
  measure, the button shows its own highlight, so nothing depends on the pill.
- **Pointer physics** (`src/lib/motion/pointer.ts`): a magnet pull and a sheen on buttons, a tilt and light on
  cards, a ripple where a press landed. It writes CSS custom properties at most once a frame, and only on fine
  pointers.
- **Reduced motion and a low-effects mode everywhere:** nothing attaches under `prefers-reduced-motion`, and hover
  effects need `(hover: hover) and (pointer: fine)`. Their write-up is `docs/visual-overhaul-plan.md`, section 6
  ("Workstream D: the motion kit").
- **Layout** (the owner's screenshot; `src/app/styles/table-layout.css`). A header holds the campaign's name and the
  session's actions. Party cards (portrait, name, health bar) run down the left. The chronicle is in the centre,
  with the composer docked under it (Do, Say, OOC and Direct as one pill row). A **docked side panel** on the right
  has its own sub-tabs (Roster, Bonds, Factions, Market). A narrow **icon rail** on the far right (Lead, Party, Map,
  Story, Notes, Chat, World, Context, Settings) chooses what the side panel shows, and folds it away. On a wide
  screen the columns are `clamp(13rem, 18vw, 19rem) minmax(320px, 1fr) clamp(18rem, 26vw, 24rem)`, so they grow
  with the window. The player can drag the side widths (`--tlay-rail-w`, `--tlay-panel-w`). Below 64rem the layout
  stacks.
- **Themes** (`docs/appearance-themes.md`). A theme is separate from brightness (day or night), text size and the
  story's genre. **One catalog** (`src/lib/appearance-themes.ts`: id, name, description, icon, the genres it suits,
  optional artwork) is the only list of ids. Each theme is **one stylesheet** setting all 24 colour variables for
  each brightness, in six-digit hex so a contrast check can read them, and scoped to `[data-appearance="<id>"]`. A
  checker rejects anything global in a theme file. **The campaign's theme follows its genre** (dark fantasy, horror
  and steampunk each have one; anything else falls back to the default), and each player may override it for their
  own screen. Painted themes add materials (oak, brass, stone) and corner ornaments from artwork with provenance
  records. The picker is a non-modal panel beside the page, so a pick restyles the page in view. Each theme has an
  arrival animation over the one before. Players can make their own theme from two colours, and the server derives
  every shade and checks its contrast.
- **Speed.** Besides the motion, it has a **bundle budget** (`scripts/check-bundle-budget.mjs`): each route's
  first-load JavaScript and CSS, gzipped, is held against `scripts/bundle-budget.json`, and the check fails when a
  route grows past it.

## 1. What Omnix has today

- **Stack:** React 19.2 (19.2.7 installed), Vite 7, Mantine 9 with one app theme (`web/src/design/theme.ts`),
  TanStack Router 1 (router-core 1.171; `web/src/app/router.tsx`, `createRouter({ routeTree })`, no view-transition
  option). No animation library.
- **No motion tokens.** `web/src/design/tokens.css` (1,129 lines) holds colour, accent, foreground and background
  tokens, but no durations or easings. The 87 `transition` declarations across `web/src` each choose their own
  timing (`120ms ease`, `ease-out`, and others). The RPG has 16 `@keyframes` in 7 stylesheets, most of them
  ambient world motion (`rpg-cyber-*`, `rpg-village-*`), dice (`rpg-die-tumble`, `rpg-die-land`) and status
  pulses.
- **Cascade layers** (`web/src/design/layers.css`): `reset, tokens, base, mantine, components, features, themes,
  overrides`. Reduced motion belongs in `overrides`.
- **Reduced motion** is an Omnix appearance setting: `reduceMotion` puts `omnix-reduce-motion` on the root
  (`web/src/design/appearanceEffects.ts:83`). Only four stylesheets read that class; nine RPG stylesheets read
  `prefers-reduced-motion` instead, and so do the dice (`rpgDiceSettings.ts:29-35`). The two are not joined. No RPG
  component animates a canvas: the maps are SVG.
- **Tabs:** the RPG's tab rows are real `role="tablist"` rows (e.g. `RpgNarrativeTabs.tsx:86`, the journal), so
  a travelling highlight can find them without any markup change.
- **What does not move today:** a new turn's narration, story cards and replies appear in one frame; panels and
  tabs cut; coin, health and needs values change without a sign; a pressed button gives no feedback beyond Mantine's
  own.
- **Layout.** `.rpg-dashboard-grid` has fixed columns, `16rem minmax(0, 1fr) 18rem` (`RpgWorkspace.css:151`), with
  breakpoints at 1180, 980 and 760px. On the left is `RpgPlayerRail` (the hero card with its meters, the party,
  the goals). The centre holds `RpgStoryScene`, the combat surface or tactical grid, and `RpgActionComposer`.
  Panels (Inventory I, Character C, Journal J, World L, and the game master, voices and settings) open from a
  four-button bar (`RpgPlayPanels.tsx`). They open as a sheet laid **over** the play screen at
  `width: min(42rem, 52%)` (`RpgPlayPanels.css:49-55`), which covers about half the story while it is open.
- **Themes.** There are four app themes (`aurora`, `graphite`, `liquid-glass`, `evergreen`;
  `web/src/design/appearanceThemes.ts`), plus light, dark or system mode, text scale, density and reduced motion.
  All of them are set on the root and apply to the whole app. The play screen wears the app theme. A world's style
  (village or cyber, looks.md, Q-292) reaches the screen only through its scene art and ambient motion
  (`rpg-cyber-*`, `rpg-village-*`). `layers.css` says themes set tokens only, but the current theme stylesheets
  still restyle feature classes: 47 `.rpg-` rules in `liquid-glass-theme.css`, 8 in `theme-presets.css` and 12 in
  `appearance-overrides.css`. The global `styles.css` holds 8 more, the light mode's surfaces for RPG classes
  (`styles.css:197-204`).
- **Speed.** The RPG module is lazy-loaded (system map, `web_shell`). Nothing holds its chunk's size.
- **The shell around it.** The app's sidebar is 19.5rem wide (`styles.css:64`, `.omnix-shell`) unless hidden, so
  the play screen gets the window less the sidebar: about 868px of a 1180px window at the default text size.
- **Mantine in the RPG** is only `Button`, `Text` and `Progress`. The RPG uses no Mantine `Modal`, `Menu`,
  `Popover`, `Tooltip` or `Transition`: its dialogs and menus are its own.
- **Focus on navigation.** Nothing in the router or `ModuleWorkspace` moves focus when the route changes. The play
  screen focuses its composer when it mounts on a wide screen (`RpgWorkspace.tsx:421`).
- **Pending turns.** The play screen already shows the player's line and a pending entry the moment a turn is
  sent, and replaces or fails them by a `submissionId` (`rpgTurnUiStore.ts:54-183`). A failed send is not resent by
  the client: the player sends again, which is a new submission. The "Retry" in `RpgStoryCards.tsx:35` is a story
  card offering a new turn, not a resend. The story's conversation log is a `role="log"` named "Conversation", with
  `aria-live="polite"` (`RpgStoryScene.tsx:105`).
- **Fonts.** The RPG's text is already set in local fonts: Georgia, then `'Times New Roman'` and `serif` (36 rules),
  with a system monospace stack for figures and codes. Nothing is downloaded.

## 2. Motion: what we take

### 2.1 Motion tokens (Q-569, Q-570)

In `web/src/design/tokens.css`, in the `tokens` layer, named for what they are rather than copied:

| Token | Value | For |
|---|---|---|
| `--motion-instant` | 90ms | a press, a toggle |
| `--motion-quick` | 180ms | a chip landing, a row joining, a leave |
| `--motion-move` | 260ms | a block revealed, a panel swapped |
| `--motion-beat` | 420ms | a banner, a number settling |
| `--motion-scene` | 900ms | a scene change, the page crossfade's longest part |
| `--motion-ease-snap` | cubic-bezier(0.2, 0.9, 0.25, 1) | most things |
| `--motion-ease-settle` | cubic-bezier(0.22, 1, 0.36, 1) | arrivals |
| `--motion-ease-spring` | cubic-bezier(0.34, 1.56, 0.64, 1) | small things that land, the pill |
| `--motion-ease-drift` | cubic-bezier(0.45, 0, 0.55, 1) | loops and breathing |

**No theme changes them**, neither an app theme nor a table theme (section 6). How fast things move is not part of
how they look, and choosing Cyberpunk over Fantasy must not change it. Reduced motion does not work through these
tokens (section 2.6).

### 2.2 Entrance and leave classes, and `<Reveal>` (Q-593)

A shared stylesheet, `web/src/design/motion.css` in the `components` layer, with keyframes named `motion-*`:
`.motion-reveal`, `.motion-pop`, `.motion-live-in`, `.motion-leave`, `.motion-reveal-height`, `.motion-breathe`,
`.motion-count` (a value that changed) and `.motion-flash` (a row that updated). They animate transform and opacity
only. The one exception is `.motion-reveal-height`, which is for a single block and never for list rows. Every rule
sits inside the motion gate of section 2.6, so with reduced motion on, these classes do nothing.

A small React helper, `<Reveal when={...}>`, keeps leaving content on screen for one `--motion-quick` while it plays
its leave. It is the only component the plan adds. Leaving content is gone for everyone but the eye:

- From the first frame of its leave, it is `inert` and `aria-hidden`: it takes no focus, no pointer and no reading.
- If it held the focus, the focus moves first, to the control that opened it, or else to the nearest stable
  container (the story log, the panel rail).
- Under reduced motion it unmounts at once, without waiting.

### 2.3 Every control answers the pointer (Q-572)

`web/src/design/motion/answer.ts` is Omnix's own version of the lift and press, with the same rules as Open Game
Master's:
- one delegated listener set, and the Web Animations API on the separate `translate` and `scale` properties;
- never React state, and never an element's own transform, transition or animation replaced;
- it skips disabled controls, inline links, SVG, the map, and anything inside `[data-no-motion]`;
- it skips any element whose computed `translate`, `scale` or `rotate` is not `none`, since animating those would
  move an element that positions itself with them (Q-595). No RPG stylesheet sets them today, and the check is made
  on the element at the moment of the press, so a later one is skipped too;
- it skips Mantine components that already animate their own press (`Button`'s one-pixel nudge on `:active`), by
  class.

**Where it runs** (Q-569, Q-588): only inside a root that opts in with `data-motion-scope`. The RPG workspace is the
only such root in this plan. The scripts are installed by the RPG module when its workspace mounts, and removed
when it unmounts. They are not installed by the shell. Shared code in `web/src/design` does not mean shared
behaviour: chat, trading and the other modules keep their present feel until each opts in by a plan of its own.

### 2.4 The travelling pill

`web/src/design/motion/pill.ts` gives each row one highlight that slides to the chosen item. It covers every
`role="tablist"` inside a motion scope and every row marked `data-pill-group`. As in Open Game Master, the button's
own highlight stays the truth: with the script off, under reduced motion, or before the first measure, the row looks
exactly as it does today. In the RPG this covers:
- the journal tabs, the loadout tabs and the game-master panel's tabs;
- the narration style (Brief, Vivid, Immersive);
- the panel rail, by `data-pill-group` (it is not a tablist, section 5.2);
- the Another take chooser when it is built (takes-inspector-pacing-settings.md, section 1).

### 2.5 Crossfades into and out of the RPG only (Q-571, Q-588)

React 19.2 (installed: 19.2.7) has no stable `<ViewTransition>`, so we do not copy `template.tsx`. TanStack Router
(router-core 1.171) takes `defaultViewTransition: boolean | ViewTransitionOptions`. The `types` option of
`ViewTransitionOptions` may be a function of `{ fromLocation, toLocation, pathChanged, ... }` that returns either
a list of transition types or `false`. A navigation that gets `false` is not wrapped in a view transition. So:

```ts
createRouter({
  routeTree,
  defaultViewTransition: {
    types: ({ fromLocation, toLocation, pathChanged }) =>
      pathChanged && crossfadeSupported() && !motionReduced()
      && (isRpgPath(fromLocation?.pathname) || isRpgPath(toLocation.pathname))
        ? ['rpg']
        : false,
  },
});
```

`isRpgPath` matches the RPG module's route (`/rpg` and below, `features/rpg/module.ts`). `motionReduced()` is the one
reader of both reduced-motion signals (section 2.6). The crossfade's CSS is keyed to the `rpg` type
(`:active-view-transition-type(rpg)`), so even a transition started some other way never picks it up. Every
navigation that neither enters nor leaves the RPG stays as it is today.

**Two capabilities, both required** (Q-596). `crossfadeSupported()` is true only when the browser has
`document.startViewTransition` **and** typed transitions,
`CSS.supports('selector(:active-view-transition-type(rpg))')`. A webview with view transitions but not types would
otherwise take the router's fallback, an untyped transition that no `rpg` rule styles. When either is missing, the
callback returns `false` and the navigation is plain.

Inside the play screen, which is one route, panel and tab swaps use `.motion-reveal` on the incoming panel, not a
view transition.

**Focus is not the crossfade's to move.** A view transition draws snapshots and moves no focus. Nothing in Omnix
moves focus on a route change today (section 1), and the play screen focuses its own composer when it mounts. The
crossfade changes neither: a browser test checks that focus after a crossfaded navigation is where it is after a
plain one, and that the story log announces nothing from the screen it left. Focus management on route changes for
the whole app is outside this plan.

**Mantine.** `web/src/design/theme.ts` (the app's one `createTheme`) is not changed. The RPG uses no Mantine
component that animates (section 1). If one is added, it passes `transitionProps` from one helper,
`rpgTransition(kind)` in `features/rpg`, which returns `{ duration: 0 }` under reduced motion. The runtime check of
section 4, rule 5, catches any animation that comes from Mantine or anywhere else.

### 2.6 Reduced motion: motion is opted into, not zeroed (Q-574, Q-589)

There are two signals: the OS's `prefers-reduced-motion: reduce` and Omnix's own setting, which puts
`omnix-reduce-motion` on the root (`appearanceEffects.ts:83`). Either one turns motion off. Motion is **off unless
both allow it**. It is not on everywhere and then shortened to `0.01ms`, because a very short animation is still an
animation, and rules that never use the tokens would keep running.

- **CSS.** Every rule that moves something is written inside the motion gate and nowhere else:

  ```css
  @media (prefers-reduced-motion: no-preference) {
    :root:not(.omnix-reduce-motion) .motion-reveal { animation: motion-fade-up var(--motion-move) var(--motion-ease-settle) backwards; }
  }
  ```

  That covers entrances, movement, scaling, pulsing, breathing and loops, and every change of size or place:
  `width`, `height`, `grid-template-rows`, `box-shadow`, `filter`. **Outside the gate an allowlist holds** (Q-594):
  a transition there may name only `color`, `background-color`, `border-color`, `outline-color`,
  `text-decoration-color`, `fill` or `stroke`. Every other transition, every `animation`, and any `transition: all`
  (none exists in `web/src` today) belongs inside the gate. Content never fades in under reduced motion: it is
  simply there.
- **Script.** One reader, `motionReduced()` in `web/src/design/motion/`, is true when either signal is on. It changes
  when the media query changes, or on `APPEARANCE_CHANGE_EVENT`. `answer.ts` and `pill.ts` do not attach while it
  is true, and detach when it becomes true. The router's crossfade asks it (section 2.5), as does
  `rpgTransition` (section 2.5).
- **The RPG's own motion follows the same gate.** The 16 RPG keyframes move into it: the ambient world loops
  (`rpg-cyber-*`, `rpg-village-*`), the dice (`rpg-die-tumble`, `rpg-die-land`), `rpg-map-event-pulse`,
  `rpg-generation-pulse`, `rpg-growth-ready` and the speaking indicators. Under reduced motion, the dice show their
  faces at rest, a map event is marked without a pulse, and a loop stands still. What each one shows is unchanged.
  `rpgDiceSettings.ts:29-35` reads only the media query today. It moves onto `motionReduced()`, so the setting
  stops the dice too. The five width transitions on progress bars (`RpgCreateCampaignWizard.css:447`,
  `RpgGrowthTree.css:299`, `RpgWorldCompletionDesign.css:104`, `RpgWorldGenerationDashboardDesign.css:235`,
  `RpgWorldImagesPanel.css:123`) move into the gate too: under reduced motion a bar takes its new width at once.
- **Canvas.** No RPG component animates a canvas today: the maps are SVG, and the two `requestAnimationFrame` calls
  (`RpgStoryScene.tsx:83`, `RpgWorkspace.tsx:421`) only scroll and set focus. A canvas animation added later must
  read `motionReduced()` and bring a test of its own, since a canvas is invisible to `getAnimations()`.
- No new "low effects" setting is added. The settings rule's first point (Q-564) asks for a good default, and reduced
  motion already serves the player who wants less.

### 2.7 Where the RPG uses it (Q-575)

| Moment | Motion | Never |
|---|---|---|
| A turn's narration arrives (`RpgSceneText`, `narration.final`) | the entry fades up (`.motion-live-in`) | a typewriter effect, or holding text back for an animation |
| Story cards and replies appear | each card `.motion-pop`, 30ms apart, at most 6 staggered | staggering past `--motion-beat` in total |
| A turn is being resolved | the existing pending entry and the send button breathe (`.motion-breathe`) | a spinner over the text |
| Coin, health, needs or a relationship changes on the hero column | the value pops (`.motion-count`), and the bar's width eases over `--motion-move` | colour as the only sign of the change (the existing words stay) |
| An outcome card, a refusal, a notice | `.motion-reveal`; a refusal also `.motion-flash` once | a refusal held back by any animation: it shows the moment it arrives |
| Panels, tabs, the More menu, dialogs | the incoming panel `.motion-reveal`; Mantine's through `rpgTransition` | two systems animating the same element |
| Dice, combat, the map | their own motion, unchanged with motion on, and at rest under reduced motion (section 2.6) | the press response on the map |

**Restraint.** Motion answers what the player did, or marks what changed. It never decorates. A row that holds
information the player is reading (the story, a sheet, a quest's text) does not move once it has arrived.

## 3. Motion: what we leave out (Q-573, Q-576)

- **Pointer physics** (magnet, tilt, sheen, ripple). They are the costliest part, they suit Open Game Master's
  card-heavy table more than a reading screen, and they fight Mantine's own styles. Left out of this plan. A later
  question if the play screen grows card hands.
- **An animation library** (framer-motion, Motion One, GSAP). Everything above is CSS and the Web Animations API,
  which the browser and the desktop app's webview already have. The system map's `web_shell` invariant ("never add
  a second frontend framework") also points this way.
- **Copying their code.** Their licence (MIT) would allow it with the notice. But the helpers are short, our token
  names and scopes differ, and Mantine needs skip rules theirs do not have. So we write our own from this
  description (Q-576).

## 4. Rules for every motion change

1. **Transform and opacity**, plus `grid-template-rows` for a single revealed block. Never `width`, `height`, `top`
   or `left` on a list row. A bar's width may ease, since a bar is one element, but inside the gate like all motion.
2. **Tokens only.** No literal duration or easing in a new rule. A check (section 8) counts literals in
   `web/src/features/rpg` and keeps them from growing.
3. **Inside the motion gate** (section 2.6). A rule that moves, scales, pulses, loops or fades content in is
   written nowhere else.
4. **Nothing waits for motion.** Content is in the DOM and readable from the first frame. Tests do not wait for
   an animation, and neither does a submission or a refusal.
5. **Reduced motion is complete in the RPG workspace.** With either signal on,
   `workspace.getAnimations({ subtree: true })` (which lists CSS animations, CSS transitions and script animations
   alike) holds no animation, and no transition of a property outside the allowlist of section 2.6. This is checked
   after every interaction the browser gates make (section 8), so it catches motion from any source, Mantine
   included.
6. **Leaving content is inert at once** (section 2.2).
7. **Nothing outside the RPG changes.** No module but the RPG gains a motion scope, a crossfade or a Mantine
   default. A browser gate checks this (section 8).
8. **Accessibility unchanged.** Focus order, focus rings (never clipped by a reveal, which is why the height reveal
   lets go of its clip at the end) and `aria-live` announcements stay as they are.

## 5. Layout

### 5.1 Four named areas, four tracks (Q-578, Q-579, Q-590, Q-597)

The play screen's areas get one name each, used everywhere in this plan and in the code:

| Area | What it holds | Today |
|---|---|---|
| **Hero column** | the hero card and its meters, the party, the goals | `RpgPlayerRail`, the left column |
| **Story column** | the story, the combat surface or tactical grid, the composer | `.rpg-center-stage` |
| **Panel column** | the open panel's content | the sheet over the screen (`RpgPlayPanels`) |
| **Panel rail** | one button per panel, and the fold button | the four-button bar |

In the docked layout, `.rpg-dashboard-grid` names its areas and gives each its own track:

```css
/* a panel open */
grid-template-areas: "hero story panel rail";
grid-template-columns: var(--rpg-hero-w) minmax(22rem, 1fr) var(--rpg-panel-w) 4.5rem;
/* no panel open: the story takes the panel's room */
grid-template-areas: "hero story rail";
grid-template-columns: var(--rpg-hero-w) minmax(22rem, 1fr) 4.5rem;
```

Each child is placed by `grid-area` (`hero`, `story`, `panel`, `rail`). `--rpg-hero-w` is the player's width or
`clamp(14rem, 17vw, 19rem)`, and `--rpg-panel-w` the player's width or `clamp(20rem, 28vw, 30rem)`.

**The docked layout is chosen by the room the play screen actually has, not by the window** (Q-597). With a panel
open, the tracks' minimums need 14 + 22 + 20 + 4.5 = 60.5rem, plus three 0.6rem gaps: 62.3rem, rounded to **63rem**.
A `ResizeObserver` on the workspace compares its own width with 63 times the root's font size, which follows the
text scale (`appearanceEffects.ts:81`). It sets `data-layout="docked"` or `data-layout="sheet"` on the workspace,
and the CSS and the panel code both read that one attribute. So:

| Window | Sidebar | Text scale | Play screen | Layout |
|---|---|---|---|---|
| 1440px | shown (19.5rem) | 100% | 1128px | docked (63rem is 1008px) |
| 1280px | shown | 100% | 968px | sheet |
| 1180px | hidden | 100% | 1180px | docked |
| 1440px | shown | 140% | 1003px | sheet (63rem is 1411px) |
| 1920px | shown | 140% | 1483px | docked |

The earlier drafts' "1180px and wider" was wrong: it forgot the app's sidebar, and at 140% the minimums alone exceed
1180px. A layout chosen by measured room has neither problem. The story column never goes below 22rem, and nothing
overflows, because the sheet layout takes over before the tracks would.

Text in the story column is held to about 72 characters a line, centred in its column. Only the text is held: the
story has no box of its own, scrolls across the whole card with the scrollbar at its edge, and fades at its top and
bottom (owner, 2026-12-19; the box around a narrow column looked cut out of the screen). The player's own lines stand on the right in a bubble with their avatar at the edge,
everyone else's on the left (owner, 2026-12-19). The cards in the hero column
and the panel column use container queries (`container-type: inline-size`), so they follow their own column's width
rather than the window's.

### 5.2 Every panel reachable at every width (Q-581, Q-590)

**A name opens in the World panel** (owner, 2026-12-19; it opened a card under the story that took most of the story's
height). A person shows under *People*, anything else (a place, a thing, a creature) under *Lore*, with a Back button:
to that tab's list, or to the panel the name was pressed in (the Journal). *People* lists who is here, the party and
whom the hero knows, and each row opens who they are; a person who is here has *Talk to* there. On the *Here* tab a
press on a person still picks whom the next line is said to, and ⓘ beside them opens who they are. The entry is read
again after a turn. On a phone it opens as the World sheet does.

There is one list of panels, `RPG_PLAY_PANELS`, extending today's `BAR_PANELS` and `PANEL_TITLES`
(`RpgPlayPanels.tsx`): inventory, character, journal, world, game master, voices and settings. Every layout shows the
whole list, each in its own way:

| Layout | Where the panels are chosen | Where the open panel shows |
|---|---|---|
| docked | the panel rail, down the right edge: an icon and a short label for each of the seven, then the fold button | the panel column, beside the story |
| sheet, window wider than 760px | the bar under the header, as today, now with all seven: icon and label, scrolling sideways if it must | the sheet over the screen, as today |
| sheet, window 760px or narrower | the bar, icons only, with their labels as accessible names and tooltips | a full-width sheet whose header names the panel, offers the other six in a menu, and has a close button |

The 760px step stays a window media query, as today (`RpgWorkspace.css:646`): it is about phones, not about the
tracks.

The header's More menu keeps game master, voices and settings at every width as well, so no route to them is lost
while people learn the rail. Their shortcuts (I, C, J, L) keep working at every width, and Escape closes the open
panel as it does now.

**Semantics.** The rail and the bar are a `nav` ("Play panels"). Each panel button is a disclosure: today's
`aria-expanded` and `aria-controls="rpg-play-panel"` (`RpgPlayPanels.tsx:88-89`), with `aria-controls` now always
present. They are buttons in the page's tab order, not a tablist, so they get no arrow-key roving and no `role="tab"`.
The travelling pill reaches them through `data-pill-group` and `data-on`. The open panel is a labelled region
(`aria-labelledby="rpg-play-panel-title"`, as now). When it opens, focus moves to its heading, and when it closes,
focus returns to the button that opened it.

### 5.3 Widths the player can drag (Q-580)

There are two handles: one between the hero column and the story column, and one between the story column and the
panel column. Each handle is a focusable separator:

- `role="separator"`, `aria-orientation="vertical"`, `tabindex="0"`;
- its own name: "Resize the hero column", "Resize the panel";
- `aria-controls` naming the column it resizes;
- `aria-valuenow`, `aria-valuemin` and `aria-valuemax`, in rem, from that column's clamp;
- the arrow keys move it by 1rem, Home and a double-click return it to the default, and dragging works by pointer
  and by touch;
- a visible focus ring, and a hover cursor of `col-resize`.

The width the player set is saved in the browser (`omnix.rpg.layout.heroWidth`, `omnix.rpg.layout.panelWidth`)
beside the other appearance preferences, and never in the campaign. Only a drag or a key press saves it. When the
window is too narrow for the saved width, the column is clamped while it is drawn, and the saved width is left as it
was, so widening the window brings it back. Open Game Master's free arrangement of panels, and its add-on stages,
are not taken.

## 6. Themes

### 6.1 Table themes for the play screen (Q-582)

A **table theme** dresses the RPG workspace and nothing outside it. It is set as `data-rpg-theme` on the workspace
root, and the app theme keeps the rest of Omnix. Text scale and reduced motion stay the app's settings and apply
inside every table theme. Brightness (light, dark, system) stays the app's too, but a genre theme has one brightness
of its own and only the Omnix table theme follows the app's (section 6.4, Q-607). Motion speed is not a theme's to set (section 2.1).

### 6.2 The token contract (Q-586)

A table theme sets `--rpg-*` tokens and nothing else. Each token has a kind, and the checker (section 6.6) knows the
kind of each:

| Kind | Tokens | A value is |
|---|---|---|
| colour | surface, raised surface, sunken surface, ink, muted ink, rule, border, accent, accent ink, focus, the control states (hover surface, pressed surface, disabled ink, disabled surface), danger, success, warning, the meters' colours (health, stamina, the needs, XP), the icon colour | a six-digit hex colour, so the contrast check can read it |
| material | the fill under each surface (`--rpg-surface-fill`), its shading (`--rpg-surface-shadow`), what is chosen (`--rpg-accent-fill`, `--rpg-glow`), the frame's slice, width and reach, the corner radius, the backdrop's scrim | a gradient, a shadow or a border built only from the theme's colour tokens, and the widths the kit's art is drawn at. **No theme stylesheet names a file**: the tokens that carry kit art (`--rpg-frame-image`, `--rpg-emblem-image`, `--rpg-material-image`, `--rpg-frame-material-image`, `--rpg-backdrop-image`) are set on the workspace root from the theme's kit manifest (section 6.5, Q-612) |
| type | the story's typeface, the headings' typeface, the story's size step | the story: a stack of system fonts. The headings: the theme's bundled display font if it has one (Q-605, Q-616), then system fonts. A size in `rem`, so the app's text scale still applies (it sets the root's font size, `appearanceEffects.ts:81`) |

**Fonts ship with Omnix; nothing is fetched from a font service.** The story stays in system fonts, as now
(Georgia, `'Times New Roman'` and `serif`, 36 rules in `web/src/features/rpg`), because the story is read for hours
and must scale cleanly. A theme may bundle **up to one display font, for headings only** (Q-605, Q-616): an SIL Open
Font License face, a Latin `woff2` subset in the theme's kit with its licence file beside it. A theme may as well
use a system stack and bundle nothing: Modern does, and Omnix keeps the app's fonts.

A bundled font is not an `@font-face` rule in the theme's stylesheet, which holds tokens only (section 6.6, Q-612).
The kit manifest names it, and the play screen registers it through the FontFace API (`new FontFace(family, url,
{ display: 'swap' })`, added to `document.fonts`) the first time that theme is applied, so a player of another theme
never downloads it. The heading's token names the family first and a system stack after it, so the heading shows at
once in the fallback and changes face when the file arrives. It counts against the theme's share of the budget
(section 7.1, Q-606).

### 6.3 Moving today's RPG styles onto the tokens (Q-591)

Today four global stylesheets restyle RPG classes directly: 47 `.rpg-` rules in `liquid-glass-theme.css`, 8 in
`theme-presets.css`, 12 in `appearance-overrides.css`, and 8 in `styles.css` (the light mode's RPG surfaces,
`:197-204`). A table theme's tokens cannot win against a rule that sets a background outright. Each of the 75 rules
is classed (Q-600), and a rule holding several kinds of declaration is split among them:

- **appearance** (a colour, a background, a border, a shadow, and their hover, pressed and disabled states) becomes
  a token value of the Omnix table theme, the states through the control-state tokens of section 6.2;
- **typography** (a family, a weight, a size step) becomes a value of the Omnix theme's type tokens;
- **structure** (a size, a gap, a position) moves into the RPG feature stylesheet it belongs to;
- **responsive behaviour** (a rule under a width query) moves into the feature stylesheet's layout rules, under the
  measured `data-layout` of section 5.1 where it is about the tracks, or the window query where it is about phones;
- **motion** (a transition or an animation) moves into the motion system, inside the gate of section 2.6 unless it
  is on the allowlist.

No global stylesheet keeps an RPG rule of any kind. So the order is:

1. Write the token contract (section 6.2).
2. Move the RPG stylesheets onto the tokens.
3. Move each global sheet's RPG rules out, as classed above: appearance into the **Omnix** table theme, as token
   values keyed on the app theme and mode (`[data-omnix-theme="liquid-glass"] [data-rpg-theme="omnix"]`,
   `[data-omnix-appearance="light"] [data-rpg-theme="omnix"]`), structure into the feature stylesheets. The Omnix
   table theme's file is the only theme file allowed to key on the app theme.
4. Check that the Omnix table theme reproduces today's screen in every app theme and both brightnesses. This is a
   screenshot comparison, and a difference is fixed or explained before going on.
5. Add Fantasy and Cyberpunk, the two themes the existing art styles need (section 6.4); then the other four
   (section 10, step 8).
6. Check that none of the four global stylesheets holds an `.rpg-` selector (section 6.6), so the two theme systems
   never compete for one element.

### 6.4 Six genre themes, and the default (Q-601, Q-602, Q-607)

The owner's six, plus today's look (Q-601). The earlier drafts' Parchment becomes Fantasy and Chrome becomes
Cyberpunk.

| Theme | Look | Brightness (Q-607) | Headings |
|---|---|---|---|
| **Fantasy** | worn parchment panels, carved dark wood frame and rail, brass trim and gold icons, illustrated and warm | light panels in a dark frame | a classical display serif (for example Cinzel) |
| **Medieval** | rough parchment pages in riveted iron plates, a side panel, header and rail of scratched iron, muted gold | light panels in a dark frame (dark until 2026-12-19) | a rough old-style serif (for example IM Fell English SC) |
| **Cyberpunk** | dark glass, neon magenta and cyan edges with a soft glow, thin angular frames | dark | a squared technical face (for example Orbitron) |
| **Space** | deep blue-black, holographic blue lines, a starfield backdrop, rounded instrument frames | dark | a wide geometric sans (for example Exo 2) |
| **Modern** | clean light panels, steel-blue header and rail, soft shadows, a familiar dashboard | light | the system sans; no bundled font |
| **Horror** | dark gothic panels, cracked plaster and blackened wood, muted blood-red accents, low light | dark | a sharp high-contrast serif (for example Cormorant SC) |
| **Omnix** | the app theme, as now | the app's | the app's |

The fonts named are examples; step 8 settles each, checking its licence is the SIL Open Font License.

**Each genre theme has one brightness of its own** (Q-607). A neon screen in light mode, or a horror screen in
daylight, is not the look the owner asked for, and twelve variants would double the art and the contrast work. The
app's brightness setting still applies to the Omnix table theme and to everything outside the play screen, and a
player who wants their own brightness at the table chooses Omnix or a theme of that brightness. Text scale and
reduced motion apply in every theme, as section 6.1 says.

**One resolver**, `tableThemeFor(world)` in `web/src/features/rpg/rpgTableThemes.ts`, is the only place that maps
a world to a theme (Q-602). It reads, in order:

1. **The world's genre.** A campaign keeps its world's genre from creation (`setup_payload.genre`,
   `session/new_game.py:503`; the brokers upgrade already reads it, `session/upgrades/brokers.py:69`). Genres are
   free text, normalized as the server does (`normalize_genre_key`, `genesis/forge/world_forge_profile_generation.py:18`:
   lower case, words joined by `_`). The catalog holds each theme's **aliases**, and the resolver matches the
   whole key against them and nothing else (Q-615). It never splits a key into words: `space_fantasy` could read as
   Space or as Fantasy, and the order of its words must not decide. A compound genre gets a theme by being listed:

   | Theme | Aliases |
   |---|---|
   | Fantasy | `fantasy`, `classic_fantasy`, `high_fantasy`, `epic_fantasy`, `sword_and_sorcery`, `fairy_tale`, `mythic` |
   | Medieval | `medieval`, `historical`, `historical_fantasy`, `low_fantasy`, `dark_fantasy`, `grimdark`, `political`, `intrigue`, `survival` |
   | Cyberpunk | `cyberpunk`, `cyber`, `dystopia`, `dystopian` |
   | Space | `space`, `space_opera`, `space_fantasy`, `science_fantasy`, `sci_fi`, `scifi`, `science_fiction` |
   | Modern | `modern`, `contemporary`, `urban_fantasy`, `mystery`, `noir`, `thriller`, `detective`, `urban` |
   | Horror | `horror`, `gothic`, `gothic_horror`, `cosmic_horror` |

   No alias is listed under two themes, and a test holds that.

2. **The world's art style**, when the genre matches no alias: `village` → Fantasy, `cyber` → Cyberpunk, the two
   styles the server knows (`world/map_atlas.py:23`, `ART_STYLES`).
3. **Neither set** → Fantasy. The server reads a missing style as `village` (for example `rpg_bestiary_routes.py:65`),
   and so do the figures (`figures/paint.ts:9`).
4. **A style it does not know**, with a genre that matches no alias → Omnix, until a theme claims them.

So a world whose genre is listed nowhere takes the theme of its art style: `steampunk` with the `village` style
reads as Fantasy, which the player can change. A new alias is one line in the catalog, with a test.

If the play screen is not sent the campaign's genre today, it gains it as a read-only field of the play payload.
That is a web contract change (`edge/api/web_contracts.py` and the generated client), not a change to the campaign's
stored shape. A test (in `src/tests/scripts`) reads `ART_STYLES` and the genres the creator knows (the keys of
`_GENRE_ROLES`, `genesis/creator/defaults.py:127`) and fails when either names no theme. So a new art style or a new
built-in genre arrives with its table theme in the same change.

A player may choose another theme for their own screen, kept in the browser with the other appearance preferences.
The choice is **Follow the world** (the default) or one named theme, for every campaign. It is not a campaign
setting: the settings rule (takes-inspector-pacing-settings.md, Q-564) keeps settings that are not the campaign's
where they are, beside the voice and the narration style.

Following the world means every campaign changes look the first time it is opened after this lands: most of them to
Fantasy. So the first time Follow the world shows a player a table theme other than Omnix, the play screen says so
once, in a notice under the header: "This world has its own look: Fantasy." with **Keep it** and **Use my app's
look** (which chooses Omnix). The notice is dismissed for good by either button, kept in the browser, and never shown
again for any campaign.

### 6.5 Each theme's kit: drawn and painted materials (Q-603, Q-604, Q-606, Q-608, Q-609)

**Painted materials** (owner, 2026-12-19, from six reference pictures: "the views have a texture/shading on them"). Every
genre theme has two tiling pictures in place of the faint noise it had: `material.webp`, the page its text lies on
(parchment, dark glass over circuits, a nebula, a pale sheet, cracked plaster), and `frame-material.webp`, what its
header and rail are made of (leather, iron, steel). `scripts/rpg_theme_materials.py` paints them from seeded noise, so
they are Omnix's own and come out the same again, and writes `materials.json`: each file's hash and its lightest and
darkest pixel.

- A material is drawn at one size on every surface (768px, repeating), so a small card and the tall story show the
  same grain. Each page is shaded towards its edges by `--rpg-surface-shadow`, at a fixed depth that ends before the
  text.
- The material is opaque, so Q-608 is kept another way: text is checked against the lightest and darkest pixel
  themselves (section 6.6), not against a fill with a texture over it.
- In Fantasy and Medieval the side panel is of the frame's material beside a light page (`framedPanel` in the catalog,
  `data-rpg-panel="frame"` on the workspace). `table.css` gives it the colours it needs from the frame's tokens, and
  the bridge is declared again there.
- The frames have corners that reach over the padding (`--rpg-frame-reach`, wider than the border), and the header and
  the rail have the frame too. Modern has no frame image, as before.
- What is chosen (the open tab, the open panel's button, Submit) is filled with `--rpg-accent-fill` and lit by
  `--rpg-glow`; the player's lines have their own pair, `--rpg-speech` and `--rpg-speech-ink`.
- The large hero portrait of the pictures is the hero's own picture, not the theme's (Q-609; owner, 2026-12-19): the
  hero card opens with it, as wide as the card, painted in a painted world once ready and drawn from the hero's look
  before that (looks.md, "The hero's portrait"). The theme gives only what is behind it: its frame's material and a
  light in its accent. The hero's name stands under the picture, never on it. In the narrow strip it is a small round
  face beside the name.

CSS alone gives a tidy screen, not the carved and weathered one the owner asked for. So a genre theme may carry a
**kit** of art in `web/src/features/rpg/themes/assets/<id>/` (Q-603):

| Piece | Made as | Used for |
|---|---|---|
| frame | SVG, drawn as a nine-slice `border-image` | the carved wood, riveted iron, neon line or holographic edge around each panel and the rail |
| corner ornament | SVG | brass corners, rivets, gothic tracery; decorative, `aria-hidden` |
| header emblem | SVG | the mark beside the campaign title (crossed swords, a circuit mark, a sigil) |
| icon set | SVG, one stroke style per theme | the rail's seven panel icons and the headings' icons, drawn for the theme on the same 24-unit grid, so each icon keeps its meaning and its accessible name across themes |
| materials | two tiling WebP files, painted by `scripts/rpg_theme_materials.py` | the page and the frame, above |
| backdrop | a dim WebP, optional | the starfield, the haunted sky, the stone wall seen around the panels; never under text |
| display font | a `woff2` subset and its licence, optional | the headings (section 6.2) |

**One manifest for each kit** (Q-612, Q-613). `rpgTableThemes.ts` holds, for every theme, a typed kit manifest and
is the only place a kit's files are named. The CSS, the components and the tests all read it:

```ts
type RpgPanelIcon = 'inventory' | 'character' | 'journal' | 'world' | 'game_master' | 'voices' | 'settings';

type RpgThemeKit = {
  frame?: { src: string; slice: number; width: string; reach: string };
  corners?: string;
  emblem?: string;
  icons: Record<RpgPanelIcon, string> | null; // null: the shared default icons
  material: { src: string; lightest: string; darkest: string }; // measured, section 6.6
  frameMaterial: { src: string; lightest: string; darkest: string };
  backdrop?: string;
  font?: { family: string; src: string; licence: string };
};
```

The paths come from `import.meta.glob` over the kit's folder with `?url`, so a URL is a string in the RPG chunk and
the file is fetched only when used. When a theme is applied, the play screen sets the art tokens of section 6.2 on
the workspace root from its manifest, and registers its font. The icon set maps the seven panels' **stable ids** to
SVG files: a theme changes an icon's shape, never which panel it stands for or the button's accessible name, which
stays the panel's title. An icon is drawn as a CSS mask filled with `--rpg-icon-colour`, and is `aria-hidden`. A
theme with no icon set uses today's icons. A test fails when a manifest names a file that does not exist, a file in
a kit folder is named by no manifest, an icon set lacks one of the seven ids, or a file has no provenance line.

**Each theme its own shape language.** The carved frame and wooden rail are Fantasy's signature, not a frame every
theme recolours. Medieval's frame is riveted iron plates, Cyberpunk's is a thin angled line with clipped corners,
Space's a rounded instrument bezel, Modern's a plain soft-shadowed edge with no frame image at all, and Horror's
blackened wood with cracked plaster. The owner's review of a kit checks this as well as the art's quality.

**Where the art comes from** (Q-604). Every SVG piece is drawn for Omnix in the repository, as the map's figures
are. A raster texture or backdrop is made for Omnix, with the image generation painted worlds already use, or is a
CC0 work. Each file has a line in `themes/assets/PROVENANCE.md`: what it is, who or what made it, from what prompt
or source, its licence, and the date. Nothing is taken from Open Game Master or from the concept images, which are
the owner's sketches of the look, not assets. The owner approves each theme's kit by eye before it lands.

**Pictures are the world's, not the theme's** (Q-609). The concepts show a painted hero and scene in every theme.
Those come from the world: painted worlds already have painted portraits and scenes (looks.md, painted mode). A
world without them shows what it shows today, the drawn figure and the drawn scene, inside the theme's frame. A
theme never supplies a stock portrait or a stock scene, which would show the wrong person or the wrong place.

**Text never sits on art that was not measured** (Q-608, revised 2026-12-19). A surface with text has a fill made of
the theme's colour tokens and its material over it, whose every pixel the contrast check bounds. A backdrop is shown only where there is
no text: in the gaps around the panels, under a scrim. So contrast stays checkable (section 6.6).

**A share of the budget for each theme, fetched on use** (Q-606). A kit's files, with its font, total at most
**150 KB gzipped**, and each SVG piece at most 8 KB. The theme stylesheets are all in the RPG's chunk and hold only
tokens. A kit's art tokens are set, and its font registered, only when its theme is applied, and the browser
fetches an image only when a rule that uses it applies, so a player downloads only the kit of the theme on screen. The budget check measures each kit on its own (section 7.1).

Still out of this plan: themes players make from their own colours, and a different arrival animation for each
theme. **No theme animates**: a neon edge glows but does not flicker, and a backdrop does not move. The rest of Omnix
keeps the app themes.

### 6.6 One catalog, checked (Q-586)

- `rpgTableThemes.ts` is the only list of ids: id, label, description, its brightness (`light`, `dark`, or `app`
  for Omnix), its genre aliases, the art styles it serves, its kit manifest (section 6.5), and a preview. The
  appearance settings, the play screen, the resolver and the tests all read it.
- Each theme is one stylesheet, `web/src/features/rpg/themes/<id>.css`, in the `themes` layer, scoped to
  `[data-rpg-theme="<id>"]`. It holds `--rpg-*` declarations only: no `@font-face`, no file, no other rule (Q-612).
  Only the Omnix theme's file keys on the app's mode (`[data-omnix-appearance="light"]` or `"dark"`) and app theme;
  a genre theme has one set of values and never reads either.
- **Each theme is checked in the brightness it has** (Q-614). The six genre themes are checked and screenshotted
  in their own brightness only: Fantasy, Medieval and Modern light, Cyberpunk, Space and Horror dark. Omnix is
  checked and screenshotted in both. Each genre theme is also drawn under both values of the app's mode, and the two
  must compute the same tokens, so changing the app's brightness never changes a genre theme.
- A unit test reads every theme, in the brightness or brightnesses above, and fails on:
  - a theme missing a token, or a declaration that is not an `--rpg-*` token of the contract;
  - a value of the wrong kind (a colour that is not six-digit hex, a material naming anything but the theme's
    colour tokens or its own kit, a font stack naming a font that is neither a system font nor the theme's bundled
    one);
  - a kit file without a `PROVENANCE.md` line, or a kit over its size (section 6.5);
  - contrast below WCAG's bar, over **the pairs components actually use**. The catalog lists each pair (ink on
    surface, ink on raised surface, muted ink on sunken surface, accent ink on accent, danger on surface, a meter's
    colour on its track, and the rest), and a component test checks that each RPG stylesheet uses only listed pairs.
    Text needs 4.5:1. Interactive boundaries (a control's border, a separator handle) and the focus ring need 3:1.
    Purely decorative rules (a hairline between sections) have no bar. Where a text surface's fill is a gradient,
    the text is checked against **every stop** of it, and the worst counts. On a painted material the text is
    checked against its lightest and darkest pixel, which `materials.json` keeps with the file's hash, and the test
    fails when a file is no longer the one measured;
  - an id missing from the catalog or its stylesheet;
  - a `.rpg-` selector in an app theme stylesheet once step 3 of section 6.3 is done.
- **Forced colours** (Windows high contrast). Under `@media (forced-colors: active)` a table theme gives up its
  materials as well as its colours: no grain, no texture, no frame image, no ornament, no backdrop, no gradient
  fill, no decorative shadow. Surfaces map to `Canvas`, text
  to `CanvasText`, controls to `ButtonFace` and `ButtonText`, the accent and the open panel's mark to `Highlight`,
  and boundaries to `CanvasText` borders. The focus ring stays visible (`outline` in `Highlight`), and every
  boundary that means something (a card's edge, a separator handle) keeps a 1px border.

### 6.7 Choosing a theme

Settings, Appearance is split into two headed groups, **App appearance** (the app theme, brightness, text scale,
density, reduced motion, as now) and **RPG table appearance**, so a player can keep Graphite everywhere else and
Fantasy at the table. The table group has a preview card for Follow the world and for each theme. The
play screen's More menu gains **Table theme**, which opens the same row in the panel column (or the sheet), so the
player sees a pick restyle the screen in place. A change crossfades with the RPG's own transition, typed so that
section 2.5's `:active-view-transition-type(rpg)` rules style it (Q-611):

```ts
if (crossfadeSupported() && !motionReduced()) {
  document.startViewTransition({ update: () => applyTableTheme(themeId), types: ['rpg'] });
} else {
  applyTableTheme(themeId);
}
```

An untyped `startViewTransition(callback)` would get the browser's default crossfade instead. `applyTableTheme`
sets `data-rpg-theme` and the kit's art tokens, and registers the kit's font.

## 7. Speed

### 7.1 A size budget (Q-587)

`web/vite.config.ts` gains `build.manifest: true`. After `npm --prefix web run build`, a check
(`web/scripts/check-bundle-budget.mjs`) reads `dist/.vite/manifest.json` and measures two loads, each the **whole
static closure** of its entry:

- **The shell**: the entry chunk, every chunk it reaches through `imports` (recursively, without following
  `dynamicImports`), every `css` file of those chunks, and every `assets` file they name.
- **Entering the RPG**: the shell, plus the RPG module's chunk (the dynamic import `features/rpg/module.ts` loads)
  with its own static closure, CSS and assets. This is what a player downloads to reach the play screen.

Each is summed gzipped. Table theme kits (section 6.5) are left out of both sums, because a player fetches only the
kit of the theme on screen. Each kit is measured on its own instead: every file in
`web/src/features/rpg/themes/assets/<id>/`, its font included, gzipped, at most 150 KB, and each SVG at most 8 KB. The numbers are held
against `web/scripts/bundle-budget.json`, starting at today's, and the check fails when either grows past its
budget. Raising a budget is a deliberate change to that file, with its reason in the commit.

### 7.2 The screen answers at once (Q-592)

- The press response (section 2.3) gives every control a visible answer in the same frame.
- **The pending entry already exists, and this plan only styles it.** `rpgTurnUiStore.ts` keeps one lifecycle,
  keyed by a `submissionId` made for each send (`createRpgSubmissionId`, `:54`):
  - submitted: `beginRpgTurnUiSubmission` adds the player's line (`optimistic`) and a pending entry (`:62-91`);
  - accepted: `completeRpgTurnUiSubmission` replaces both, matched by `submissionId` (`:94-117`);
  - failed: `failRpgTurnUiSubmission` marks both `failed` (`:165-176`);
  - dropped: `discardRpgTurnUiSubmission` removes them (`:183`).
  No text or time is ever compared. This plan adds motion and states to that lifecycle and nothing else:
  - the pending entry breathes (section 2.7);
  - a failed entry is shown as failed, in words. It never looks like a committed action. The player sends again
    as now, which is a new submission;
  - a refusal from the server shows the moment it arrives.

  **Submission is not this plan's to change** (Q-599). There is no client resend today (section 1). A browser test
  checks that one send makes one request. If any test of this plan finds a send that makes two, or a failed entry
  that can be sent twice, it is filed and fixed on its own branch in the turn submission code, outside this plan.
- **Never state.** The pending and failed entries are the browser's alone. They are never sent as turn context,
  never folded into memory or narration, and never stored.
- **One announcement for each outcome, by one announcer** (Q-598). Swapping a pending node for a committed one
  inside a `role="log"` is not announced the same way by every screen reader, and hiding the pending entry with
  `aria-hidden` would also hide it from a player reading the story. So:
  - every entry, pending ones included, stays in the story and readable by ordinary navigation, with its state in
    its text ("sending", "failed");
  - the conversation log keeps its role and name ("Conversation", `RpgStoryScene.tsx:105`) but is set to
    `aria-live="off"`, so no change inside it is announced by itself;
  - one visually hidden `role="status"` region, `RpgAnnouncer`, speaks each outcome once: the turn's narration
    when it is final, a refusal when it arrives, a failure in words. Sending announces nothing: the player knows
    what they sent.
  - **Outcomes are queued, not overwritten** (Q-617). Each outcome is keyed by its `submissionId` and its kind
    (final, refused, failed), so a re-render or a repeated event never adds it twice. Each is appended to the region
    as its own child node, rather than replacing the region's text, so two outcomes arriving together (a refusal,
    and another send failing) are both read, in the order they came. A node leaves the region after it has been
    there for several seconds, and the region never holds more than a few.

  That changes what a screen reader hears today (every addition to the log). The manual check below confirms it is
  better before it lands.
- **Heard, not only checked.** Playwright and axe cannot tell what a player hears. Before step 5 lands, the owner (or
  whoever builds it) plays three turns, one of them refused and one failed, with NVDA on Firefox or Chrome on Windows,
  and with VoiceOver on Safari on a Mac if one is at hand. The result is written in the step's review.
- **Long stories.** Story entries older than the last ten get `content-visibility: auto` with
  `contain-intrinsic-size: auto 8rem`. The `auto` keyword keeps an entry's height once it has been drawn. An entry
  never drawn yet is laid out at 8rem until it is, so scrolling into it for the first time can shift the page. The
  story pins its scroll position to the entry in view while older entries are drawn (`overflow-anchor`, the
  browser's scroll anchoring, kept on). The controls inside older entries stay in the tab order. The long-story test
  (section 8) holds this to account, rather than the plan claiming it.
- A panel's content loads with the panel, as now. The theme stylesheets are small enough to ship with the RPG chunk,
  and the budget shows it.

## 8. Gates

- **Unit (vitest):**
  - `answer.ts` skip rules: disabled controls, `[data-no-motion]`, Mantine's own press, anything outside a scope;
  - `pill.ts` places on the chosen item, moves on change, removes itself when the row leaves, and does nothing while
    `motionReduced()`;
  - `motionReduced()` true under either signal, and updating when either changes;
  - `<Reveal>`: inert and hidden from its first leaving frame, the focus moved out first, unmounted at once under
    reduced motion;
  - the router's `types` returning `false` for every navigation that does not touch `/rpg`, and for any navigation
    while motion is reduced;
  - `rpgTransition` returning `{ duration: 0 }` under reduced motion, and `theme.ts` with no transition defaults;
  - the tokens in `tokens.css`, every `motion-*` keyframe using them, and no theme file setting one;
  - the panel list complete, and each panel's button with `aria-expanded` and `aria-controls`;
  - the separators: role, orientation, names, `aria-controls` and values; arrows, Home and double-click; a clamp
    that leaves the saved width alone;
  - the theme catalog, the token kinds, the contrast check and the scoping check (section 6.6);
  - `tableThemeFor`: every alias of section 6.4's table; the compounds that could read two ways (`space_fantasy`,
    `historical_fantasy`, `dark_fantasy`, `urban_fantasy`) reading as listed; no alias under two themes; a genre it
    does not know with `village`, with `cyber` and with no style; neither set; both unknown; and the player's choice
    kept in the browser;
  - the kit manifests: every file named exists, every kit file is named, every icon set has the seven ids, every
    file has a provenance line, and applying a theme sets its art tokens and registers its font once;
  - the theme switch starting `startViewTransition` with `types: ['rpg']`, and swapping at once when typed
    transitions are missing or motion is reduced;
  - `RpgAnnouncer`: two outcomes in one frame both appended, in order; the same outcome twice appended once;
    old nodes removed.
- **Scripts (`src/tests/scripts`):**
  - the literal-timing check counts `transition` and `animation` declarations with literal times in
    `web/src/features/rpg/*.css`. Today's count is the ceiling, and each step lowers it;
  - a motion-gate check finds, outside the gate in `web/src/features/rpg` and `web/src/design/motion.css`, any
    `animation`, any `transition: all`, and any transition naming a property not on the allowlist of section 2.6
    (`width`, `height`, `grid-template-rows`, `box-shadow`, `filter`, `transform`, `opacity` and every other);
  - no global stylesheet (`styles.css`, `appearance-overrides.css`, `theme-presets.css`, `liquid-glass-theme.css`)
    holds an `.rpg-` selector, once section 6.3's step 3 is done;
  - every `ART_STYLES` entry and every genre the creator knows (`_GENRE_ROLES`) has a table theme;
  - every kit file has a provenance line, and the kit's licences are ones the catalog allows.
- **Browser (Playwright, with the mocked API the existing play-screen specs use):**
  - motion: play two turns, switch tabs, open and close a panel. With motion on, the pill moves and the new entry
    animates. With reduced motion on (the emulated media, then the setting), rule 5 of section 4 holds after each
    step, the dice show at rest, and the ambient loops stand still;
  - crossfade: entering and leaving `/rpg` starts a view transition (a spy on `document.startViewTransition`). Moving
    between two other modules does not. With typed transitions reported unsupported (`CSS.supports` stubbed false),
    none starts. Focus after a crossfaded navigation is where it is after a plain one, and the story log announces
    nothing from the screen it left;
  - **the boundary**: chat, trading and settings are screenshotted, and their animations listed, before the RPG is
    opened and again after it has been used. The two must be identical;
  - layout: every row of section 5.1's table, by window, sidebar and text scale, shows the layout the table names,
    and a play screen just under and just over 63rem flips between them; at 1180px with the sidebar shown and at 140%
    the sheet layout is in use; the 761 and 760px windows show the bar with labels and icons only; at 390px the
    full-width sheet; in every case all seven panels open, the story is never covered in the docked layout, and
    nothing overflows sideways; a dragged width survives a reload and comes back after the window is narrowed and
    widened;
  - pending entries: a send makes one request; a pending entry readable in the log; the announcer's text after an
    accepted turn, a refusal and a failure, each said once; a refusal shown with no delay;
  - long story: a fresh load of 60 entries of very different heights (one line to a long scene); scroll to the top
    through entries never drawn before, then back to the latest, with the entry in view never moving by more than
    a line; Tab reaching a control in an old entry;
  - themes: the Omnix table theme matching today's screenshots in every app theme and both brightnesses; each theme
    screenshotted for the owner (the Omnix theme in light and dark, each genre theme in its own brightness); each
    genre theme identical under both app modes; axe passing on each; a kit, and its font, fetched only while its
    theme shows; under emulated forced colours, no grain, texture,
    frame image or gradient drawn, the focus ring visible, and every card's edge drawn; the first-use notice shown once and never
    again.
- **Manual:** the screen-reader check of section 7.2, written in step 5's review.
- **Smoothness:** a Playwright performance trace of a turn arriving and of a panel opening. No long task over 50ms
  comes from the motion scripts, an entrance causes no layout shift (CLS 0 for the turn's entry), and the next paint
  after a press comes within 100ms on the dev machine.
- **Size:** the budget check (section 7.1). The motion files add under 4 KB gzipped, each theme's stylesheet under
  4 KB, and each kit within its 150 KB.

## 9. Owner questions (Q-569 to Q-617)

Built on the recommended answer to every question below (the owner asked for the plan to be implemented,
2026-12-18); Q-610 is the owner's own decision. Any answer can still be changed.

| Q | Question | Recommendation | Needed before |
|---|---|---|---|
| Q-569 | **Shared tokens, opt-in scope**: the tokens and helpers go in `web/src/design` for the whole app, but only roots marked `data-motion-scope` get the press response and pill, and the RPG's is the only one in this plan? | Yes: one set of speeds for the app, and no other module's feel changes until it opts in. | step 2 (must settle) |
| Q-570 | **The token values** of section 2.1, taken from Open Game Master's tuned set, and set by no theme? | Yes, tuned later by eye in the owner playtest. | step 3 |
| Q-571 | **A crossfade only into and out of the RPG**, through the router's `types` callback, never React's canary `<ViewTransition>`; panel swaps inside the play screen by an entrance class? | Yes. | step 5 |
| Q-572 | **Every control in the RPG's scope lifts and presses**, skipping Mantine's own press, the map and `[data-no-motion]`? | Yes. | step 4 |
| Q-573 | **No pointer physics** (magnet, tilt, sheen, ripple) in this plan? | Yes: costly, and suited to card hands we do not have. | step 4 |
| Q-574 | **Motion opted into, not zeroed**: every moving rule inside a gate that both reduced-motion signals must allow, with one script reader of both, and no new low-effects setting? | Yes. | step 2 (must settle) |
| Q-575 | **The play-screen moments** of section 2.7, narration fading in whole (no typewriter), and the dice, the map's pulses and the ambient loops at rest under reduced motion? | Yes. | step 5 |
| Q-576 | **Our own code**, written from this description, rather than Open Game Master's files with their MIT notice? | Yes: short helpers, different names and Mantine skip rules. | step 4 |
| Q-577 | **A ceiling on literal timings** in the RPG's stylesheets, lowered by each step? | Yes. | step 3 |
| Q-578 | **Panels dock beside the story** when the play screen has room for the four tracks (Q-597), and stay a sheet otherwise? | Yes: the story is never half covered on a desktop. | step 6 (must settle) |
| Q-579 | **Columns that grow with the window**, the story held to about 72 characters a line, cards following their column by container queries? | Yes. | step 6 |
| Q-580 | **Widths the player can drag**: full separator semantics, saved only by a drag or a key, clamped while drawn without losing the saved width, kept in the browser? | Yes. | step 6 |
| Q-581 | **All seven panels in one list**: on the rail when docked, on the bar or in the sheet's menu otherwise, and kept in the More menu at every width? | Yes. | step 6 |
| Q-582 | **Table themes**: the play screen wears its own theme by `--rpg-*` tokens on the workspace root, the rest of Omnix keeps the app theme, and brightness, text scale and reduced motion stay the app's? | Yes. | step 7 (must settle) |
| Q-583 | ~~The first three themes: Parchment, Chrome and Omnix~~ | Replaced by Q-601. | |
| Q-584 | ~~The default follows the world's art style~~ | Replaced by Q-602; the first-use notice and the split Appearance groups stay. | |
| Q-585 | ~~Materials in CSS only~~ | Replaced by Q-603. | |
| Q-586 | **A typed token contract** (colour, material, type), fonts bundled or system only (Q-605), checked theme files, and contrast held in the brightness or brightnesses each theme has (Q-614)? | Yes. | step 7 |
| Q-587 | **A size budget** on the whole static closure of the shell and of entering the RPG, assets and fonts included? | Yes. | step 1 |
| Q-588 | **The motion scope, the crossfade and the Mantine timings stay in the RPG**: no change to `theme.ts` or to how any other module navigates, held by a browser test? | Yes. | step 2 (must settle) |
| Q-589 | **Reduced motion checked on the RPG workspace's subtree**, allowing only colour, background, border and outline transitions, with its own test for any canvas added later? | Yes. | step 2 |
| Q-590 | **Four named areas and four grid tracks**, the rail's width always counted, and the sheet layout used whenever the tracks do not fit? | Yes. | step 6 |
| Q-591 | **The app themes' RPG rules move into the Omnix table theme**, matching today's screen, with no `.rpg-` selector left in an app theme? | Yes. | step 7 |
| Q-592 | **The existing pending lifecycle only styled**: matched by `submissionId`, failed shown as failed, one announcement, a retry never sending twice, nothing of it ever state? | Yes. | step 5 |
| Q-593 | **Leaving content inert at once**: no focus, pointer or reading from its first leaving frame, focus moved first, unmounted at once under reduced motion? | Yes. | step 3 |
| Q-594 | **An allowlist outside the motion gate**: only colour-type transitions (`color`, `background-color`, `border-color`, `outline-color`, `text-decoration-color`, `fill`, `stroke`), with `width`, `height`, `grid-template-rows`, `box-shadow`, `filter`, `transition: all` and everything else inside it, the bars' width transitions included? | Yes. | step 3 |
| Q-595 | **The pointer response skips an element with its own `translate`, `scale` or `rotate`**, read from its computed style at the press? | Yes. | step 4 |
| Q-596 | **The crossfade only where both view transitions and typed transitions are supported**, plain navigation otherwise, and no claim that it moves focus? | Yes. | step 5 |
| Q-597 | **The docked layout chosen by the play screen's measured width** (63rem at the current text scale), not by the window, so the app's sidebar and a large text scale are counted? | Yes. | step 6 (must settle) |
| Q-598 | **One announcer**: the log stays readable but stops announcing by itself, and a status region says each outcome once (narration when final, a refusal, a failure), checked by ear with NVDA, and VoiceOver where a Mac is at hand? | Yes. | step 5 |
| Q-599 | **Submission stays outside this plan**: a send that makes two requests, if a test finds one, is fixed on its own branch in the submission code? | Yes. | step 5 |
| Q-600 | **All 75 global RPG rules classed and moved**, `styles.css`'s 8 included: appearance (with hover, pressed and disabled states) and typography into the Omnix table theme's tokens, structure and responsive rules into the feature stylesheets, motion into the motion system and its gate, none left in a global sheet? | Yes. | step 7 |
| Q-601 | **Six genre themes and Omnix**: Fantasy, Medieval, Cyberpunk, Space, Modern and Horror, looking as section 6.4 describes, plus today's look as Omnix; Parchment becomes Fantasy and Chrome becomes Cyberpunk? | Yes. | step 7 (must settle) |
| Q-602 | **The default follows the world's genre, then its art style**, through one resolver and a table of genre words (no style and no genre to Fantasy, anything unknown to Omnix), with the genre sent to the play screen if it is not already, and a test that every built-in genre and art style has a theme? | Yes. | step 7 (must settle) |
| Q-603 | **Each genre theme may carry a kit**: SVG frames, corner ornaments, an emblem and an icon set, small tiling textures and an optional dim backdrop? | Yes: this is what makes the look authentic rather than tidy. | step 7 (must settle) |
| Q-604 | **Where kit art comes from**: SVG drawn for Omnix in the repository; textures and backdrops made for Omnix with the image generation painted worlds use, or CC0; a provenance line for every file; the owner approves each kit by eye? | Yes. | step 7 |
| Q-605 | **Up to one bundled display font per theme, for headings only**: an Open Font License face, a Latin woff2 subset with its licence in the kit, registered when the theme is first applied, never fetched from a font service, the story staying in system fonts? | Yes: headings carry the genre, the story stays easy to read for hours. | step 7 |
| Q-606 | **A size cap per kit**: 150 KB gzipped with its font, 8 KB per SVG piece, fetched only while its theme shows, measured apart from the shell and the RPG entry? | Yes. | step 7 |
| Q-607 | **Each genre theme has one brightness** (Fantasy and Modern light, the others dark), with the app's brightness applying to the Omnix theme and outside the play screen? | Yes: one look per genre, as the concepts show; a player wanting their own brightness picks Omnix. | step 7 (must settle) |
| Q-608 | **Text never on raw art**: text surfaces filled with colour tokens and the texture laid over at a set strength, backdrops only where there is no text, and the texture's lightest and darkest pixels counted in the contrast check? | Yes. | step 7 |
| Q-609 | **Pictures are the world's**: the portrait and scene come from a painted world or from today's drawn figure and scene, inside the theme's frame, and no theme supplies stock pictures? | Yes. | step 7 |
| Q-610 | **No composer modes in this plan**: the concepts' Do, Say, OOC and Direct row is left out; the composer keeps its own controls (the command field, Narration, Ask the game master, the quick actions, Undo last turn), and modes, if wanted, get their own plan because they change how a command is read? | **Decided by the owner, 2026-12-18: keep Omnix's current way.** No composer modes; a theme dresses the composer and never changes what a control does. | decided |
| Q-611 | **A theme change uses the RPG's typed transition**: `startViewTransition({ update, types: ['rpg'] })` behind `crossfadeSupported()` and `motionReduced()`, a plain swap otherwise? | Yes. | step 7 |
| Q-612 | **Theme stylesheets hold tokens only**: no `@font-face` and no file path in them; fonts registered through the FontFace API and art tokens set from the kit manifest? | Yes. | step 2 (must settle) |
| Q-613 | **One typed kit manifest per theme** in `rpgTableThemes.ts`, the only place a kit's files are named, mapping the seven panels' stable icon ids and every kit file? | Yes. | step 2 (must settle) |
| Q-614 | **Each genre theme checked and screenshotted in its own brightness only, Omnix in both**, and each genre theme drawn the same under both app modes? | Yes. | step 7 |
| Q-615 | **Genre matching by whole aliases only**, compound genres listed explicitly, no alias under two themes, never by splitting a key into words? | Yes: predictable as genres grow. | step 7 (must settle) |
| Q-616 | **Display fonts optional**: Modern bundles none, Omnix keeps the app's fonts, and any theme may use a system stack? | Yes. | step 7 |
| Q-617 | **The announcer queues outcomes**: keyed by submission and kind, each appended as its own node in order, old nodes removed, so near-simultaneous outcomes are all read? | Yes. | step 5 |

## 10. Build order

Each step is its own branch and review, in this order:

1. **The size budget** (section 7.1), so every later step is measured against today.
2. **The boundaries**, written down and tested before any motion. The motion scope, installed and removed by the RPG
   module. `motionReduced()` and the CSS gate. The router's `types` callback, returning `false` for now. The panel
   list and the four named tracks as types and tests. The token contract of section 6.2, and the kit manifest's
   type with its seven icon ids (section 6.5). The browser boundary test.
3. **Motion foundation**: the tokens, `motion.css` with its classes inside the gate, `<Reveal>`, the RPG's 16
   keyframes moved into the gate, the dice onto `motionReduced()`, the literal-timing and motion-gate checks.
4. **Pointer and pill**: `answer.ts` and `pill.ts` in the RPG's scope.
5. **Play-screen motion**: section 2.7's moments, the pending entries' states, `RpgAnnouncer` and its check by ear,
   `content-visibility`, and the router's `types` turned on for `/rpg` behind `crossfadeSupported()`.
6. **Layout**: the four tracks and their areas, the measured `data-layout`, the panel column and the panel rail,
   the seven panels at every width, the line length, the container queries, the separators. **Then the owner plays
   on it**, on the desktop app and a phone, before any theme is built: the geometry, the density and how the panels
   behave are settled first, so a theme never dresses a layout that is wrong.
7. **Table themes**: section 6.3's six steps in order, with Fantasy and Cyberpunk and their kits, then the resolver,
   the catalog and its checks, the kit manifests and the loading of kit art and fonts, the kit budget, the typed
   theme-switch transition, the split Appearance groups, the first-use notice and the More menu
   entry. The owner approves both kits by eye.
8. **The other four themes**: Medieval, Space, Modern and Horror, one review each, each kit approved by the owner
   before it lands.
9. **Verification**: every browser, accessibility, smoothness and size gate on the finished whole. Then the owner
   looks at it on the desktop app and a phone.

The system map: `web_shell` (`web/src/design/`) gains "motion tokens, the CSS gate and the scoped pointer helpers"
in its summary. `web_play` gains "motion scope root, four named areas and table themes". Run
`python scripts/system_map.py owner` on the touched files, fix `scripts/system_map_data.py`, and rebuild.
`docs/rpg/current-state.md` and the roadmap's section 11 get a line as each step lands.

## 11. Review record

**Forwarded review 1 (2026-12-18)**, on the first draft: "direction approved, revise before implementation", with
three blocking points and several corrections. Every point was checked in the code (and, for the router, in the
installed `@tanstack/router-core` 1.171.13) and taken:

| Point | Second draft |
|---|---|
| `defaultViewTransition: true` is router-wide, against the opt-in scope | The `types` callback (confirmed in `router-core/dist/esm/router.d.ts:551-559`: it may return `false`) starts a crossfade only into or out of `/rpg`, and never under reduced motion. Its CSS is keyed to the `rpg` type (section 2.5) |
| Mantine defaults in the shared `theme.ts` would reach every module | `theme.ts` is unchanged. RPG components pass `transitionProps` through `rpgTransition` (section 2.5) |
| Zeroing duration tokens to 0.01ms is not reduced motion | Motion is opted into inside a gate that both signals must allow. Only colour-type transitions live outside it. One script reader, `motionReduced()` (section 2.6) |
| Dice, combat and map "unchanged" contradicts the reduced-motion rule | Their motion follows the gate, and they show at rest under it. The dice read only the media query today (`rpgDiceSettings.ts:29-35`), and move onto `motionReduced()` |
| A document-wide `getAnimations()` test; canvases invisible to it | The check runs on the workspace subtree, allowing colour-type transitions only. No RPG canvas animates today (the two `requestAnimationFrame` calls scroll and focus). A later canvas brings its own test |
| The grid has three tracks for four areas | Four named areas and four tracks, the rail's 4.5rem counted, the arithmetic shown at the default and the largest text scale (section 5.1) |
| "The rail and the panel each get a handle" is ambiguous | The areas are named hero column, story column, panel column and panel rail, and the two handles are named by the columns they resize |
| No route to game master, voices or settings below 1180px | One list of seven panels, shown whole at every width, and the More menu keeps its entries (section 5.2) |
| Test at 1179, 1180 and near 760 | 1440, 1180, 1179, 980, 761, 760 and 390 |
| Table-theme tokens cannot beat app-theme rules that restyle RPG classes | Counted: 47, 8 and 12 `.rpg-` rules in the three app theme sheets, and 8 in `styles.css`. Six ordered migration steps, the Omnix table theme matching today by screenshot, and a check against `.rpg-` in app themes (section 6.3) |
| One art-style resolver, with an unknown-style fallback consistent with the figures | `tableThemeFor`. No style reads as village, as the server and the figures already do. An unknown style reads as Omnix. A test ties `ART_STYLES` (`world/map_atlas.py:23`) to the catalog (section 6.4) |
| Typography must not override text scale; local fonts | Sizes in rem (the app scales the root's font size, `appearanceEffects.ts:81`). Local and system stacks only, which is what the RPG already uses (section 6.2) |
| Material tokens versus "tokens only" | A typed contract of colour, material and type tokens, and a checker that knows each kind (sections 6.2, 6.6) |
| Themes changing motion speed | No theme sets a motion token (section 2.1) |
| Separator semantics; saved width under a narrow window | Full separator attributes; saved only by a drag or a key; clamped while drawn (section 5.3) |
| `aria-controls` alone does not say a panel is open; a list of panel buttons is not a tablist | The buttons already carry `aria-expanded` (`RpgPlayPanels.tsx:89`). They stay disclosure buttons, not tabs. Focus moves to the panel and back (section 5.2) |
| Leaving content must be inert, focus moved, immediate under reduced motion | `<Reveal>`'s three rules (section 2.2, Q-593) |
| Crossfades and focus or live regions | Focus lands on the new heading, the log announces nothing from the old screen, and both are tested |
| A pending entry announced twice | Not announced while pending; replaced under the same key; announced once (section 7.2) |
| The pending entry's lifecycle, correlation by id, never state | The lifecycle already exists, keyed by `submissionId` (`rpgTurnUiStore.ts:54-183`). The plan only styles it, records the retry path, and keeps it out of state (section 7.2, Q-592) |
| `content-visibility` scroll and keyboard checks | `contain-intrinsic-size: auto 8rem`, and a long-story browser test (sections 7.2, 8) |
| Budget over the whole closure, with assets and fonts | The static closure of the shell and of entering the RPG, from the Vite manifest's `imports`, `css` and `assets` (section 7.1) |
| A boundary test for other modules | Chat, trading and settings screenshotted and their animations listed, before and after using the RPG (section 8) |
| Settle the boundaries before the motion helpers | Step 2 of the build order |
| "Don't animate everything" | A restraint rule in section 2.7: motion answers or marks a change, and never decorates |

The review's six new questions are Q-588 to Q-593, as it numbered them.

**Forwarded review 2 (2026-12-18)**, on the second draft: "architecture substantially approved, a few corrections
before implementation". Every point was checked in the code and taken. Checking turned up two things the review could
not see, both marked below.

| Point | Third draft |
|---|---|
| The gate checker names five properties, but rule 4 allows only colour-type ones: `width`, `height`, `grid-template-rows`, `filter`, `box-shadow`, `all` slip through | An allowlist outside the gate (section 2.6, Q-594). The check refuses every other property. The five RPG progress bars with width transitions are named and move inside the gate. No `transition: all` exists in `web/src` |
| Audit Mantine's animations in the RPG | The RPG uses only `Button`, `Text` and `Progress` from Mantine: no animating component. `rpgTransition` stays for any added later, and the subtree check catches motion from any source (section 2.5, rule 5) |
| Animating `translate` and `scale` can disturb an element that sets them itself | A skip rule on the computed `translate`, `scale` and `rotate` at the press. None is set in the RPG's stylesheets today (Q-595) |
| View transitions and typed transitions are separate capabilities; a snapshot moves no focus | `crossfadeSupported()` requires both, else plain navigation. **Found:** nothing in Omnix moves focus on a route change, so the claim that focus lands on the new heading is dropped. The test now checks that the crossfade changes nothing about focus (section 2.5, Q-596) |
| At 140%, 62.3rem does not fit 1180px; named lines are not named areas | The docked layout is chosen by the play screen's measured width against 63rem at the current text scale. **Found:** the app's 19.5rem sidebar (`styles.css:64`) leaves about 868px of a 1180px window, so even at 100% the earlier drafts' 1180px threshold was wrong. `grid-template-areas` with `grid-area` placement, and a table of windows, sidebar states and scales (section 5.1, Q-597) |
| `aria-hidden` hides a pending entry from reading too; a log's announcement of an in-place swap varies | Pending entries stay readable. The log stops announcing by itself (`aria-live="off"`, keeping its role and its existing name "Conversation"). One `RpgAnnouncer` status region says each outcome once, keyed by `submissionId`. A check by ear with NVDA, and VoiceOver where a Mac is at hand (section 7.2, Q-598) |
| Retry is submission behaviour, not presentation | There is no client resend today: the "Retry" in `RpgStoryCards.tsx:35` is a story card offering a new turn. A test checks one request per send, and any defect is fixed outside this plan (Q-599) |
| `styles.css`'s 8 RPG rules are not covered by the final check | They are the light mode's RPG surfaces (`styles.css:197-204`). All 75 global rules are classed as appearance or structure and moved, and the check covers all four global sheets (section 6.3, Q-600) |
| Never-drawn entries use the 8rem fallback, so "no jump" is too strong | The claim is withdrawn. Scroll anchoring is kept on, and the long-story test loads fresh, with mixed heights, scrolling through entries never drawn (sections 7.2, 8) |
| Forced colours should drop materials too; contrast over the pairs actually used and every gradient stop; decorative rules apart | Forced colours give up grain, gradients and shadows and map to system colours, keeping focus and boundaries. Contrast is checked over the catalog's listed pairs, worst gradient stop counting, at 3:1 for interactive boundaries and with no bar for decoration (section 6.6) |
| Existing campaigns turning Parchment should not surprise the player; tell app and table appearance apart | A one-time notice with "Use my app's look", and Settings split into App appearance and RPG table appearance (sections 6.4, 6.7, Q-584) |
| The owner should look at the layout before themes are built | Step 6 ends with the owner playing on the layout, on the desktop app and a phone, before step 7 |

The review's seven new questions are Q-594 to Q-600, as it numbered them.

**Forwarded review 3 (2026-12-18)**, on the fourth draft: "visual direction approved, layout and motion
architecture approved, theme implementation contract needs refinement". Checked and taken; the DOM types Omnix
builds with (`lib.dom.d.ts`) confirm `startViewTransition` takes an options object with `types`.

| Point | Fifth draft |
|---|---|
| A manual `startViewTransition` gets no `rpg` type | The theme switch passes `types: ['rpg']`, behind `crossfadeSupported()` and `motionReduced()` (section 6.7, Q-611) |
| `@font-face` cannot live in a tokens-only stylesheet; icons need a runtime mapping | Theme stylesheets hold tokens only. Fonts are registered through the FontFace API from the kit manifest, and art tokens are set from it, so no stylesheet names a file. The manifest maps the seven panels' stable icon ids (sections 6.2, 6.5, Q-612, Q-613) |
| "Both brightnesses" contradicts Q-607 | Genre themes are checked and screenshotted in their own brightness, Omnix in both, and each genre theme must compute the same under both app modes (section 6.6, Q-614) |
| "One display font per theme" contradicts Modern | Up to one; Modern bundles none and Omnix keeps the app's fonts (Q-605, Q-616) |
| Last-word matching becomes ambiguous (`space_fantasy`, `historical_fantasy`) | Whole aliases only, compounds listed, no alias under two themes, conflicting compounds tested (section 6.4, Q-615) |
| One authoritative kit catalog | A typed `RpgThemeKit` manifest per theme in `rpgTableThemes.ts`, paths from `import.meta.glob`, checked both ways against the kit folder (section 6.5) |
| Migration must class typography, states and motion too | Five classes: appearance with its control states, typography, structure, responsive behaviour, motion; a mixed rule is split (section 6.3, Q-600) |
| Rapid outcomes could overwrite one live region | Outcomes keyed by submission and kind, appended as separate nodes in order, pruned after a few seconds (section 7.2, Q-617) |
| Each theme needs its own material and shape, not a recoloured Fantasy frame | Each theme's shape language written down, and checked in the owner's review of its kit (section 6.5) |

The review's seven new questions are Q-611 to Q-617, as it numbered them.

## 12. As built (2026-12-18)

Built on one branch rather than one per step. Where the build differs from the text above, the build is right:

**Layout (section 5)**
- The panel column opens on the World view, so the docked layout starts with all four areas in use.
- The list of panels is `rpgPlayPanelList.ts`, with the ids `pack`, `character`, `journal`, `world`, `game-master`,
  `voices` and `settings`.
- When the screen becomes too narrow to dock, the open panel closes instead of turning into a sheet over the story, and
  it is back when there is room again.
- Escape closes a sheet from anywhere, but folds a docked panel only for a press inside it. The focus returns to what
  opened the panel, or to the panel's own button, and only when it was inside the panel.
- The story column is a container too (`rpg-story`). At 36rem or narrower, docked or on a phone, the command field has a
  row of its own and a fight's moves stand above its board, so both keep the column's width. A fight keeps at least
  10rem of height; a window too short for that scrolls the story's card.
- A phone's header leaves out its Game Master button: the bar under the story has that panel.
- The column widths are `minmax()` tracks measured in the workspace's own width (`cqw`), not the window's `vw`, so
  the app's sidebar is counted in them too. Panels lay themselves out by the container `rpg-panel`: the pack's
  detail, the hotbar and the journal go to one column when docked.

**Motion (section 2)**
- The router gets no default transition at all where typed transitions are missing: TanStack Router falls back to an
  untyped crossfade there, which would reach every module. The first load is not crossfaded. The crossfade lasts one
  `--motion-quick`, not `--motion-scene`: the page takes no press while a view transition runs.
- Mantine's loader and transitions stop inside the motion scope under either reduced-motion signal.
- `<Reveal>` carries the first-use notice. `rpgTransition` was not written: the RPG uses no animated Mantine component.
- The announcer says one text a turn, once none of it is still being written: the dice, the story, what people said,
  what changed, the notices. It also says that a roll is waiting, and it tells the turns that come by the campaign's
  read (a map journey, a pack action).
- A turn that got no answer (the connection lost, or the gateway failing) is not called "Not taken": it may have been
  saved. The log says "No answer" and that it is not known, and the campaign is read again for a minute; a turn found
  there takes the line's place, and is read again until its story is written.
- A campaign is kept at its story's end for a second after it loads, until the player scrolls: older lines take their
  real height only then, which left one opening in four elsewhere.
- A dropped narration stream is taken up again by the browser; only when it cannot be does the log say so.
- A turn that rolled dice gets its pending line as well, so its streamed story shows at once (a fault `main` has).
- The composer's "Sending your turn" box is gone: it pushed the composer down on every send. The story's own pending
  line says it, and only the long wait ("Still checking on your turn") keeps a box. A failure that stands in the log
  is not repeated under the composer.

**Table themes (section 6)**
- The RPG's stylesheets keep the app token names they always used. A generated bridge (`themes/bridge.css`, from
  `web/scripts/rpg-theme-bridge.mjs`) sets those names from the `--rpg-*` tokens under a genre theme, and a check
  fails when it is stale. The Omnix theme has no bridge, so it cannot drift from the app.
- The moved global rules live as rules in the Omnix theme's file, scoped to it, not as token values: they differ by
  app theme in ways tokens could not say.
- The app sheets' plain-element rules (`button`, `input`, `h1`…) reached into genre themes, most of all in light
  mode. A genre theme's root carries `data-own-theme`, and those rules skip it (82 selectors, checked by script).
  The attribute is neutral: any module may use it.
- Added tokens: accent text, highlight, glare, shadow, the frame's fill, ink and focus, and the mana meter.
- Corner ornaments are drawn in the frame image (a nine-slice border), not as separate files. A texture's strength is
  baked into its SVG. Only Fantasy has its own icon set; the others draw the shared one in their own ink. Only Space
  has a backdrop, and it is SVG: no painted picture was needed, so none was generated.
- Map, grid and figure drawings keep their own palettes; a theme dresses what is around them.
- In Settings the choice is its own tab, "RPG table theme", since the section's groups are tabs.

**Budgets (section 7.1)**: the shell's ceiling rose from 200,372 to 201,500 gzipped bytes (200,477 measured: the
own-theme guard). The RPG's rose from 625,487 to 645,000 (about 644,600 measured), and
to 651,000 (647,777 measured) when `main` was merged with another take, the prompt inspector and the settings presets. Kits measure 0.2 to 58.4 KB.

**Gates run**: the browser specs `rpg-play-screen` and `rpg-table-themes` (56 tests: every row of 5.1's table, the
seven panels, the separators, both reduced-motion signals, the crossfade, other modules' screens and animations
before and after the RPG, one request and one announcement a turn, the 60-entry story, and for each theme the text
contrast of every panel and tab, one look in both app modes, its own kit only, the notice once, and Windows high
contrast); the web unit suites of the RPG, design, settings and app; types; the two script checks; the table-look
Python tests. Against `main`: the Omnix theme's computed styles differ in nothing but the active tab's fill, which
the pill now draws, in eight app theme and mode pairs; the 38 visual-baseline screens of the other modules match.
On the production build no task of the play screen's runs over 50 ms, a press paints within 40 ms, and nothing
shifts when a turn arrives or a panel opens.

**Merged with `main` (2026-12-18, document version 57)**: the prompt inspector is an eighth panel that only the
operator's More menu opens; the rail and the bar keep their seven, and a theme's icon set still draws seven. The
browser specs (58 tests) now also cover choosing another telling on a phone, the Prompts panel docked and as a sheet,
and the text contrast of both in every theme.

**Already failing on `main`, left alone**: six browser specs (voice TTS, storyteller, podcast, voice cloning, an RPG
replay job, Trading's accessibility), and the repository's committed visual baselines, which no longer match `main`.

**Agent review 1 of the build (2026-12-18)**: NOT SATISFIED, six major findings, all confirmed and fixed. The press
response lifted a control once and then took its own lift for the control's transform, so it never sank or came down.
The announcer said only narrations, not a waiting roll, people's answers, notices or turns made on the map. A map
journey and a new campaign dropped the world's look until the next read. Narrowing the window put the World sheet over
the story. Escape anywhere folded the docked panel and took the focus. A lost connection was told as "not taken". The
minor findings were fixed as well: focus after a fold, lines fading in twice, a false alert after an undo, "Sending"
over text being read, the phone header, the sheet over the bar, the meters' easing and a wrong unit here. The
long-story browser test could not fail, found while fixing these, and now can.

**Agent review 2 (2026-12-18)**: NOT SATISFIED. The six fixes of review 1 hold. Two new major findings, both fixed: at
the narrow end of the docked layout the command field shrank to 26 pixels and a fight's board to 127, and the
crossfade kept the whole page from the pointer for 1.1 seconds. Minor findings, fixed: a turn saved after its answer
was lost never showed, half a narration stood as the whole, the notice lost the focus, the Settings page crossfaded,
the dice setting gave no reason under reduced motion, and a panel that did not come back after widening.

**Agent review 3, the last (2026-12-18)**: SATISFIED, no blocking or major finding. Its six minor findings were fixed
afterwards, and not reviewed again: the command field on phones, half a narration left by a gateway restart, a turn
found before its story was written, an undo or an earlier turn whose answer was lost, and a fight in a short window.
