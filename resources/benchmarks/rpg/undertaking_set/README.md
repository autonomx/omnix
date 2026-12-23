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
about asking, and nobody is asked. The change was then mended by what the first runs over all 47 still missed, so its
score of 45 is no blind one. Never put a line of this set in the prompt. Warning is left out: the strongbox's owner is not in the square at the hour the scene is played.
