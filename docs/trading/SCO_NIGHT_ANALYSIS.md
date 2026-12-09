# What makes a small-cap night pay: SCO night analysis (December 2026)

Research only. Nothing here places, sizes or routes an order.

The strategy under study is SCO (`SMALL_CAP_OVERNIGHT_STRATEGY.md`): hold IWM and IJR from the closing auction to
the next opening auction, every trading day. This note asks two questions:

1. Which nights earn the premium and which lose it?
2. Does any rule for choosing nights or sizing them beat holding every night?

The ideas tested include trading only when volatility is high, choosing days, trend, and the day's move.

Data: Yahoo daily bars for IWM, IJR and SPY plus ^VIX, 2001-01-02 to 2026-12-08, about 6,500 nights per ETF. Each
night is (next open + any dividend) / close − 1, less 2 bp of round-trip cost. Every result is shown in four
cells: two halves (2001-2013 and 2014-2026) × two ETFs. A pattern counts only if it holds in all four. Scripts
and outputs are in the research cache: `research/ovnx/sco_nights.py`, `sco_rules.py`, `sco_nights.txt` and
`sco_rules.txt`.

## Exploration findings (in-sample, 2001-2026)

### Volatility: high-volatility nights are where the losses are

- The top VIX quintile has 44-62% of the worst 5% of nights.
- Its average return is no higher, except IWM 2014-2026. Its night Sharpe is 0.1-0.2 in 2001-2013.
- Trading **only** when the VIX percentile is ≥ 0.6 gives the combined book a Sharpe of 0.20, against 0.62 for every night. It is the worst rule tested.
- Trading only in low volatility helps in 2001-2013 (Sharpe 1.15) but not in 2014-2026 (0.48).
- What works is scaling down rather than switching off. The 20%-target size, min(1, 20% / 20-day realised vol), raises Sharpe in both halves (0.62 → 0.75) and cuts the drawdown from −33% to −20%.

### Bad nights and good nights look alike

The worst 5% and best 5% of nights have nearly the same feature profile:

- Below the 200-day average about 55-70% of the time, against 30% for ordinary nights.
- VIX percentile about 0.7, against 0.4.
- 20-day return about −1% to −3%.

Big nights of either sign come in storms. After a worst-5% night, the chance the next night is also in the worst
5% is 12-16%, against a 5% base rate. The lag-1 correlation of the night's size is 0.2-0.3. Its sign is slightly
negative (−0.04 to −0.08): a bad night is followed more often by a good one than a bad one.

So no feature tells a bad night from a good night in advance. You can only choose whether to sit out the storm,
which removes both.

The best nights do have one mark of their own: SPY fell 0.1-0.3% that day, and the ETF often gapped down that
morning. They are reversals.

### The trend × day's-move grid is the clearest split

Mean bp per night and annualised night Sharpe, by cell:

| Cell | IWM 01-13 | IWM 14-26 | IJR 01-13 | IJR 14-26 |
|---|---|---|---|---|
| above 200d, SPY down today | +7.2 (1.90) | +5.1 (1.11) | +6.2 (1.67) | +5.0 (1.21) |
| above 200d, SPY up today | +0.9 (0.25) | +3.2 (0.84) | +3.8 (0.80) | +2.7 (0.77) |
| below 200d, SPY down today | +5.3 (0.73) | +5.1 (0.67) | +1.9 (0.25) | +2.8 (0.39) |
| below 200d, SPY up today | −4.0 (−0.57) | −1.5 (−0.21) | +1.9 (0.27) | −1.7 (−0.25) |

A small-cap night pays best in an uptrend after a down day. It pays worst in a downtrend after an up day.

### Calendar

- **Night before a market holiday:** negative in all four cells (−1.4 to −4.3 bp; about 120 nights per cell).
- **Monday night** (Monday close to Tuesday open): the best weekday in all four cells (+5.7 to +7.0 bp). The other weekdays are not stable.
- **February:** IWM had a negative February in 18 of 26 years, IJR in 16. January and August are weaker: about half their years are negative. November and December are the best months (+11 to +13 bp; IWM had only 5 negative Decembers in 26 years).
- **Last day of a quarter:** +32 to +35 bp in 2001-2013 but +6 to +7 bp in 2014-2026, with only about 52 nights per cell. The effect has faded.
- **Options-expiry Friday:** negative in 2001-2013, flat since 2014. Not stable.
- **Turn of the month:** no overnight edge.

### Other features

These keep their direction in all four cells, but they are smaller and mostly duplicate the grid above:

- Weak close (in the lower half of the day's range) is better than a strong close.
- Below-average overnight gap that morning is better (stronger in 2001-2013).
- Three or more down days in a row: +5 to +10 bp.
- Distance above the 200-day and 50-day averages.

Not stable: the ETF's own 1-day and 5-day return, volume, the change in VIX, and VIX against its 20-day average.

### A model does not beat the simple rules

A heavily shrunk ridge regression on 23 features was fit on one half and traded on the other. Its information
coefficient was +0.015, +0.070, −0.016 and +0.039. Sharpe improved in three of four tests and fell in one (IJR
0.54 → 0.41). Its largest weights changed between halves. The night's direction is close to unpredictable. What
can be predicted is the size of the swings, which is why the gains come from trend and volatility rules.

### Rule books (combined IWM+IJR 50/50, 2001-2026, in-sample)

| Rule | Avg weight | CAGR | Vol | Sharpe (halves) | Max DD |
|---|---|---|---|---|---|
| BASE every night | 1.00 | 7.5% | 13.0% | 0.62 (0.65 / 0.59) | −33% |
| T2 own close > 200d | 0.69 | 7.0% | 8.2% | 0.87 (0.92 / 0.81) | −20% |
| T2 or SPY down today | 0.85 | 8.3% | 11.0% | 0.78 (0.81 / 0.75) | −19% |
| VOLTGT min(1, 20%/rv20) | 0.91 | 7.1% | 9.8% | 0.75 (0.89 / 0.64) | −20% |
| T2 + VOLTGT | 0.67 | 6.5% | 7.3% | 0.90 (1.04 / 0.78) | −19% |
| TILT: T2, half size on SPY-up days | 0.49 | 5.7% | 6.3% | 0.92 (1.06 / 0.79) | −16% |
| NOPREHOL skip pre-holiday | 0.96 | 7.8% | 12.6% | 0.66 (0.71 / 0.62) | −32% |
| SEASON skip Jan/Feb/Aug | 0.76 | 9.7% | 11.7% | 0.85 (0.88 / 0.82) | −28% |
| T2 + NOPREHOL | 0.66 | 6.9% | 8.0% | 0.87 (0.85 / 0.89) | −16% |
| HIGHVOL VIX pct ≥ 0.6 only | 0.35 | 1.6% | 10.8% | 0.20 (0.02 / 0.38) | −33% |
| LOWVOL VIX pct < 0.6 only | 0.65 | 5.8% | 7.3% | 0.81 (1.15 / 0.48) | −23% |
| DOWNDAY only | 0.46 | 5.6% | 9.2% | 0.64 (0.73 / 0.56) | −21% |
| WEAKCLOSE only | 0.45 | 5.1% | 8.8% | 0.61 (0.70 / 0.53) | −21% |
| SCORE ≥ 2 | 0.50 | 5.9% | 8.6% | 0.71 (0.89 / 0.55) | −14% |

Only three rules raise the return as well as the Sharpe: T2-or-down-day, SEASON and NOPREHOL. The trend and volatility rules
trade return for much lower risk. These numbers are in-sample; 14 rules were tried on the same data.

## Pre-registration SCO-2 (frozen 2026-12-09, before any MDY or 1994-2000 data was fetched)

The candidate rules are checked once on data none of the above has touched: **MDY** (S&P MidCap 400), 1996-2000,
with SPY and ^VIX from 1994. Each rule's features are MDY's own.

- Evaluator `research/ovnx/sco2_holdout.py`, SHA-256
  `86bbece12ca4be65ca16a85376294db407a35f588f73eb4536da1f6c04ac4c71`. It holds the rules exactly as in `sco_rules.py`, the bar and the data gate.
- **Bar, per rule:** the rule's annualised Sharpe beats every-night MDY on the same nights.
- **Predicted to pass:** T2, T2|DOWN, VOLTGT, T2+VOLTGT, TILT, NOPREHOL, SEASON.
- **Predicted to fail:** HIGHVOL.
- **Secondary:** the mean of (above 200d & SPY down) nights is higher than the mean of (below 200d & SPY up) nights.
- **Data gate:** if more than 10% of MDY sessions open exactly at the prior close, or fewer than 1,000 nights are scorable, the test is void.
- **Power:** about 1,150 nights, so a Sharpe difference has a standard error of roughly 0.3-0.5. This checks direction; it does not prove anything. A rule that fails here is not recommended. MDY is mid caps, not small caps, and 1996-2000 was mostly a bull market.

### SCO-2 result (run once after commit bfdcc2ef04; hash verified; output `research/ovnx/sco2_holdout.txt`)

Data gate passed: MDY opened exactly at the prior close on 3.1% of sessions. There were 1,231 scorable nights,
1996-02-15 to 2000-12-29.

| Rule | Avg weight | Ann. return | Vol | Sharpe | Max DD | Verdict |
|---|---|---|---|---|---|---|
| BASE every night | 1.00 | 43.7% | 12.5% | 2.97 | −12% | |
| T2 | 0.89 | 37.1% | 10.2% | 3.14 | −10% | PASS, as predicted |
| T2 or SPY down | 0.95 | 40.9% | 11.6% | 3.02 | −10% | PASS, as predicted |
| VOLTGT | 0.92 | 40.3% | 10.3% | 3.32 | −9% | PASS, as predicted |
| T2 + VOLTGT | 0.84 | 34.6% | 9.3% | 3.24 | −9% | PASS, as predicted |
| TILT | 0.65 | 22.5% | 8.5% | 2.44 | −10% | FAIL, not as predicted |
| NOPREHOL | 0.97 | 41.1% | 12.0% | 2.93 | −14% | FAIL, not as predicted |
| SEASON | 0.77 | 31.8% | 11.3% | 2.51 | −12% | FAIL, not as predicted |
| HIGHVOL | 0.56 | 21.0% | 10.5% | 1.88 | −12% | FAIL, as predicted |

**Secondary: FAIL.** In MDY 1996-2000 the best cell was above 200d with SPY up (+19.1 bp), not above 200d with
SPY down (+8.8 bp). Only 134 nights were below the 200-day average, and they were positive.

**The baseline level is not believable as a tradable return.** Close-to-close returns match history: MDY about
18%/yr; SPY +33.5% in 1997 and −9.7% in 2000. The split between overnight and intraday does not:

- SPY made +31%/yr overnight and −11%/yr intraday. That is the known 1990s ETF pattern (Cliff, Cooper & Gulen 2008).
- MDY made +51%/yr overnight and −22%/yr intraday.
- MDY's open was the day's high on 14% of sessions, against 6% for SPY. This suggests a stale or ask-side first print on a thinly traded 1990s ETF.

That bias adds a near-constant amount to every night. It favours rules that drop volatile nights (T2, VOLTGT) and
penalises rules that drop calm ones (TILT, SEASON). So the four passes are weaker evidence than they look, and the
three unexpected failures may partly be the bias. The verdicts stand as recorded.

## Conclusions

1. **Night-to-night direction is close to unpredictable.** The good and bad big nights come from the same storms:
   high VIX, below the 200-day average, after a falling month. No feature and no model separated them reliably.
   What can be predicted is the size of the swings, because volatility clusters.
2. **Trading only when volatility is high makes the strategy worse.** That was the user's suggestion, and it fails
   in-sample (Sharpe 0.20 against 0.62) and in the holdout (1.88 against 2.97). Volatile nights carry about half of
   the worst losses without a matching gain.
3. **The improvements that survive cut risk rather than add return:**
   - T2 (hold only when the ETF is above its 200-day average).
   - VOLTGT (scale to a 20% volatility target, never above full size).
   - Both together.

   They hold in all four in-sample cells and passed the holdout. Combined 2001-2026: Sharpe 0.62 → 0.75-0.90,
   drawdown −33% → −19/−20%, CAGR 7.5% → 6.5-7.1%. Without leverage they make the ride smoother, not the account
   bigger.
4. **T2 or SPY down is the one candidate that adds return.** It sits out only trend-broken nights after an up day.
   In-sample CAGR 7.5% → 8.3%, Sharpe 0.78, drawdown −19%. It also passed the holdout's Sharpe bar. Its premise,
   that down days set up good nights, did **not** hold in MDY 1996-2000 (the secondary test). Treat the extra
   return as unconfirmed.
5. **Calendar effects are observations, not rules:**
   - The pre-holiday night and February are negative in every cell, but failed the holdout.
   - The quarter-end night faded from +33 bp to +6 bp.
   - Monday night is the best weekday in all four cells. It was not tested out of sample.
   - Day-of-week, options expiry and turn of the month have no stable effect.
   - None of these should switch the strategy off by themselves.

Recommended variant if one is used: **T2 + VOLTGT**. Hold each ETF overnight only while its close is above its
200-day average, at min(1, 20% / its 20-day realised volatility) of the allotted capital, with the rest in cash.
Expect roughly the same return with about 45% less volatility and a drawdown about 40% smaller. Do not expect more
money.
