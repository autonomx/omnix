# The word set

`word.jsonl` holds 12 lines in the starter town's tavern (`../intent_corpus/catalog.json`) for the `word` family
(docs/rpg/design/news-and-reputation.md, section 9): 8 lines that claim a deed, boast, deny, or pass word on, and 4
negatives (asking for news, asking what people say, a joke) that must not read as `word`.

The `word` choices appear only where word has reached the settlement, which the corpus's scenes don't hold, so
`scripts/rpg_word_intent_gate.py` prepares the tavern as the intent eval does and then gives it three words: a deed
of the hero's told here by name (a wolf beaten), an unnamed theft of the hero's told here (claimable), and the game
master's word about a ferry the hero heard elsewhere (to carry). A telling changes nothing the eval calls material,
so every line is labelled not stateful and scored by its reading's family; no target is scored. The script also asks
a person in the tavern what they have heard of the hero, for the narration gate on hearsay.

Written by a model, pending the owner's spot check. Frozen: change it only with a new file and a note here.

## Results

2026-12-17, Haiku low (`docs/measurements/rpg-word-intent-haiku-low-2026-12-17.json`, 108 s): family 12/12; the 8
`word` lines 8/8, each with the right telling and word (claim and the theft, boast and the wolf, deny and the wolf,
carry and the ferry); the 4 negatives all `talk` (the three labelled `ask` read as `talk`, the same family by the
eval's rule, so the exact label 9/12); none read as stateful; 5 of 12 decided without the model. Hearsay: two people
asked what they had heard of the hero; both spoke of it as talk ("about a third of it holds up"; "some of it is about
you, and that part is newer"), neither as something seen. Both stayed vague: neither named the wolf.
