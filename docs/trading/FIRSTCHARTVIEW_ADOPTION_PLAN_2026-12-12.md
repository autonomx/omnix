# Adopting FirstChartView's chart, tools, watchlist and look

Status: **fifth draft, 2026-12-12; FCV-Q1..Q3 decided (section 6); FCV-0 to FCV-8 done (sections 7 to 15); `tradeview` merged into `main` locally, not pushed.**
Branch: `tradeview` (at `main` 6982d52437).

## 1. The owner's direction (2026-12-12)

"The look and feel of that app with the extra functionality of Omnix." FirstChartView Community
(`F:/LLM/FirstChartView.com`, Apache-2.0) feels closer to TradingView than Omnix does. So:

- **drawing tools:** adopt all of FirstChartView's, replacing Omnix's, **keeping Omnix's AI tools** (the AI range
  tool and the drawings Copilot proposes);
- **chart view:** FirstChartView's chart and how it is interacted with (pan, zoom, scales, crosshair, drawing,
  selection, context menu) replaces Omnix's;
- **watchlist:** looks and behaves like FirstChartView's;
- **fonts and theme:** FirstChartView's (Inter Variable; its light palette), plus a dark variant in the same style
  (FCV-Q1);
- **everything else Omnix does stays:** data feeds, indicators and Pine, alerts, paper trading and order lines,
  positions, replay, strategies, screeners, research and AI panels, layouts and persistence, multi-chart sync.

## 2. What the two apps have

| | Omnix (`web/src/features/trading`) | FirstChartView |
|---|---|---|
| Chart engine | lightweight-charts 5.1, `chart/chartAdapter.ts` (2.2K lines) | lightweight-charts 5.3, `components/chart.tsx` |
| Drawing tools | 105 menu entries, **85 of them placeholders** (`available: false`); 27 tool definitions | **91 working tools** (`lib/drawing-catalog.ts`), families: trends, fibonacci, patterns, forecasting, shapes, annotations, icons |
| Drawing model | `TradingDrawing` (`drawingId`, `instrumentId`, `toolType`, `points`, `revision`, …), saved as `drawings` documents through the trading API | `Drawing` (`id`, `type`, `symbol`, `points`, `style`, …), browser storage or Supabase |
| Indicators | 34 indicator modules plus Pine (Omnix Scripts) | a few built-ins (SMA, EMA, MACD, RSI, Bollinger) and JS custom scripts, drawn through a generic plot channel (`customPlots`) |
| Theme | dark by default, light by app appearance (`TradingLightTheme.css`) | light only, tuned to TradingView pixel by pixel (`app/reference-match.css`) |
| Framework | Vite + React 19 | Next.js 16 + React 19; the chart and workspace components use no Next.js APIs |

What hangs on Omnix's chart today, and must hang on the new one: `TradingDrawingOverlay`,
`TradingChartAlertOverlay` (alerts on drawings, `DrawingAlertSync`), `TradingOrderLinesOverlay`,
`TradingPositionOverlay`, `TradingAiRangePanel`, `ScriptTablesOverlay`, `TradingPriceScalePlus`,
`TradingChartContextMenu`, event markers, the volume profile, compare symbols, replay, chart sync
(`chartSynchronization.ts`, `chartTimeSync.ts`). 24 Omnix files import `drawings/`.

## 3. Approach

FirstChartView's code is brought into Omnix as a **vendored chart module**, adapted at its edges, never forked
silently:

- `web/src/features/trading/fcv/` holds the adopted code (chart, drawing catalog, geometry, interaction, toolbar,
  watchlist, icons, CSS), with an attribution header per file and an entry in `THIRD_PARTY_NOTICES` (Apache-2.0).
- **Their props are the seam.** Their `TradingChart` takes candles, drawings, the tool and callbacks. Omnix feeds it
  from its own feeds and stores, and receives drawings back through `onDrawings`. Their own data hooks, Supabase,
  analytics, paper trading, backtests, JS strategies and the Vhatkar indicator are **not** adopted (Omnix has its
  own, or they are theirs).
- **Their `ChartHandle` gains access to the chart and its main series,** so Omnix's overlays keep projecting by
  the chart's own coordinates.
- **The chart view is adopted as behaviour, not as their component (changed in FCV-2, section 9).** Their view's
  panning, zooming, axis drags and resets are the chart library's own handling with their options; their custom
  pointer code serves drawings only. So Omnix's `chartAdapter` keeps the chart, takes their options and hands
  the pointer back to the library. Their `TradingChart` component never comes in: FCV-5 kept Omnix's drawing model
  too (section 12).
- **Omnix's indicators and Pine draw through their plot channel.** Omnix keeps computing them; their chart draws
  them as it draws its custom plots. Their built-in indicator maths isn't used.
- **One drawing model:** theirs. Omnix's `drawings` documents keep their record ids and their API; their payload
  moves to the new shape through a converter that runs on load (old shape → new shape, ids kept), so saved
  drawings and the alerts bound to them survive. The AI range tool joins their catalog as an `ai` family.

## 4. Work packages

Each in its own `fcv/<wp>` branch off `tradeview`, reviewed on its full diff, merged into `tradeview`;
`tradeview` merges to `main` when the whole set passes.

| WP | What | Done when |
|---|---|---|
| **FCV-0 Reference harness** | Playwright scripts that run the same gestures on both apps (each tool's placement, select, drag a handle, Shift, Esc, Delete, undo; wheel zoom, scale drags, double-click reset, crosshair, context menu, flyouts, keys) and record screenshots and resulting state | runs against FirstChartView and today's Omnix; the record of differences committed |
| **FCV-1 Vendor and theme** | `fcv/` module, attribution; Inter Variable; their palette and `reference-match.css` values as the trading workspace's tokens | the workspace renders in their font and palette; no visual change to non-trading pages |
| **FCV-2 Chart view** | their chart options and the library's own interactions inside `chartAdapter` (section 9; was: their `TradingChart` component, which moves to FCV-5); the legend follows the crosshair | pan, zoom, scales, crosshair and chart types match FCV-0's record; Omnix's chart tests ported or retired with reason |
| **FCV-3 Overlays on the new chart** | alerts, order lines, positions, AI range, script tables, price-scale plus, event markers, volume profile, compare, replay, sync | each overlay's existing tests pass on the new chart; replay and multi-chart sync checked in a browser |
| **FCV-4 Indicators and Pine** | Omnix's indicators and Pine plots, panes, legends and settings drawn through their plot channel | indicator and Pine suites pass; legends and pane controls match their look |
| **FCV-5 Drawing tools** | their toolbar, flyouts, placement, magnet and selected-drawing bar over Omnix's drawing model, which already had nearly all their tools (section 12; was: their tools and a converter); the six tools Omnix lacked | FCV-0's tool scripts match; saved drawings, their alerts, the object tree, templates and clipboard unchanged |
| **FCV-6 Watchlist and details** | their watchlist rows, sections, switcher, price flash and symbol-details card, carrying Omnix's columns, flags, indicator columns, import and multiple lists | Omnix's watchlist tests pass on the new view; a look test records it, dark and light (FirstChartView's own watchlist stays empty under the fixture, section 7) |
| **FCV-7 The rest of the chrome** | top bar, right rail, range bar, bottom panel tabs, dialogs restyled to theirs | FCV-0 screenshots match region by region |
| **FCV-8 Gates and merge** | full web suite, build, trading e2e, desktop build smoke, parity ledger re-checked | `tradeview` merged to `main` |

Order: 0 → 1 → 2 → 3 and 4 → 5 → 6 → 7 → 8. FCV-5 depends on FCV-2 (the tools live in their chart).

## 5. Risks

- **The chart swap touches everything on the chart.** FCV-3 keeps each overlay's tests as the measure; nothing is
  deleted until its replacement passes them.
- **Saved drawings.** Settled by FCV-5 keeping Omnix's drawing model (section 12): no converter, so saved drawings
  load unchanged.
- **Their code is dense** (long lines, few comments). It is reformatted on vendoring so reviews can read it.
- **Upstream changes.** FirstChartView is three commits old. The vendored copy records the upstream commit
  (`04928fc`); later upstream changes are pulled deliberately, never automatically.

## 6. Owner decisions (2026-12-12)

| Q | Question | Decision |
|---|---|---|
| FCV-Q1 | **Dark theme.** FirstChartView is light only; Omnix is dark by default. | **Both:** their light look exactly, and a dark variant built from the same tokens, following the app's appearance setting as today |
| FCV-Q2 | **Saved drawings.** Convert existing Omnix drawings to the new model on load (ids kept, alerts kept)? | **Yes** |
| FCV-Q3 | **Their extras.** Their JS strategy scripting, backtester, paper trading and Vhatkar indicator overlap Omnix's or are theirs. | **Left out:** Omnix keeps its own |

## 7. FCV-0: the reference harness and what it found (2026-12-12)

**Running it.** `web/tests/fcv-reference/` with its own config:

```
cd web
npx playwright test -c playwright.fcv.config.ts
```

Omnix's dev server is started by the config. FirstChartView is started from `FCV_REFERENCE_DIR` (its checkout),
or is already running at `FCV_REFERENCE_URL` (default `http://127.0.0.1:3417`). It runs on Node 22 although its
`engines` asks for 24. Both apps see one seeded fixture market (`fixture.ts`: 1,500 BTC/USDT bars per interval, the
clock fixed at 2026-12-10 12:07 UTC), FirstChartView as Binance klines, Omnix as `/api/trading/bars`. Every other
outside request FirstChartView makes is refused, and its exchange streams are silent. The output is
`web/test-results/fcv-reference/`: a folder per step with a screenshot per app, `records.json` (what each app stored
for its drawings) and `report.html` (the two side by side). 12 runs, about 1.2 minutes.

**Known gap.** FirstChartView's watchlist and quote boxes stay empty under the fixture: its live quotes come
through its in-browser exchange client's WebSocket streams, which the harness keeps silent. FCV-6 tried serving a
trimmed market list and 24-hour tickers; neither fills the watchlist without the streams, so the watchlist is
compared by layout (section 13) and Omnix's own look test holds its picture.

**Differences found** (FirstChartView first; each becomes an acceptance item of the work package named):

| Area | FirstChartView | Omnix | WP |
|---|---|---|---|
| Placing two-point drawings | two clicks **or** press-drag-release | press-drag-release only; two clicks store a drawing whose two points are the same | FCV-5 |
| A selected drawing | a floating toolbar over the chart (name, colours, settings, clone, delete) | style controls in the chart header (width, line style, lock, hide, settings) | FCV-5 |
| Default drawing colour in light | `#2962ff` | `#66d9e8` (the dark theme's cyan) | FCV-1/5 |
| Initial visible range | about the last 150 bars at the default bar spacing | every bar loaded (1,500), fitted | FCV-2 |
| Legend under the crosshair | OHLC and volume follow the crosshair | stays on the last bar | FCV-2/4 |
| Crosshair | thin dotted lines | dashed lines | FCV-2 |
| Price axis numbers | thousands separators (`48,000.00`) | none (`48000.00`) | FCV-2 |
| Time axis | 24-hour (`09:00`), the browser's time zone | 12-hour (`12:00 PM`), the exchange's time zone (UTC) | FCV-2 |
| Context menu on the chart | reset, copy price, paste, alert, sell limit / buy stop / add order at the price, lock cursor line, table view, object tree, chart template, remove indicators, settings | the same less the order items, plus flag symbol | FCV-2/3 (order items come from Omnix's paper ticket) |
| Chrome | one 40 px top bar (symbol, interval, chart type, indicators, alert, replay, undo/redo, layout, trade); left drawing rail; right watchlist and symbol details; range bar and bottom tabs | the Omnix app header, then a trading header (workspace name, rename, duplicate, delete, chart count), chart tabs, the chart, a right rail | FCV-7 |
| Watchlist | symbol / last / chg / chg% with a coin icon, sections, symbol-details card under it | collapsed behind the right rail by default | FCV-6 |

## 8. FCV-1: the typeface and the palette (2026-12-12)

- **`web/src/features/trading/fcv/`** holds what is adopted, with its provenance (`README.md`); FirstChartView and
  Inter are in `THIRD_PARTY_NOTICES.md`.
- **`fcv/theme.ts`** names the interface and chart tokens for light (FirstChartView's values) and dark (Omnix's own,
  in the same structure, FCV-Q1). **`fcv/theme.css`** publishes them as `--fcv-*` on the trading workspace, the
  desktop title bar and the six trading menus and dialogs rendered into `<body>` through a portal, with the Inter
  Variable typeface (`@fontsource-variable/inter`).
- **The existing styles follow:** `TradingLightTheme.css` and `TradingTerminalLook.css` take their values from
  `--fcv-*`; the chart's text, type, dotted grid, borders, dashed crosshair, pane separators and volume colours come
  from `tradingChartThemeOptions` (`chart/chartAdapter.ts`).
- **One departure:** FirstChartView's secondary text, `#737b8c`, is 4.25:1 on white; Omnix's look meets WCAG AA, so
  light uses `#6b7385` (4.76:1). `fcv/theme.test.ts` checks the contrast, that theme.css and theme.ts agree, and that
  every trading portal is themed.
- **Checks:** trading unit suite (189 files, 1,358 tests), trading typecheck, full typecheck, build; the trading look
  baselines (8) and the app's trading baselines (2) re-recorded and reviewed. The other 24 failures in
  `visual-baselines`, `trading-terminal` and `accessibility` fail the same way on the commit before this work.
- **Left for later packages:** type sizes and spacing per region (FCV-2, 6, 7); the default drawing colour (FCV-5).

## 9. FCV-2: the chart view (2026-12-12)

- **The change of approach.** FCV-0 showed that FirstChartView's view (pan, wheel zoom, axis drags, double-click
  resets, kinetic touch) is lightweight-charts' own handling with a handful of options; its own pointer code handles
  drawings only. Omnix had switched the library's handling off and rebuilt it (a pan that moved time and price
  together, its own wheel and axis-drag zoom, a fit of every bar on load). FCV-2 therefore removes Omnix's rebuilt
  handling and gives the pointer back to the library with FirstChartView's options, inside `chart/chartAdapter.ts`,
  instead of swapping in their React chart now. (FCV-5 then kept Omnix's drawing model as well; section 12.)
- **Options taken** (`chartAdapter.ts`): bar spacing 7, right offset 6, minimum bar spacing 1; price scale at least
  76 px wide with an 8% bottom margin; panning by drag with the cursor tool only (off while a drawing tool or
  replay owns the pointer, `setPanEnabled`); axis drags and double-click resets on; kinetic scrolling for touch only;
  prices with thousands separators (`groupedPriceFormat`). The first view shows the latest bars at the default
  spacing (`showLatest`), not every bar fitted.
- **Kept from Omnix, on purpose:** the price scale's top margin stays 20% while the chart header floats over the
  chart's top (FirstChartView's 10% puts the newest candles under the header; FCV-7 moves the header and takes
  10%); the time axis keeps Omnix's time-zone setting (FirstChartView uses the browser's) but reads 24-hour.
- **Omnix's side of a press** (`useTradingChartPanelLifecycle.ts`) only watches: it clears selections, closes the hand
  on the press (the grabbing cursor), and after a drag, wheel step or axis double-click tells the overlays and the
  price-scale menu what moved (`viewportChanged`, `rememberIndicatorScaleRanges`, `mainPriceScaleAutoScale`). The
  chart shows its own crosshair cursor; the open-hand cursor at rest is gone.
- **The legend follows the crosshair** (`chart/useCrosshairBar.ts`, `TradingChartPanelHeader.tsx`) and rests on the
  latest bar; its change is the bar's close less its open, as FirstChartView's is.
- **Removed:** the replay wheel-zoom hook, the custom pan and axis-zoom helpers and their wheel-gesture test, the
  y-axis drag sensitivity constant, and `clickAt` (a click now reaches the chart, whose own click event serves the
  time link). The drawing overlay's wheel zoom stays until FCV-5 replaces the overlay.
- **Checks:** trading unit suite (190 files, 1,361 tests), trading and full typecheck, eslint (one existing
  long-function warning, shorter than before); trading look baselines (6 of 8 changed) re-recorded and reviewed; the
  app's trading baselines pass unchanged; `trading-terminal` fails the same three tests, at the same steps, as on
  the commit before; the FCV-0 harness (12) passes, and its first view, crosshair, pan and price-axis drag now
  match FirstChartView's.
- **Left for later packages:** the legend's price format drops trailing zeros (`52,436.7`; FCV-7); the legend's volume
  and the order items in the context menu (FCV-3/4).

## 10. FCV-3: Omnix's overlays on the new chart (2026-12-12)

- **The overlays stay on the same chart.** Since FCV-2 kept `chartAdapter`'s chart, alerts, order lines, positions,
  the AI range, script tables, the price-scale plus, event markers, the volume profile, compare symbols, replay and
  sync keep projecting through it; their tests pass unchanged.
- **Their look follows FirstChartView's:** working orders are dotted lines in its gain green (buys) and loss red
  (sells), with labels on its surface and text colours (`chart/ChartPriceHandle.css`); positions take its accent for
  the entry, gain for the target and loss for the stop (`TradingPositionOverlay.css`). FirstChartView draws no alert
  lines, so Omnix's keep their own amber.
- **The chart menu gains FirstChartView's order items:** sell or buy at the price under the menu, named a limit or a
  stop against the last price as FirstChartView names them (`contextualOrderType`), and "Add order… at the price",
  a limit on the side the price allows. Each only fills the paper ticket (`chartOrderPrefill`); the ticket, its
  confirmation and the server's risk rules place the order, as for the hotkeys. FirstChartView's "Sell 1 / Buy 1"
  drops the quantity, which Omnix's risk rule sets.
- **Browser checks** (`tests/e2e/trading-chart-view.spec.ts`): the legend follows the crosshair and rests on the
  latest bar; a drag pans; replay keeps the chart from panning; with two charts, the second follows the first's
  crosshair (its legend on the same bar) and date range.
- **Checks:** trading unit suite (191 files, 1,365 tests), trading typecheck, eslint; trading look baselines (8) pass
  unchanged.

## 11. FCV-4: indicators and Pine in FirstChartView's look (2026-12-12)

- **Their plot channel is the chart's series.** Omnix keeps computing its indicators and Pine scripts and draws them
  as series on the same chart (section 9), so FCV-4 changes how they look, not where they are drawn.
- **Colours** (`fcv/theme.ts`, `FCV_INDICATOR_COLORS`): FirstChartView's for SMA, EMA, Bollinger Bands, RSI, MACD
  and its signal, and RSI's levels; Omnix's own for the studies FirstChartView doesn't have. A colour the user set
  still wins.
- **On the chart:** an indicator line has no crosshair dot and no name tag, as in FirstChartView; the name shows
  beside its value label only when the user puts its labels on the price scale.
- **The legend** (`TradingChartPanelLegend.tsx`, `fcv/indicatorLegend.ts`): a compact row per indicator in its
  own colour, its name and inputs ("SMA 20 close"), then settings and remove; hiding and the source show while
  the row is hovered or focused. A Pine script's row shows its plot values at the crosshair, or the latest, as
  FirstChartView's script rows do. The chart's readout gains FirstChartView's "Vol", which follows the crosshair.
- **Decided under the owner's 2026-12-12 direction:** the legend starts open, as FirstChartView's does, replacing
  2026-11-24's "starts minimized to its count" (the toggle still minimizes it). Raised with the owner in the FCV-4
  report.
- **Fixed on the way:** a synced crosshair now moves the other chart's legend (the library fires no event for a
  crosshair set in code, so the adapter tells its listeners itself); a pane's controls stay below the chart header
  when the pane is alone on the chart (they were under it in full-screen RSI).
- **Checks:** trading unit suite (192 files, 1,370 tests, the indicator goldens and Pine suites among them), trading
  typecheck, eslint; `trading-terminal` now passes all 8 (its smoke and pane tests failed before FCV-4 on the
  minimized legend); chart view (3) and the trading baselines pass; trading look baselines re-recorded. The FCV-0
  harness gains an indicators step (SMA and RSI through each app's menu).

## 12. FCV-5: the drawing tools (2026-12-12)

- **Approach change: no new drawing model, no converter.** Omnix's registry already had 85 of FirstChartView's 91
  tools, with alerts, templates, the object tree, the clipboard and Copilot's drawings on them. So FCV-5 keeps Omnix's
  model and tool ids and gives them FirstChartView's arrangement and behaviour. Saved drawings load as they are, with
  their ids and alerts, which is what FCV-Q2 asked of the converter.
- **The catalogue** (`fcv/drawingCatalog.ts`): FirstChartView's seven families, its order, its section headings
  and menu names ("Trendline", "Fib retracement") over Omnix's tools. A tool's accessible name stays its registered
  label. Every registered tool is in the catalogue once, except Omnix's dot (a cursor choice) and the AI range (its
  own button); the registry test holds that.
- **The rail** (`TradingDrawingTools.tsx`): cursors, the seven families, ranges, AI range, magnet, stay in drawing
  mode, lock, hide, remove, then sync and the favourites switch at the foot. Each family button places the tool
  last used from it; its chevron opens the flyout, with search, section headings, favourite stars (up to 24,
  stored as tool ids; the older `group:label` entries are read) and arrow-key movement. Styled after their rail
  and flyouts on the FirstChartView tokens, light and dark. The old rail's light-theme and typography rules are
  removed.
- **Placement:** a two-point tool takes two clicks or a press-drag-release, as FirstChartView's does
  (`useDrawingCreation.ts`). A press that moves less than 4 px places the first point and the second click the
  other. Escape drops a half-placed drawing.
- **The magnet** (FirstChartView's weak and strong, `drawingPointer.ts`): an anchor on a bar moves to the bar's
  nearest open, high, low or close; weak only within 14 px. Kept with the other drawing settings in this browser.
- **The selected drawing's bar** (`TradingDrawingEditBar.tsx`): floats over the chart's top centre with the
  drawing's name, its text, FirstChartView's four swatches, then settings, duplicate, delete and deselect. Omnix's
  custom colour, line width, dash, lock and hide ride along. These controls left the chart header.
- **New tools:** pin, table (rows edited in settings), image (two corners; a picture up to 512 KB from a file,
  kept as a data URL), post (a card with its address), idea, and the anchored volume profile (from its bar
  through the last loaded bar). The image needed a new shape kind in both renderers; the canvas repaints when a
  picture finishes loading.
- **Remove** clears the active chart's drawings through a new command, `drawing.removeAll` (no default keys).
- **Default colour:** FirstChartView's `#2962ff` for new drawings; stored drawings keep their own.
- **Not adopted:** FirstChartView's ruler, zoom selection, hiding indicators or positions from the rail, and its
  emoji picker (Omnix's icon and emoji tools keep their settings). Each is a separate Omnix feature to build, not a
  restyle.
- **Checks:** trading unit suite (196 files, 1,395 tests), typecheck, eslint (no errors); `trading-terminal` 8 and
  chart view 4 (two-click placement and the edit bar added); trading look and visual baselines re-recorded and
  checked by eye. FCV-0's harness, 14 of 14: Omnix's two-click trend line, fib and rectangle now store two
  distinct points in `#2962ff`, as FirstChartView's do. Omnix still snaps anchors to bar times where FirstChartView
  keeps the exact pointer time.

## 13. FCV-6: the watchlist and the symbol details (2026-12-12)

- **Kept:** Omnix's watchlist model, saved lists, sections, flags and flag lists, indicator columns, sorting,
  keyboard selection, import, export and the advanced view. FCV-6 changes how the list looks and is switched.
- **The heading** (`TradingWatchlistSwitcher.tsx`): the open list's name is a button, as in FirstChartView. Its
  menu lists every watchlist with its symbol count and a check on the open one, then the flag lists, then create,
  rename and delete. It replaces the `<select>`. Add and the options menu are icon buttons (`plus`, `more`).
- **Columns:** Last, Chg and Chg% by default (`DEFAULT_WATCHLIST_COLUMNS`), as FirstChartView shows them. A saved
  column choice is kept. A caption shows its sort arrow only when the list is sorted by it, or when pointed at.
- **The price tick** (`TradingWatchlistPrice.tsx`): when the Last price moves, its cell flashes green or red for
  0.65 s, as FirstChartView's does. A first price, a missing price or a new symbol never flashes. Reduced motion
  turns it off.
- **The symbol details card** (`TradingWatchlistDetails.tsx`) sits under the list and shows the chart's symbol,
  whether or not the open list holds it:
  - the name, quote currency and venue, and the asset class and instrument type;
  - the last price, large, with the change and change % since the interval opened;
  - "Live crypto market" for crypto;
  - volume, high and low for the interval.

  The watchlist quotes the chart's symbol for it.
- **The look:** FirstChartView's sizes on the `--fcv-*` tokens, light and dark, in the overrides layer:
  - a 46 px heading, 14 px captions and rows of 31 px;
  - a red edge on the selected row;
  - green and red for gains and losses.

  In the side panel the watchlist runs edge to edge. The old light-theme and typography watchlist rules are removed.
- **Not adopted:**
  - The details card's layout, notes and settings buttons.
  - The 30-day average volume. Omnix has no such quote.
  - The "expand" button. The advanced view stays in the options menu.
- **Checks:**
  - The trading unit suite: 197 files, 1,399 tests. The watchlist tests now use the switcher, and new tests cover
    switching, default columns, the details card and the price tick.
  - Typecheck and eslint: no errors.
  - Trading browser tests: 22 pass. A new look test, "watchlist and symbol details", records dark and light.
  - The trading visual baselines were re-recorded and checked by eye.
  - FCV-0's harness: 14 of 14.

## 14. FCV-7: the chrome around the chart (2026-12-12)

- **The top bar** (`fcv/chrome.css`) is FirstChartView's: one flat 40 px bar with 14 px controls and no borders, thin
  dividers between groups, the active interval in blue, and a 4 px grey separator under it. The symbol sits in their
  grey pill without the venue line. The brand keeps its mark, and its name stays for screen readers.
- **The workspace** works like FirstChartView's layout name (`persistence/TradingWorkspaceSwitcher.tsx`). The
  workspace's name opens a menu of saved workspaces with create, rename, duplicate, open in a new window and delete.
  It replaces the select and the four buttons. The menu is `fcv/ListSwitcher.tsx`, which the watchlist heading
  (FCV-6) now uses as well.
- **The right rail is the only switch for the side panels**, as in FirstChartView. The panel's grid of ten tabs is
  gone, and each panel is a named region ("Alerts panel"). The rail gained Research, the one panel it lacked. The
  rail and the dock take FirstChartView's colours: 44 px of icon buttons, with the open panel's button tinted.
- **The chart's title line** ("BTCUSDT · 1H · BINANCE"), **the session tabs, the range bar** and **the
  paper-trading bar** use their type: 14 px and 13 px, flat buttons and the separators.
- **The legend's prices keep two decimals** (`71,190.00`, as the axis shows them; `convertedPrice`), and finer
  prices keep their precision.
- **Not done, on purpose:**
  - The chart's header still floats over the chart. Its symbol, compare and trade buttons are per chart in Omnix's
    multi-chart layouts. The price scale's top margin therefore stays 20% (section 9).
  - Dialogs keep their layout. FCV-1 already gave them FirstChartView's typeface and palette.
  - The top bar still scrolls sideways when Omnix's extra controls overflow it: chart count, grid, provider,
    workspace status, panels, export and import, shortcuts and focus. FirstChartView has none of these controls.
- **Found, not changed:** with the e2e mocks, opening the paper-trading dock fails. The mock snapshot has no
  `balances`, and `TradingTerminalDock` reads them without a guard. The real API always sends them.
- **Checks:**
  - The trading unit suite: 197 files, 1,401 tests.
  - Typecheck and eslint: no errors. The `TradingWorkspace` length ratchet went down from 607 to 600.
  - Trading browser tests: 24 pass. `trading-terminal` now switches panels from the rail, makes a workspace from
    the menu, and checks the 40 px bar.
  - The look baselines (terminal and watchlist) and the trading visual baselines were re-recorded and checked by
    eye.
  - FCV-0's harness: 14 of 14. Its first view now matches FirstChartView's region by region: the top bar, the left
    rail, the chart, the range bar and the right rail.

## 15. FCV-8: the gates and the merge (2026-12-12)

- **Fixed while gating:**
  - Vitest no longer collects FCV-0's Playwright harness. `tests/fcv-reference/**` joins `tests/e2e/**` in
    `vitest.config.ts`'s exclude.
  - FCV-3 had moved the order and position labels onto the accent colour, and their white text then broke the
    appearance contract. They now use a new token, `--fcv-on-accent` (white in both appearances, in `theme.ts`
    and `theme.css`).
  - Two parity-ledger entries still pointed at the chart header for the selected drawing's lock, hide and colour
    controls, which FCV-5 had moved to `TradingDrawingEditBar.tsx`. They now point there.
- **Gates:**
  - **Web unit suite:** 666 files and 3,823 tests; all pass except two that also fail on `main`. The appearance
    contract flags six RPG rules (`RpgQuestLog.css`, `RpgTacticalGrid.css`), whose files are unchanged on
    `main`. `RpgVoicesPanel` sees a stray live-call diagnostics request in full runs only and passes alone.
  - **Build:** `npm --prefix web run build` passes.
  - **Typecheck:** passes.
  - **Trading browser tests:** `trading-terminal`, chart view, the look tests and the trading visual baselines,
    24 in all, pass.
  - **Desktop:** typecheck, build, and 14 unit tests pass.
  - **Parity ledger:** valid. It stands at 100%, with no daily or weekly feature missing. Its pytest checks and
    the system-map test pass.
  - **FCV-0's harness:** 14 of 14.
- **Merge:** `tradeview` merged into `main` locally. Pushing waits for the owner.
- **For the owner:**
  - FCV-4 made the legend start open. This replaces the decision of 2026-11-24 that it starts minimized.
  - FCV-2 and FCV-5 kept Omnix's chart and drawing model under FirstChartView's look and behaviour, rather than
    vendoring their React chart and drawing code.
  - FCV-5 left out the ruler, zoom selection, hiding indicators and positions from the rail, and the emoji picker.

## 16. After the merge: the legend, top bar, bottom bar and rail as FirstChartView's (2026-12-12)

- **The chart's info section** (`TradingChartPanelHeader.tsx`, `TradingChartPanelLegend.tsx`, `fcv/legend.css`):
  FirstChartView's lines over the chart's top left. The coin mark and "Bitcoin / USDT · 1D · Binance" in 16px
  (`chartLegendName`, `chartLegendVenue`), the flag when the symbol is flagged, and the "Open" and "Real-time" chips
  (`marketStatusChipLabel`, `feedStatusLabel`; the full "Market open 24/7" is the chip's tooltip). The bar's OHLC follows
  in its colour, then the sell and buy boxes with the spread or the quote currency between them, then "Vol". The
  indicator rows sit right under it, with icon buttons for settings and remove. Omnix's compare and link-group buttons
  show while the title line is hovered or focused. The stream dot gave way to the feed chip.
- **The top bar** (`TradingWorkspace.tsx`, `fcv/chrome.css`): FirstChartView's controls in its order across the bar.
  Its symbol pill, the feed, add chart, the interval, chart type, indicators and replay are on the left. The layout,
  the workspace name over its save state, focus and the Trade pill are on the right. Omnix's other controls follow past
  the right edge, and the bar scrolls sideways to them: chart select, favourite, remove chart, grid, data feed, panels,
  export, import and the analysis tools. The symbol pill had lost its grey to a more specific rule; it has it again.
- **The top bar, second pass** (`fcv/TopBar.tsx`, `fcv/activeChartStream.ts`, `fcv/chrome.css`): closer to
  FirstChartView's own bar, item by item. The symbol pill ends in the candles icon in a white circle. The feed reads the
  active chart's stream ("● Live", "Polling", …) with the provider as its tooltip. The interval is one menu
  (`TradingIntervalMenu part="menu"`), and the chart type is its icon alone. Alert (`chart.addAlert`) sits before
  Replay, and undo and redo follow it. The layout is an 18 px square, with the workspace name over a short "Saved".
  On the right are quick search (the command palette), chart settings (a new `chart.settings` command), focus, PNG
  snapshot and the journal, then Trade. FirstChartView's 23 px dividers sit after the feed, interval and chart type,
  before undo and before the right group. The quick interval buttons and the chart-count select moved into the
  extras. The bar shows no scrollbar, which had cut into its 40 px: the wheel scrolls it sideways (`scrollTopBarByWheel`).
- **Market data information** (`fcv/MarketDataDrawer.tsx`, `fcv/activeChartFeed.ts`): the feed button opens
  FirstChartView's sheet for the active chart. It shows the provider and its feed type, the stream state, any
  fallback, the feed symbol, freshness, real-time scope, usage and "data as of", and the symbol's other feeds. Under
  "Historical data" it gives the loaded candles, their first and last times, and "Pull history". That plans the load
  with the chart's go-to-date plan, without scrolling, and says when the feed has nothing older. The sheet also links
  to the symbol search and to market data settings.
- **The chart's corner** (`TradingChartPanelHeader.tsx`, `fcv/legend.css`): the drawing undo and redo, PNG, copy, link,
  feed chips and focus are one row. It ends at the price scale's measured edge (`--trading-price-scale-width`, from
  `mainPriceScaleBox`); the row had covered the scale's top price. It shows while the chart is hovered or focused.
  The indicator panes' toolbars use the same edge, with icons in FirstChartView's flat controls.
- **Alerts** (`TradingAlertsPanel.tsx`, `fcv/alerts.css`): underline tabs with a quiet count, shown only when the log
  has entries; a toolbar of thin-stroke icons; flat rows with the coin mark and the trigger in words ("Once per bar
  close"), the active chart's alerts marked by an accent edge.
- **Session tabs:** the new-tab "+" sits at the bar's right edge; the hint became its tooltip.
- **The indicator legend starts minimized** to its count, at the owner's direction; the toggle opens it.
- **Fibonacci retracements need width** (`drawings/useDrawingCreation.ts`, `fibonacci.ts`): a `drag` tool may declare
  `minWidth`, and the retracement does (24 px). A drag straight up or down, or a second click in the start's column,
  leaves the drawing waiting for a point further sideways. Only its labels had shown, with its levels zero long. A
  retracement already saved in one column draws its levels 24 px wide.
- **The price scale's currency** (`fcv/legend.css`): "USDT ⌄" is a chip the scale's width at its very top, opaque, so a
  tick label under it is hidden, not overprinted. It had sat 38 px down, over the scale's top price.
- **The bottom bar** (`fcv/TradingPanelBar.tsx`): FirstChartView's "Trading panel | Paper Trading | Strategy Tester"
  under the chart. It opens or closes the paper-trading dock and opens the strategy tester. The dock's own "Paper
  Trading" label gave way to it. In dark, the selected tab uses a lighter blue (5.2:1), because FirstChartView's is 3.6:1.
- **The right rail** (`TradingSideRail.tsx`): FirstChartView's grouping and sizes. Watchlist, alerts and the object
  tree are at the top, and the rest follow after a gap. The buttons are 34 px, with 24 px icons in a thin stroke, and the
  open panel is grey. The collapse toggle moved to the foot.
- **Checks:** the trading unit suite (201 files, 1,428 tests), the orphan-CSS check, the trading typecheck and eslint
  (`TradingWorkspace` 596 of its 600 lines). The trading browser tests pass: `trading-terminal`, chart view and the
  look tests, 22 in all. The legend checks now read "Ethereum / USDT", and they open the minimized legend first. The terminal look baselines and the trading visual baselines were
  re-recorded and checked by eye. The trading accessibility check still fails only on the watchlist's column headers,
  as it did before this change.
