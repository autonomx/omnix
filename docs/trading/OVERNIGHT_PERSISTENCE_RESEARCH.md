# Overnight strategy research, December 2026 (OVN-X)

Research only. Nothing here places, sizes or routes an order. Earlier overnight work (OVERNIGHT 1-5, OVNREV-1;
see `resources/cache/overnight-pit/research/MOMENTUM_LEDGER.md`, gitignored) found no edge in small-cap,
mid-cap or liquid "strong close" overnight holds. This cycle asked a different question: is there any overnight
return that survives realistic costs, using news and AI where they help?

Scripts and outputs: `resources/cache/overnight-pit/research/ovnx/` (gitignored cache, Alpaca SIP daily bars
2016-01..2026-10-13 for exploration; 2026-10-14..2026-12-08 sealed). An AI sparring agent proposed and
criticised ideas with literature; every number below comes from the data.

## Verdict

<!-- VERDICT -->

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
| <!-- NEWS_CLEAN --> | | |
| <!-- EARNINGS --> | | |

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

## Where AI fits

<!-- AI -->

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
