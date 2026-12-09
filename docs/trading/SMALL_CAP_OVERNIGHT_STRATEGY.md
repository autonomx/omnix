# Small caps held only overnight (SCO)

Status: **for review, 2026-12-09.** Research only: nothing in Omnix places, sizes or routes an order for this
strategy. It is the best result of the December 2026 overnight research. It is supported, not proven: its
pre-registered test failed the alpha bar (see Evidence). The full research record is
[OVERNIGHT_PERSISTENCE_RESEARCH.md](OVERNIGHT_PERSISTENCE_RESEARCH.md).

## The rule

1. Split the money equally between **IWM** (Russell 2000) and **IJR** (S&P 600).
2. Every trading day, buy both in the **closing auction**: market-on-close orders, submitted by 15:50 ET.
3. Sell both in the next session's **opening auction**: market-on-open orders, submitted before 09:28 ET.
4. No leverage, no filters, no skipped nights. On early-close days, the same at the early close.

## Why it should work

Small caps have tended to lose money during trading hours and earn their return overnight. Lou, Polk & Skouras
(2019) and Cliff, Cooper & Gulen (2008) document the same split in US stocks. Large caps don't show it reliably:
SPY's overnight return was about zero in 2001-2015. The case rests on this mechanism continuing, not on proof.

## Evidence

All figures are after a cost of 2 bp per round trip.

| Period | Annual return | Volatility | Sharpe | Max drawdown | Small-cap buy-and-hold Sharpe / max drawdown |
|---|---|---|---|---|---|
| 2001-2026 | +7.4% | 13.0% | 0.62 | -33% | 0.48 / -58% |
| 2001-2015 | +6.7% | 12.4% | 0.58 | -27% | 0.45 / -58% |
| 2016-2026 | +8.5% | 13.7% | 0.66 | -33% | 0.54 / -43% |

- **Consistency:** positive in 19 of 26 years.
- **Sealed window:** positive over the 38 most recent sessions (2026-10-14..12-07), which were held back unseen. IWM
  overnight gained +4.3% against -0.3% for holding it all day; IJR +3.6% against +0.8%.
- **Edge over passive:** alpha against small-cap buy-and-hold is +4.3% a year (t 2.16) over 2001-2026, but
  only +2.9% (t 1.23) from 2006.
- **Drawdown:** a static position with the same market exposure (about a third in small caps, the rest in cash) has
  a Sharpe of 0.48 and a smaller drawdown (-23%). The lower drawdown here is mostly lower exposure, not skill.
- **The pre-registered test failed.** IWM was picked after seeing 2016-2026, so a test on never-used 2001-2015 data
  was committed first (commit 87eb9d1cbe). IWM beat its buy-and-hold on Sharpe (0.44 vs 0.41) and was up in 11 of 15
  years, but its alpha (t 1.21) missed the 1.65 bar. IJR, run alongside it, passed every criterion (alpha +6.0% a
  year, t 2.13). Combining the two was decided after that.

## Year by year

| Year | SCO | Small-cap buy-and-hold | | Year | SCO | Small-cap buy-and-hold |
|---|---|---|---|---|---|---|
| 2001 | -8.7% | +4.1% | | 2014 | +1.6% | +5.4% |
| 2002 | +10.9% | -17.3% | | 2015 | -3.3% | -3.3% |
| 2003 | +28.6% | +43.2% | | 2016 | -1.9% | +24.1% |
| 2004 | +19.8% | +20.2% | | 2017 | +11.3% | +13.9% |
| 2005 | +19.3% | +6.0% | | 2018 | +9.1% | -9.8% |
| 2006 | +4.1% | +16.7% | | 2019 | +11.9% | +24.1% |
| 2007 | +7.3% | -1.1% | | 2020 | +22.2% | +15.6% |
| 2008 | -13.9% | -32.8% | | 2021 | +30.1% | +20.5% |
| 2009 | +9.0% | +27.2% | | 2022 | -14.1% | -18.3% |
| 2010 | +12.4% | +26.8% | | 2023 | +6.2% | +16.5% |
| 2011 | -0.7% | -1.8% | | 2024 | +18.7% | +10.0% |
| 2012 | +4.3% | +16.5% | | 2025 | -3.4% | +9.3% |
| 2013 | +17.6% | +40.0% | | 2026 (to Dec 8) | +9.7% | +12.6% |

## What $10,000 would do in a year

From the 26 years above (after the 2 bp cost):

| Outcome | Return | $10,000 becomes |
|---|---|---|
| Worst year (2022) | -14.1% | $8,590 |
| Bad year (1 in 4 were this bad or worse) | -0.2% | $9,980 |
| Median year | +9.0% | $10,900 |
| Average year | +8.0% | $10,800 |
| Good year (1 in 4 were this good or better) | +16.3% | $11,630 |
| Best year (2021) | +30.1% | $13,010 |

- **During the year:** in a typical year the balance dips about 9% at some point. In 2008 it fell 32.5% from its peak.
- **Not a forecast.** A losing year comes about one year in four even if the edge is real, and one year can't tell
  skill from luck.

## Costs

- **In the evidence:** 2 bp per round trip every night, about 5% a year ($500 on $10,000).
- **Realistic at a commission-free broker:** the SEC fee on sales (about $70 a year on $10,000, from roughly
  $2.5M sold) plus a small gap between the auction price and the daily bar (measured within 0.5 bp for these
  ETFs). About $100-250 a year, so the real result may be 2-4% a year better than the tables.
- **Breakeven:** about 5-6 bp per round trip. Above that, the strategy loses its edge.

## Taxes and account

- **Tax-advantaged account only** (an IRA or similar). In a taxable account, every night's gain is short-term,
  taxed as ordinary income, wash-sale rules disallow most losses because the same ETFs are bought back daily, and
  dividends are non-qualified.
- **A margin account is needed, without using margin:** selling every morning and buying every afternoon uses
  unsettled cash, which a cash account forbids.
- **Pattern-day-trader rule:** doesn't apply, because nothing is bought and sold on the same day.
- **No leverage:** margin interest accrues exactly overnight (6-8% a year) and would eat most of the return.

## Risks

- **Regime:** the overnight edge moves with the market regime. SPY's was about zero in 2001-2015, and the
  overnight premium has already vanished in index futures at the European open (NY Fed, July 2026).
- **Weak proof:** the alpha is a few percent a year with about 10% tracking error. Confirming it would take
  decades, so a trial run checks execution, not the edge.
- **Execution:** about 500 orders a year. A missed closing or opening order leaves the money held through a
  trading day, or out of the market for a night.
- **Gap risk:** bad news lands overnight, and the position can't be cut before the open.
- **Data:** the 2001-2015 test used Yahoo daily bars. About 2% of their opens equal the prior close (stale), which
  only biases results toward zero, but early opens may not be auction prices, and 2 bp is optimistic before about
  2008.

## Optional variant: trend and volatility sizing (T2 + VOLTGT)

Hold each ETF overnight only while its close is above its own 200-day average. Size it at
min(1, 20% / its 20-day realised volatility) of its half of the account, and keep the rest in cash.

Combined, 2001-2026:

| Book | CAGR | Vol | Sharpe | Max DD |
|---|---|---|---|---|
| Every night | 7.5% | 13.0% | 0.62 | −33% |
| T2 + VOLTGT | 6.5% | 7.3% | 0.90 | −19% |

The variant improves Sharpe in both halves and for both ETFs. It also passed a one-shot holdout on MDY 1996-2000.
It gives a smoother ride, not more money. Trading only on high-volatility days makes the strategy worse.
Calendar skips (pre-holiday, February) did not survive the holdout. The full analysis is in
`SCO_NIGHT_ANALYSIS.md`.

## Stop rule (frozen 2026-12-09)

After 250 sessions of trading or paper trading, stop if:
- the net overnight return is zero or less; or
- the realised cost per round trip is above 3 bp.

## Before using real money

1. Decide whether to paper-trade it first, or in Omnix's overnight shadow. The scan in `strategy_overnight_scan.py`
   already loads the daily bars at 15:50, so a shadow arm could reuse it. Not wired: owner decision.
2. Check the broker: commission-free market-on-close and market-on-open orders for IWM and IJR, their order cutoff
   times, and fractional shares if the account is small.
3. Start small, and record each night's fills against the official closing and opening prices.

## Where the numbers come from

- Scripts and outputs (gitignored cache): `resources/cache/overnight-pit/research/ovnx/`. The 2001-2015 test is
  `sco1_holdout.py` and `sco1_holdout.txt`. The data are `yahoo_sco1.json` and `yahoo_1626.json`.
- Research record, with the pre-registrations and file hashes: [OVERNIGHT_PERSISTENCE_RESEARCH.md](OVERNIGHT_PERSISTENCE_RESEARCH.md).
- Research ledger: `resources/cache/overnight-pit/research/MOMENTUM_LEDGER.md`, row SCO-1.
