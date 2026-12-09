# Overnight strategy research, December 2026 (OVN-X)

Research only. Nothing here places, sizes or routes an order. Earlier overnight work (OVERNIGHT 1-5, OVNREV-1;
see `resources/cache/overnight-pit/research/MOMENTUM_LEDGER.md`, gitignored) found no edge in small-cap,
mid-cap or liquid "strong close" overnight holds. This cycle asked a different question: is there any overnight
return that survives realistic costs, using news and AI where they help?

Scripts and outputs: `resources/cache/overnight-pit/research/ovnx/` (gitignored cache, Alpaca SIP daily bars
2016-01..2026-10-13 for exploration; 2026-10-14..2026-12-08 sealed). An AI sparring agent proposed and
criticised ideas with literature; every number below comes from the data.

## Verdict

**Strategy: hold small caps only overnight (SCO, below).** IWM + IJR equal weight, bought in the closing auction
and sold in the next opening auction. Profitable over 2001-2026 (+7.4% a year net, Sharpe 0.62 vs 0.48 for
small-cap buy-and-hold), positive in both decades and in the sealed window. Its edge over a beta-matched static
position is weak and its pre-registered test missed the alpha bar, so it is supported, not proven: small, 1x,
tax-advantaged, forward-tracked. Everything else is a negative result:

**No overnight alpha was confirmed.** The only overnight trade that makes money reliably is the index one (OVN-CORE):
buy SPY, QQQ and IWM equal weight in the closing auction and sell them in the next opening auction, every session,
1x, no filters. It is profitable in every period, at every execution price and in the sealed window, but it is
market exposure, not an edge: a plain ~53% buy-and-hold position in the same ETFs (the rest in cash) has the same
beta, a higher Sharpe, no turnover and lower tax. So OVN-CORE is not recommended as a strategy on its own; its
honest uses are:

- **An execution rule** for someone who holds or adds index exposure anyway: buy in the closing auction and sell
  in the opening auction when rebalancing, adding or trimming, which captures the overnight drift on the trade
  for free.
- **Small caps:** IWM held only overnight beat holding it all day (IWM's intraday session lost 6.5-8.8% a
  year): weekly alpha against IWM +4.7%/yr, but t 1.46, about 0 against SPY, and IWM was chosen after seeing
  the data. Suggestive only.

| 2016-01..2026-10-13, total return | CAGR | vol | Sharpe (rf 0) | max DD | years positive |
|---|---|---|---|---|---|
| OVN-CORE, 1 bp round trip | 9.5% | 12.5% | 0.76 | -30% | 9 of 11 |
| OVN-CORE, 2 bp round trip | 6.8% | 12.5% | 0.55 | -30% | 9 of 11 |
| SPY/QQQ/IWM buy-and-hold (EW) | 15.4% | 19.6% | 0.78 | -34% | 9 of 11 |
| IWM overnight only, 1 / 2 bp | 12.1% / 9.3% | 14.2% | 0.86 / 0.66 | -32% | 9 of 11 |
| IWM buy-and-hold | 10.3% | 22.6% | 0.46 | -41% | 8 of 11 |

- Robust: +3.2 to +6.1 bp a night per ETF before costs, whichever prices are used (official auctions, 15:59 ->
  09:30, 15:59 -> 09:31, 15:55 -> 09:35); median 5-6.5 bp, 55% of nights up, positive in every 3-year period;
  1%-trimmed and ex-2020 means barely move. It held in the sealed window (core +5.6 bp a night net).
- Not alpha: weekly regression on SPY gives alpha -0.7%/yr (t -0.2), beta 0.53. For SPY and QQQ, buy-and-hold
  has the better Sharpe. Only for IWM does overnight-only beat holding: IWM's intraday session lost 6.5-8.8% a
  year. IWM was picked after seeing that, so it is the secondary variant.
- Real cost is about 1 bp for these ETFs: crosses within 0.5 bp of the daily bars, SEC fee ~0.3 bp on sales.
- Risks beyond the numbers: 2016-2026 was mostly a bull market; the overnight premium has already vanished in
  futures at the European open (NY Fed, 2026); a missed MOC or MOO order leaves a full day held or a night
  missed; daily round trips mean short-term gains, wash sales and non-qualified dividends (tax-advantaged
  account only).

The one alpha candidate, OVN-PERSIST-1 (a basket of the stocks with the strongest recent overnight returns),
was real in 2016-2026 exploration but went the wrong way in the sealed window, and its long-only form is
cost-negative even when the effect works: **retired**. News splits, earnings nights and calendar filters showed
no tradeable edge, and the AI layer showed no tested value (below).

## What was tested (exploration, 2016-01 .. 2026-10-13)

Overnight = close of session t to the open of t+1, split-adjusted. Liquid universe: ADV20 >= $20M, price >= $5
(median 1,447 stocks a night). "Excess" = minus the equal-weight universe the same night.

| Idea | Result | Fate |
|---|---|---|
| Market overnight premium, liquid stocks EW | +3.5 bp/night; 2022 -6, 2023 +1.6, 2024 +8, 2025 +3.6 | context |
| Index ETFs close -> open (total return) | SPY +3.8 bp (t 2.8), QQQ +5.0 (t 3.1), IWM +5.9 (t 3.5); positive in 2016-18, 19-21, 22-24 and 25-26 for all three; median 5-6.5 bp, hit 55% | real, but **beta**: at 2 bp cost the EW basket's weekly alpha vs SPY is -0.7%/yr (t -0.2), beta 0.53 |
| Calendar filters on the index (turn of month, pre-holiday, after down days, Friday) | no robust cell; turn of month worse than other days since 2022 | dropped |
| Persistence of overnight returns (Lou-Polk-Skouras), full liquid universe | top decile by ON5/ON20/ON60 beats the universe by +3.8/+4.6/+3.9 bp a night (t 3.6-4.4, 9-10 of 11 years); raw only 8-9 bp, so -1..-2 bp after a 10 bp round trip | real cross-sectional effect, too small for mid-cap costs |
| Same, top 500 / 200 by liquidity (auction costs 2-5 bp) | ON20 top decile of top 500: +3.7 bp excess (t 2.7), positive 2016-19 / 20-22 / 23-26; raw 8.0 bp vs SPY 3.8 | **candidate OVN-PERSIST-1** |
| Big idiosyncratic movers (+-5% vs market), next overnight | losers 0 bp; winners +9..+16 bp mean but negative medians (skew) | dropped |
| Movers with vs without news (Chan 2003), liquid open gappers 2016-26 (103k events, cached headlines) | no-news and news behave the same; only "gap-up with news that faded >= 2% intraday" is consistently negative (-12 bp), too small to short | dropped |
| Same split on all big movers at the close, 2026-04-29..10-12 (the only window the news API still serves; 20k events, 115 sessions) | losers: no headline +19 bp mean but day-clustered t -0.1, 1-2 headlines +8; winners: -2.5 bp, medians -16 either way. 63-66% of big movers have no headline at all, so the feed's coverage is thin | dropped |
| Earnings-night premium: hold liquid stocks across an 8-K Item 2.02 release (SEC EDGAR acceptance time, after the close or before the open), 44,876 events | excess +0.6 bp (day-clustered t -0.8; after-close +5, before-open -4.5); control nights -0.4; intent-to-treat (date predicted from last year) +3.0; Johnson-So early reporters +16 / late -11 but early was -13 in 2023-26. Opening prints after earnings cost far more than 4 bp. Survivorship: CIKs from a 2024-26 map, firms delisted earlier missing | dropped |

Not tested: LLM judgement of headlines. Alpaca's news API now serves only 2026-04-29 onward, the clean
(post-model-cutoff) part of that is ~110 sessions, and the deterministic news split it would have to improve on
showed nothing. See "Where AI fits".

## The frozen rule (OVN-PERSIST-1)

Implemented as a pure module, `src/app/apps/trading/overnight_persistence.py` (tests:
`src/tests/trading/test_overnight_persistence.py`).

- Each session, take the 500 common stocks with the highest ADV20 (mean close x volume over the 20 previous
  sessions) priced >= $5 at the decision.
- Rank them by ON20: the sum of log overnight returns over the 20 overnights ending with today's open.
- Buy the top 10% (50 stocks) equal weight in the closing auction (MOC, submitted by 15:50 ET) and sell them in
  the next opening auction (MOO).
- Core sleeve (separate, reported side by side): SPY/QQQ/IWM equal weight, same timing.
- Judged cost for the stock basket: **4 bp round trip**. The auction audit (71 top-200 stock nights) found the
  closing cross equal to the daily close (median 0) but the opening cross 1.9 bp below the daily open on
  average (half of them differ by 10-60 bp either way), so 2 bp of fees/impact plus 2 bp of open shortfall.
  ETFs: 2 bp (crosses within 0.5 bp of the daily bars on 61 nights).

### Pre-registration PREREG_OVN_PERSIST1 (frozen 2026-12-09, before any sealed-window result was computed)

Frozen files (SHA-256):

| File | SHA-256 |
|---|---|
| `src/app/apps/trading/overnight_persistence.py` | `611a25255423ba716c4e1c856ecf9d0c66a2f697e8f950456cad4607a496341e` |
| `research/ovnx/evaluate_persist1.py` (cache) | `914d069ca8ed54c1149d0b60052b3e0610ff9a0c0999b509e535022fc312cf35` |
| `research/ovnx/fwd/daily_fwd.json` (sealed daily bars, fetched 2026-12-09) | `83b0efbdfac9c0cb0fff99f2d3a9c03a761d5cc9042e59e6d2e4843b8635c116` |
| `research/ovnx/fwd/splits_fwd.json` | `a3865b5a080b5f75f5db7063a6bb175320b84ddcdaff38f079f02abb29d98d22` |
| `research/ovnx/etf_exec.json` | `2d02b4fce97d366264cf865dfb43d7a3e8779f2b2f2f56a1fef7b0e3d890791b` |

Parity (exploration data, decision sessions 2025-01-02..2026-10-12, 445 nights, through the frozen module):
basket +9.3 bp/night raw, +4.0 bp over its universe, SPY +3.7; nightly s.d. of the basket ~1.5%; no missing exits.

**Sealed window** (decision sessions 2026-10-14..2026-12-07, ~38 nights; never read by any exploration script).
With a nightly s.d. near 1.5%, the standard error of the mean is ~24 bp, so this window cannot confirm a 4-7 bp
edge; it is an implementation and sign check, run once:

- S1 implementation: every night has a full basket (ceil 10% of the ranked universe) and no missing exit.
- S2 sign: basket net of 4 bp > 0 and basket minus universe > 0. Both positive: CONSISTENT. Otherwise:
  INCONSISTENT (recorded, not a failure on its own).
- Reported, not judged: net at 2 and 6 bp, minus SPY, the universe, and the core ETF sleeve at 2 bp.

**Forward test** (paper or shadow, from the first session after this freeze, same module, real or modelled
auction prints): after 250 sessions,

- F1 basket minus universe: mean > 0 with t >= 1.65;
- F2 basket net of 4 bp: mean > 0;
- F3 weekly alpha of the net basket against SPY buy-and-hold: > 0.

All three: VIABLE. Any one failing: the rule is dropped. Early stop at 120 sessions if basket minus universe has
t <= -1. The core sleeve is judged only on F2 at 2 bp (it is market exposure, not alpha).

### Sealed-window result (run once, 2026-12-09, after commit b08150e95c; hashes verified)

| Measure (38 nights, 2026-10-14..12-07) | bp/night | t | nights positive |
|---|---|---|---|
| Basket net of 4 bp (judged) | -31.8 | -1.24 | 42% |
| Basket minus its universe | -35.4 | -1.86 | 39% |
| Basket net of 4 bp minus SPY | -39.9 | -2.19 | 37% |
| Universe (top 500) raw | +7.6 | 0.42 | 47% |
| Core SPY/QQQ/IWM net of 2 bp | +5.6 | 0.28 | 50% |
| SPY raw | +8.1 | 0.46 | 53% |

- S1 implementation: PASS (50 names every night, no missing exit).
- S2 sign: **INCONSISTENT**. The high-overnight-return names lost to their own universe by 35 bp a night, a
  move about 2 standard errors against the expected +4 bp, in a volatile November (SPY overnights from -2.2% to
  +5.0%). By the pre-registration this alone is not a failure, but it is the opposite of support, and the
  long-only basket only breaks even after costs when the effect does work: OVN-PERSIST-1 is **retired**. The
  module stays as the record of what was frozen.
- Core sleeve: positive (+5.6 bp/night), in line with 2016-2026.

## SCO-1: small caps held only overnight (pre-registered 2026-12-09, before the holdout was fetched)

The one variant that beat its own buy-and-hold in 2016-2026 is IWM held only overnight (Sharpe 0.66-0.86 vs
0.46; IWM's intraday session lost 6.5-8.8% a year; weekly alpha vs IWM +4.7%/yr, t 1.46). It was picked after
seeing the data, so it gets a one-shot test on years this project has never touched: 2001-01-02..2015-12-31
(Alpaca history starts 2016; Yahoo daily bars go back to 2000). Literature context: Cliff, Cooper & Gulen
(2008) and Lou, Polk & Skouras (2019) report the overnight/intraday split for US stocks over earlier years.

- Rule: hold IWM from the closing auction to the next opening auction every session, 1x; 2 bp round trip.
  Overnight return = (open + any dividend going ex that morning) / prior close - 1.
- C1: overnight Sharpe (rf 0) > IWM buy-and-hold Sharpe over 2001-2015.
- C2: weekly alpha of the overnight returns against IWM buy-and-hold > 0 with t >= 1.65.
- C4: overnight net return positive in >= 10 of the 15 calendar years.
- PASS = C1, C2 and C4. Reported, not judged: C3 (intraday leg negative), the same tests on IJR (S&P 600,
  replication) and SPY (context), and 5-year sub-periods.
- Evaluator `research/ovnx/sco1_holdout.py`, SHA-256
  `cbbba246d04bace5011ca11ff7780f4ef0830c718e5f89dc857434e019274e04`.

### SCO-1 result (run once after commit 87eb9d1cbe; hash verified; output `research/ovnx/sco1_holdout.txt`)

| 2001-2015, net of 2 bp | Overnight CAGR | Sharpe (vs buy-and-hold) | Max DD (vs B&H) | Weekly alpha vs own B&H | Years positive | Intraday leg |
|---|---|---|---|---|---|---|
| IWM (judged) | 4.9% | 0.44 (0.41) | -31% (-59%) | +3.1%/yr, t 1.21 | 11/15 | -2.7%/yr |
| IJR (replication) | 8.4% | 0.69 (0.48) | -24% (-58%) | +6.0%/yr, t 2.13 | 12/15 | -4.5%/yr |
| SPY (context) | -0.8% | -0.02 (0.34) | -39% (-55%) | -2.2%/yr | 10/15 | +0.7%/yr |

**SCO-1 FAILS as registered**: IWM passes C1 and C4 but its alpha t (1.21) misses the 1.65 bar. The IJR
replication passes every criterion. Days with a stale open (open = prior close) are 1.9-2.3%, which only biases
toward zero.

Afterwards (not part of the registration; Yahoo bars):

| | Overnight Sharpe vs B&H | Alpha vs own B&H | Sealed 38 nights, overnight vs B&H |
|---|---|---|---|
| IWM 2016-2026-10 | 0.71 vs 0.54 | +5.0%/yr, t 1.56 | +4.3% vs -0.3% |
| IJR 2016-2026-10 | 0.58 vs 0.56 | +2.6%/yr, t 0.84 | +3.6% vs +0.8% |
| EW IWM+IJR, 2001-2026 (pooled after the fact) | 0.62 vs 0.48 (SPY B&H 0.53) | +4.3%/yr, t 2.16 (vs SPY +4.0%, t 1.94) | 19 of 26 years positive; CAGR 7.4%, vol 13.0%, max DD -33% vs -58% |

Checks asked for by the review agent (post hoc, IWM+IJR equal weight):

| | Sharpe | CAGR | Max DD | Alpha vs small-cap B&H | Breakeven cost |
|---|---|---|---|---|---|
| SCO 2001-2026 | 0.62 | 7.4% | -33% | +4.3%/yr, t 2.16 | 5.7 bp round trip |
| Beta-matched static (0.33x small caps + cash) 2001-2026 | 0.48 | 3.5% | -23% | | |
| SCO 2006-2026 (more reliable opens) | 0.50 | 6.1% | -33% | +2.9%/yr, t 1.23 | 5.1 bp |
| Beta-matched static 2006-2026 | 0.47 | 3.7% | -25% | | |

**SCO verdict.** Small caps held only overnight (IWM + IJR, closing auction -> opening auction, 1x) is the best
strategy this research found and it is profitable: +7.4% a year net over 2001-2026, positive in both decades and
in the sealed window, with real costs (~1 bp) far below its ~5 bp breakeven. Its edge over simply holding a
beta-matched slice of small caps is weak: higher Sharpe in every period, but the pre-registered test failed its
alpha bar (t 1.21), the IJR and pooled results were chosen after that, and from 2006 the alpha is t 1.23. The
smaller drawdown is mostly the lower beta, not skill. Its case rests on the mechanism (small caps' intraday
session loses, documented by Lou, Polk & Skouras), and the overnight edge moves with the regime (SPY's was ~0 in
2001-2015). A forward shadow can check execution but cannot prove a ~4%/yr alpha (that needs decades).

**Forward rule (frozen 2026-12-09):** 1x IWM + IJR equal weight, MOC -> MOO every session, tax-advantaged
account only, a small allocation. Stop if, after 250 sessions, the net overnight return is <= 0 or the realised
cost per round trip exceeds 3 bp.

## Where AI fits

- **Idea generation and critique:** an AI sparring agent ranked ideas from the literature (Cliff-Cooper-Gulen
  2008, Lou-Polk-Skouras 2019, Chan 2003, Barber et al. 2013, Bogousslavsky-Muravyev 2023, the NY Fed's
  "Disappearing Overnight Drift", 2026), set kill rules, and caught design faults (the no-news cell on open
  gappers mostly measures feed coverage; IWM was chosen after the fact; cost of the opening print; taxes).
- **Not as a headline oracle.** For liquid names, "is this headline bullish" is priced within minutes, and the
  deterministic news split it would have to improve on found nothing. Any LLM backtest before mid-2026 is also
  contaminated by the model's knowledge of what happened next. A fair LLM test needs the post-cutoff window only
  (2026-07 on), with the prompt and model frozen first and tickers anonymised.
- **Where it would add value:** plumbing, not judgement. Pulling earnings dates and before/after-close timing out
  of the tape, deduplicating stale stories, spotting offerings or index changes early.
- **Untested:** the macro-night tilt (nights before 08:30 CPI/NFP releases). It needs FRED release dates, and no
  FRED key is configured here. It would only ever be a sizing tilt on OVN-CORE, never a reason to skip a night.

## Practical notes

- Taxes: 252 short-term round trips a year; every loss is a wash sale; dividends are non-qualified. Only
  sensible in a tax-advantaged account.
- Settlement: T+1 with daily round trips needs a margin account (close -> open is not a day trade, so the PDT
  rule does not apply).
- Leverage: margin interest accrues exactly overnight (6-8%/yr), which eats most of the edge; do not lever.
- Capacity: 50 names from the 500 most liquid stocks; a $1M book is ~$20k per name against closing auctions
  of tens of millions.
- Omnix: the overnight shadow scan (`strategy_overnight_scan.py`) already loads split-adjusted daily bars for
  the whole market at 15:50, so an OVN-PERSIST-1 arm could reuse it. Not wired; that is an owner decision.
