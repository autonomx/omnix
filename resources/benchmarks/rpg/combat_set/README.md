# Combat set

Twenty-six lines for what action points and ammunition ask of the intent reader (docs/rpg/design/action-points.md,
section 8, and ammunition.md, section 9): the ways of spending a turn, throwing, reloading, changing weapons, and buying
shots by the count or by the bundle, with three controls that ask rather than act. The scenes are Aurelia's grove with an
echo wolf met and the hero carrying a bow, a pistol, axes, a bomb, a potion and a dagger; the same with the pistol in
hand and empty; and Starfall Village. `scripts/rpg_owed_intent_gates.py` prepares them. Run with:

    OMNIX_DATABASE_URL=postgresql://...@127.0.0.1:16432/<disposable db> \
        python scripts/rpg_owed_intent_gates.py --set combat --model haiku --effort low --allow-database <db> \
        --output docs/measurements/<file>.json

Labels by Claude, awaiting the owner's spot check.
