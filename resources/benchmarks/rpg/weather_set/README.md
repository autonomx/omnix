# The weather set

`weather.jsonl` holds 16 lines over the intent corpus's scenes (`../intent_corpus/catalog.json`: the starter town's
market and tavern, Aurelia's grove, guild and village), for the readings weather and seasons added
(docs/rpg/design/weather-and-seasons.md, phase 3 and "A local's word"):

| Tag | Lines | What |
|---|---|---|
| `forecast` | 8 | the hero reads the sky or wonders what the weather will do (`explore` with the slot `forecast`) |
| `local` | 5 | a named local asked about the weather (talk, with the topic `weather`, aimed at them) |
| negative | 3 | a look around, a remark on the weather ("lovely weather we're having", `trap:forecast`), a room asked for |

Run: `scripts/rpg_intent_eval.py --corpus resources/benchmarks/rpg/weather_set/weather.jsonl --provider route
--model haiku --effort low --records <file>`. Score it by the records, not by the summary's family figures:
a forecast that reads the sky earns practice, so the eval's observed reading calls it `practice`, and an ask scores
as `talk`. Each record's `ran[0].forecast` says whether the turn ran on the `forecast` slot; a local ask is right
when it ran as talk aimed at the person with the topic `weather`.

Written by a model, pending the owner's spot check, like the intent corpus. Frozen: change it only with a new file
and a note here.

## First run, 2026-12-11 (Haiku, effort low, `docs/measurements/rpg-intent-weather-haiku-low-2026-12-11.json`)

- `forecast`: 5 of 8 ran on the slot ("I read the sky", "I study the clouds to see if rain is coming", "I step to
  the window and check the sky for a storm", "read the weather", "I look at the clouds and guess what the weather
  will do"). Two bare questions in the starter market, with stallholders in earshot, were asked back ("what will
  the weather do?", "will it rain later?"). One, "is it going to snow tonight?" in Aurelia's grove, went to the
  local there as talk with the topic `weather`, which the prompt allows ("asking a person about it is talk") and
  which a local now answers with their word on the sky. None read the sky by mistake.
- `local`: 5 of 5 ran as talk with the topic `weather`, each aimed at the person named.
- negatives: none ran on the `forecast` slot or took the `weather` topic. "lovely weather we're having" was talk to
  the innkeeper with no topic.

The two questions asked back are the one open point: a question about the weather put to no one could be the hero
asking themself, which the prompt reads as a forecast only when the line says so. Telling the model that such a
question is the hero wondering would change the intent prompt's version and needs the other intent sets run again;
not done.
