# Kin set

Nineteen lines in the starter town's tavern for the rest of the `kin` slot (docs/rpg/design/family.md, sections 6 to
8; `home` has its own set, `kin_home_set`): sixteen with the slot each should carry, three controls (talk, one a
flirt). The scene is prepared by `scripts/rpg_owed_intent_gates.py` with the hero wed to Mira (a campaign tie), so a
line has a spouse to be asked of. Five lines name a child who isn't in the scene (`absent_child`): their target is
scored as any, their slot still counts. "Will you marry me?" may be read as romance's `ask` or kin's `wed`. Run with:

    OMNIX_DATABASE_URL=postgresql://...@127.0.0.1:16432/<disposable db> \
        python scripts/rpg_owed_intent_gates.py --set kin --model haiku --effort low --allow-database <db> \
        --output docs/measurements/<file>.json

2026-12-17, Haiku low: 8/19 on intent prompt v28 with no tie in the scene; 14/19 on v29 (the hero's close kin in the
call's HERO) with the tie. Labels by Claude, awaiting the owner's spot check.
