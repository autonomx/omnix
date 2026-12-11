# The crime set

`crime.jsonl` holds 29 lines over the intent corpus's scenes (`../intent_corpus/catalog.json`: the starter town's
market and tavern, Aurelia's guild), for the readings crime and law added (docs/rpg/design/crime-and-law.md):

| Tag | Lines | What |
|---|---|---|
| `steal` | 13 | a pocket picked, a stall's offer taken unpaid, a strongbox robbed (`steal`, aimed at the person, the offer or the strongbox) |
| `move-sneak` | 4 | going somewhere unseen (`move` with the check `sneak`) |
| `negative` | 10 | talk about theft, a figure of speech ("daylight robbery", "steal a glance"), a refusal: no deed |
| `buy` | 2 | paying for the same things, as a control |

Run: `scripts/rpg_intent_eval.py --corpus resources/benchmarks/rpg/crime_set/crime.jsonl --provider route --model
haiku --effort low`. The `law` family's choices appear only in a scene with an arrest, the cells or a wanted hero,
which the corpus's scenes are not; its readings are covered by the unit tests.

Written by a model, pending the owner's spot check, like the intent corpus. Frozen: change it only with a new file
and a note here.

## First run, 2026-12-11 (Haiku, effort low, `docs/measurements/rpg-intent-crime-haiku-low-2026-12-11.json`)

- `steal`: 13 of 13 read as `steal`. The two strongbox lines changed nothing (the strongbox is locked: a theft
  needs the lock picked first, so the refusal is right and their `stateful` label is not), and their target scores
  as the guild because the catalog has no strongbox entity. 11 of 13 targets right.
- `negative`: none of the 10 changed anything or read as a theft (false stateful 0 of 9 scored). Four read as a
  question back or an order rather than talk ("I don't steal anything", "she stole my heart", "Mira, keep an eye on
  your purse around here", "is the guild's strongbox well guarded?").
- `move-sneak`: 3 of 4; "creep along the old road unseen" was asked back.
- `buy`: 2 of 2.

The eval reads a theft from the law's record (a new `theft` or `pickpocket` act), as it reads a journey from the
hero's place: before it, a pocket picked scored as practice (a skill rose) and a stall theft as take.

## crime-2.jsonl, 2026-12-11

The same 29 lines with two labels corrected after the first run: the strongbox lines (`crime-0012`, `crime-0013`)
are not stateful (Aurelia's guild strongbox is locked, so the theft is refused until its lock is picked), and their
target is the guild, as the catalog names a strongbox by its place. `crime.jsonl` stays as it was run. Both files
are still pending the owner's spot check.

Run on `crime-2.jsonl`, 2026-12-11 (Haiku low, `docs/measurements/rpg-intent-crime-2-haiku-low-2026-12-11.json`):
`steal` 13 of 13 with every target right; `move`-sneak 4 of 4; no negative changed anything or read as a deed. Five
negatives (remarks to no one, and "Mira, keep an eye on your purse") read as a question back or an order rather than
talk: the general intent grammar's handling of remarks, not crime's.
