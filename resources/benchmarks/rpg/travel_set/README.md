# Travel set

Seventeen lines for travel modes' slots (docs/rpg/design/travel-modes.md, sections 10 to 12): `by` at the starter
town's market (the Frost Haven coach leaves there), `ride_act` with an ox cart bought, parked and broken there, and
`trip` on the coach stopped by a hold-up and stood aside from (the playthrough's scenario 24), with two controls
(questions about the coach). `scripts/rpg_owed_intent_gates.py` prepares the scenes: the cart bought by its card, the
hold-up forced as the playthrough forces it. Run with:

    OMNIX_DATABASE_URL=postgresql://...@127.0.0.1:16432/<disposable db> \
        python scripts/rpg_owed_intent_gates.py --set travel --model haiku --effort low --allow-database <db> \
        --output docs/measurements/<file>.json

`by` is matched as a word in the slot's text. 2026-12-17, Haiku low: 4/17 on v28 (the cart scenes not reached: a
typed purchase, since replaced by the card; every trip line dropped by the validator); 14/17 on v29 with the trip fix.
Of the three left, "walk" without a `by` and "drive" for the cart are what the prompt allows; "Forget the coach, I'm
done with it" read as nothing is the one miss. Labels by Claude, awaiting the owner's spot check.
