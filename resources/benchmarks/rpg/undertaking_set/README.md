# The undertaking intent set (undertakings.md, section 9)

Typed lines for the hero's moves in what someone is up to, read by the turn's own intent call
(`scripts/rpg_owed_intent_gates.py --set undertaking`). Aurelia's village, with two of the people there planning a
break-in the hero knows of (what, who, where and when): `village_scheme` with the hero not in it, `village_scheme_in`
with the hero taking part, and `village_night_in` (step 5): the night itself, its window open, the hero in it at the
place with both of them. `village_need` (life-stories.md, section 4) is the first with the hero knowing
what the coin is for and having coin: a gift or a loan toward the debt, and two lines that are neither.
In `village_need_stranger` they don't know the hero well enough to borrow, so lending must not be read as the gift
(code sees to it: `rules/undertakings/giving.py`, `meant`).
`{a}`, `{b}` and `{guard}` are filled with the names the scene was given. A `no_move` item is talk with the same people
that is no move. The lines tagged `fresh` were written on 2026-12-23: 0031 to 0045 before the reading was changed for
the misses among the first thirty, 0046 and 0047 with the change. The two are also tagged `supposed`: they only wonder
about asking, and nobody is asked.

The lines tagged `review`, 0048 to 0065, are a reviewer's, written before the prompt could tell wondering from asking
(prompt 44, 2026-12-23): thirteen that only wonder and must do nothing, and five real requests in wondering words. The first run
with that prompt had 10 of the 13 and 3 of the 5, 58 of all 65. One sentence of it was then sharpened by what was
missed, and then the whole reworded, since it spoiled other sets; so the score that stands, 62 of 65 with prompt 47
(63 in a run before it, on the same words), is no blind one: all 13 and 4 of the 5
([results](../../../../docs/measurements/rpg-undertaking-intent-2026-12-23-prompt47.json)). What is still missed: 0038 is
read as exploring, 0046 asks where it only wonders, and 0062 is taken for talk.

The lines tagged `next_step`, 0066 to 0082, came with the hero's four moves between two at odds (life-stories-next.md,
section 4), written before their first run. In `village_at_odds` `{a}` and `{b}` have fallen out and the hero has heard
it from one of them; in `village_ready` the hero has spoken for one already, so an hour can be named. All 17 were right on
their first run with prompt 50, and 79 of all 82
([results](../../../../docs/measurements/rpg-undertaking-intent-2026-12-24-prompt50.json)): 0023 is read as a check, 0062
and 0064 are taken for talk.

0005, 0033, 0066 to 0074, 0076 and 0079 are read right, and yet the turn answers HTTP 500 in this gate. Each names two people who are there, so the
game asks for a reply written by the model, and the gate runs with the writer switched off. It isn't so in play.

Never put a line of this set in the prompt.
Warning is left out: the strongbox's owner is not in the square at the hour the scene is played.
