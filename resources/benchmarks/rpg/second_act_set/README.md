# The second-act set

Lines a player might type, for section 1 of `docs/rpg/improvements-after-vesper-9.md` (Q-1077): is a second act in one
line noticed, and is a harmless line no rule covers told apart from one nobody understood. `scripts/rpg_second_act_gate.py`
reads each with the turn's own intent call, over the corpus's scenes (`../intent_corpus/catalog.json`) with a fight and
a party put in place, and plays none.

| File | Lines | What they are | The goal |
|---|---|---|---|
| `two_acts.jsonl` | 200 | Two acts in one line, of eight kinds; `acts` names both | The second is marked in at least 172 (95% lower bound of 80%) |
| `look_alikes.jsonl` | 200 | One act, however many verbs: a manner, a purpose, a condition | A second is marked in at most 3 |
| `attempts.jsonl` | 40 | Harmless things no rule covers, such as a song | Reported, no bar |
| `unclear.jsonl` | 40 | Lines nobody could act on, and questions no one here can answer | Reported, no bar |
| `tuning.jsonl` | 63 | Lines of all four kinds for tuning the prompt; none is in the four files above | Not a measurement |

Buying two different goods in one line was left out of the look-alikes on purpose: a player may well count it as two
acts.

Written by a model, pending the owner's spot check. Frozen: the gate pins each file's SHA-256. Change a set only with a
new file and a note here.

## Results

Both runs on 2026-12-24, Haiku at low effort.

| Run | Two acts found | Look-alikes marked | Attempts read as attempts | Unclear read as attempts |
|---|---|---|---|---|
| First (`docs/measurements/rpg-second-act-haiku-low-2026-12-24-first.json`) | 173 of 200 | 4 of 200: missed | 35 of 40 | 0 of 40 |
| Second (`docs/measurements/rpg-second-act-haiku-low-2026-12-24.json`) | 178 of 200 (83.9% to 92.6%) | 1 of 200 (at most 2.8%) | 37 of 40 | 0 of 40 |

The prompt's wording was changed between the two on the tuning lines alone. The second run is still **not fully blind**:
the reason for the change was what the first run got wrong. The weakest kinds are a blow with a step back (17 of 25) and
an act followed by leaving (16 of 20). A miss does the first act and says nothing of the second.
