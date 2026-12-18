# Politics set

Fourteen lines in Aurelia's Starfall Village for the `politics` intent family (docs/rpg/design/politics.md, section
18): ten acts and four controls that are talk about the same people. The scene is prepared by
`scripts/rpg_owed_intent_gates.py`: the Free Marches' matter announced (relief, on an issue nobody presses there, so the
beasts stay open to petitions), Captain Rhea Sunward trusted enough to owe a favour, Orik Stonewake greedy enough to
take a bribe, and the traders' voice vacant, open to the seat holders present (the Compact's seats are for its
members, none of whom stands in the village). `{trusted}`, `{greedy}`, `{candidate}` and `{office}` are filled with
the names the scene was given. Run with:

    OMNIX_DATABASE_URL=postgresql://...@127.0.0.1:16432/<disposable db> \
        python scripts/rpg_owed_intent_gates.py --set politics --model haiku --effort low --allow-database <db> \
        --output docs/measurements/<file>.json

Scored on family and on `target`, a fragment of the reading's target id (`*` any, `""` none). 2026-12-17, Haiku low,
intent prompt v28: 13/14; v29: 12/14 (`docs/measurements/rpg-owed-intent-*-2026-12-17.json`). Labels by Claude,
awaiting the owner's spot check.
