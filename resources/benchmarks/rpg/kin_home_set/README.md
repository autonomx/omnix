# Kin home set

Eight lines in the starter town's tavern for the `kin` slot's `home` (docs/rpg/design/family.md, section 7): four of
the hero making a place of their own their home with no one (a `party` reading aimed at no one, `kin: home`), two
asking a person here to make a home with them, and two controls (joining the party, resting). Run with:

    OMNIX_DATABASE_URL=postgresql://...@127.0.0.1:16432/<disposable db> \
        python scripts/rpg_intent_eval.py --corpus resources/benchmarks/rpg/kin_home_set/kin_home.jsonl \
        --provider route --model haiku --effort low --output docs/measurements/<file>.json --records <file>.jsonl

The family and target are scored by the eval; that the four own-home lines ran `kin` with reason `home` and no target
is read from the records' `ran` (2026-12-17, Haiku low: 8/8, all four own-home lines `kin`/`home` with no target).
