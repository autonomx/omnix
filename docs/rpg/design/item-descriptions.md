# Item descriptions written once for the world

Status: **built, 2026-12-08, uncommitted.** Owner decision Q-129 (roadmap §7). Model gate not run.

## What it is for

Many things a world gives the hero come with no description: a world's item listed with only its type
("Mnemonic Coldcase: Type equipment"), or a starting kit's knife ("Nothing more is known of it."). The owner wants
the AI to write one, saved, so it is written only once.

## Decisions (Q-129)

- **Who writes it:** the app's default chat model, which is what the World Forge route resolves to (as a town's people
  are made, Q-28). There is no separate setting.
- **For whom:** the world. Every campaign of the world shows the same words.
- **When:** the first time the thing's card is shown, either its lore card (a link in the story) or its inventory card.
- **What it is:** presentation only. The rules and the narrator go by the item's own fields (type, effect,
  equipment). The written words are never fed back to the model as fact, and they change no turn and no replay.

## As built

- **Storage:** `omnix_rpg_world_item_descriptions` (migration 0220). It sits outside any campaign document, with one
  row per world, item id and `item_digest`. The digest hashes the thing's own details (name, type, rarity,
  description, effect), so a thing a campaign invented under an id the world also uses is described apart. A row is
  pending while the model writes, then ready, or failed. A stale claim (5 minutes) is taken again. A failure is
  retried after 15 minutes, 3 tries in all. A failure because no model was there gives its try back. Rows go with
  the world. The older `omnix_rpg_item_descriptions` (migration 0029) belongs to a removed feature and is left alone.
- **Writer:** `genesis/worlds/item_description_authoring.py`.
  - `described_item(document, item_id)` reads the row. The first time, it claims the row and writes off the request
    (a pool of two).
  - The thing must be carried by the hero, or be a world item the hero knows of; nothing hidden or secret.
  - The prompt (`rpg.worlds_item_description.system`, version 1) is shown the thing's own details, with secrets
    removed, and the world's genre. World text is untrusted data.
  - The answer is checked: one paragraph of 20 to 700 characters, with no markup.
- **Route:** `GET /api/rpg/sessions/{session_id}/items/{item_id}/description` returns `{description, pending}`.
  - It only reads the campaign, and it never runs a turn.
  - It answers `pending` while the words are being written. A campaign with no world, or no model, gets no
    description.
- **Web:** `useRpgItemDescription` asks once and then every 3 seconds while pending.
  - The inventory card (`RpgItemPanel`) and the lore card (`RpgLoreEntryPanel`) show "Writing a description…" and
    then the words.
  - A thing with its own description asks for nothing.

## Tests

- `src/tests/unit/rpg/test_item_description_authoring.py`: written once and kept; shared by the world; a carried
  kit item; none for a secret, unknown or already described thing; failures; the key; the checks.
- `src/tests/rpg/session/test_rpg_item_descriptions.py` (PostgreSQL): the claim, the key, back-off, tries, stale claims.
- Web: `RpgItemPanel.test.tsx` and `rpgLoreLinks.test.tsx`.

## Open

- **Model gate:** not run. The quality of the words, and whether the model keeps to what the digest says, have not
  been measured.
- **Narrator:** it does not see the written words, so it may describe a thing differently.
- **Author's view:** an author cannot yet see or rewrite a world's written descriptions in World Forge.
