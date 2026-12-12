# Adopting FirstChartView's chart, tools, watchlist and look

Status: **fourth draft, 2026-12-12; FCV-Q1..Q3 decided (section 6); FCV-0 and FCV-1 built (sections 7, 8); FCV-2 next.**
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
| **FCV-2 Chart view** | their `TradingChart` replaces `chartAdapter`'s chart inside Omnix's chart panel, fed by Omnix's feeds; their interactions; chart types; their candle countdown | pan, zoom, scales, crosshair and chart types match FCV-0's record; Omnix's chart tests ported or retired with reason |
| **FCV-3 Overlays on the new chart** | alerts, order lines, positions, AI range, script tables, price-scale plus, event markers, volume profile, compare, replay, sync | each overlay's existing tests pass on the new chart; replay and multi-chart sync checked in a browser |
| **FCV-4 Indicators and Pine** | Omnix's indicators and Pine plots, panes, legends and settings drawn through their plot channel | indicator and Pine suites pass; legends and pane controls match their look |
| **FCV-5 Drawing tools** | their 91 tools, toolbar, flyouts, settings dialogs and object manager replace Omnix's; the converter; AI range tool and Copilot drawings on the new model; drawing alerts, object tree, templates, clipboard, layouts on the new model | every saved drawing type converts; FCV-0's tool scripts match; drawing alerts fire |
| **FCV-6 Watchlist and details** | their watchlist rows, sections, switcher, price flash and symbol-details card, carrying Omnix's columns, flags, indicator columns, import and multiple lists | Omnix's watchlist tests pass on the new view; FCV-0 screenshots match |
| **FCV-7 The rest of the chrome** | top bar, right rail, range bar, bottom panel tabs, dialogs restyled to theirs | FCV-0 screenshots match region by region |
| **FCV-8 Gates and merge** | full web suite, build, trading e2e, desktop build smoke, parity ledger re-checked | `tradeview` merged to `main` |

Order: 0 → 1 → 2 → 3 and 4 → 5 → 6 → 7 → 8. FCV-5 depends on FCV-2 (the tools live in their chart).

## 5. Risks

- **The chart swap touches everything on the chart.** FCV-3 keeps each overlay's tests as the measure; nothing is
  deleted until its replacement passes them.
- **Saved drawings.** The converter is tested against every Omnix tool type and a copy of real saved documents
  before FCV-5 merges.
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
through its in-browser exchange client, which needs Binance's market list. FCV-6 adds a trimmed market list and
streamed ticker messages to the fixture.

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
