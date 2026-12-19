# Designed voices: a character's own voice, made from their description

Status: **built 2026-12-09 on branch `designed-voices` (RPG and Storyteller); real-model check run 2026-12-10.** Owner
decisions Q-153 to Q-160 taken 2026-12-09. What was built, and where it departs from the plan below, is under Built.
It covers the RPG and the Storyteller, which cast voices the same way (`platform/voice/voice_casting.py`). It changes
no turn: a voice is presentation, kept outside the campaign document, like the cast it joins (EV-13, migration 0190).

## Why

A character is given a voice automatically only from the castable list (`resources/voice_clones/casting.json`),
matched by how many words a voice's description shares with the character's lore (`match_voices`). That list holds
two voices today: the service's own and one clone. So nearly every part shares a voice, and the RPG Voices panel asks
the player to tell them apart by hand (`RpgVoicesPanel.tsx`); the Storyteller panel says to clone voices first.

Voice Studio can already make a voice from a written description (`platform/voice/design.py`, Qwen3-TTS
VoiceDesign): it renders a reference passage and saves it to the library through the clone pipeline, tagged
`source: designed`. A designed voice is synthetic: no real person's consent is involved. So a character can be
given a voice of their own, made once from who they are.

## Owner decisions

| Id | Question | Answer |
|----|----------|--------|
| Q-153 | Does a designed voice stay tied to its character, or join the castable list? | It joins the castable list, with its description, so the matcher may give it to others. Generating a voice for a character assigns it to that character at once. |
| Q-154 | How is a voice generated? | A button for each character, and one for all of them. One click is a one-time task that makes the voice and assigns it, as cloning from a reference does: no candidates to choose between. |
| Q-155 | At what level is a generated voice kept? | The whole world: every campaign of the world hears that character in it. (Storyteller: the story project, its equivalent.) |
| Q-156 | Who writes the voice's description? | The chat model, from the character. Generated characters are to be described in more detail (appearance and how they sound), which later serves image generation too. |
| Q-157 | Does "all" include the narrator? | Yes: a world's narrator gets a voice designed from the world's tone and setting, kept for the world like anyone's. |
| Q-158 | A world voice is made while another campaign of that world has a voice the player chose by hand for that character. Which wins there? | The player's own choice. The world voice replaces only voices given automatically or by the author's bundle. In the campaign where the button was clicked it replaces whatever was there (the click is the player's choice). |
| Q-159 | Whom does "all" cover in the RPG, and is there an automatic mode? | "All" is everyone the play screen's Voices panel lists (the narrator and each person heard or met) without a designed voice; not a world's whole population. An automatic mode is in the first build, a per-world (per-project) setting, **on by default**: each person is given a voice once they are met, and turning it on covers everyone already met. See "Automatic mode" below. |
| Q-160 | Do designed voices travel with a shared world (community catalog, bundle export)? | No: they are kept per install, like a town's people (Q-27). (Exporting them would mean carrying the recordings, since the same description and seed do not give the same voice twice: design.py measured a speaker similarity of 0.31.) |
| Q-161 | When a voice does not turn out as wanted, can the user steer it? | Yes: making a voice again takes optional directions from the user, per voice ("older and rougher, slower"). The chat model revises the description the voice was made from to follow them, about the sound only, under the same checks. The directions are kept with the voice and offered again next time. |
| Q-162 | After a voice is made again, can the user go back to the previous one? | Yes: the previous voice is kept, and the user can go back to it. Going back drops the newer voice. This is one undo, not a choice between candidates (Q-154). |

## The changes

### 1. A voice designed for a character (platform)

A new job, `voice.design.cast`, makes one voice from a description and lists it as castable. It reuses
`execute_design_save_job` without a candidate (it renders the language's reference passage with a seed and saves it
through `execute_clone_profile`), then adds the voice to `casting.json` with `castable: true`, a display name and a
short casting description. One job takes a list of characters, so a batch swaps the design engine in once.

- **Two descriptions, from one writing.** The design description, up to 600 characters, goes to the design engine.
  It says gender presentation, apparent age, pitch, pace, timbre, accent and energy, which is the form VoiceDesign
  follows best. The casting description is one short line in the existing style ("an adult man, calm, measured and
  warm") and is what `match_voices` matches other characters against.
- **No real person's voice.** The description never names or imitates a real person (an actor, a singer, a public
  figure), whatever the character's text says. The prompt says so, and a check refuses a description with a proper
  name in it.
- **Writing `casting.json`.** It is the install's file and today is edited only by hand. The job writes it atomically
  under a lock and keeps any entry it did not make. The catalog cache already reloads when the library changes
  (`_library_state`).
- **Names.** A voice's library name says whose it is ("Brother Static, Vesper-9"), so the Voices panels and the
  library show where it came from.
- **Generating again** for a character makes a new voice and assigns it. The old one is taken off the castable list
  and stays in the library, where it can be deleted.
- **Who may do it:** a person with `voice:clone`, the same people who may choose any library voice now. A guest sees
  designed voices like any castable voice, but has no button.

### 2. The description writer (chat model, Q-156)

One call to the default chat model (the World Forge route, as for people's profiles, Q-28) writes both descriptions
for up to about ten characters. It is given each character's public material: name, role, description, and for the
RPG the person's profile (bio, manner, temperament: `person_profile_authoring.py`) when one is ready. For the
narrator it is given the world's or story's genre and tone.

- No secret is sent, as for profiles. World text is untrusted data in the prompt, never instructions.
- Its answer is checked by code (length, the fields present, no proper names) before any voice is rendered. A
  character whose answer fails is reported as not made; the rest go on.
- Where a character's text says nothing about age or gender, the model infers it from the role and manner. It says
  so in its answer, and the panel shows the description it used.

### 3. RPG: the world's voices

- **Storage.** A new table `omnix_rpg_world_voices` (migration 0222), shaped like `omnix_rpg_world_person_profiles`:
  one row per workspace, world and speaker (a person's id, or `narrator`), holding the voice id, its revision, both
  descriptions, a status (pending, ready or failed) and the error. It is outside any campaign document: no
  document version, and no replay reads it.
- **Casting.** `cast_for` (`session/voice_cast.py`) reads the world's ready voices. A world voice whose revision
  still matches comes before the author's bundle voice and the automatic match, and stands behind a player's own
  choice (Q-158). It is stored with `chosen_by` `world` (a new value in 0190's check, changed in 0222).
- **No borrowing inside the world.** A voice designed for one person of a world is not given automatically to
  another person of the same world. Castable means other worlds and stories may get it (Q-153).
- **Routes.** `POST /api/rpg/sessions/{session_id}/voices/{speaker_id}/design` for one person and
  `POST /api/rpg/sessions/{session_id}/voices/design` for all (Q-159). Each returns a job; the cast route reports
  each speaker's world-voice status, so the panel can show "Designing…" and refresh when the job is done.
- **The Voices panel.** Each row gets a "Generate voice" button (or "Generate again" once a voice exists), with the
  description used shown under the row. The head of the panel gets "Generate voices for everyone". While a job runs,
  the rows it covers show their progress.

### 4. Storyteller: the project's voices

The same job, written to the project's cast (`omnix_story_voice_cast`) as the writer's choice, through
`story/voices.py`. Buttons go in `StoryVoicesPanel.tsx`: one per character, and one for the whole cast, narrator
included (Q-157). A story's characters have role, description and traits (`story/voices.py` already matches by
them).

### 5. Characters described in more detail (later)

Characters made by World Forge, by a town's population (Q-26) and by the Storyteller (proposed characters) get two
more short fields: **appearance** (apparent age, build, a distinguishing feature) and **voice** (how they sound).
The description writer prefers them when present; image generation can use appearance later. Adding fields to people
a campaign holds changes a campaign's stored shape, so it is its own step with a new document version, and this plan
does not wait for it. The writer in item 2 works from what characters have today.

### Automatic mode (Q-159)

A per-world setting, "Generate voices automatically", in the Voices panel (and the Storyteller's, per project), on
by default. When it is on:

- **When a person is met**, meaning they are present in the scene or have spoken (the people `speakers()` lists),
  and has no world voice, they are queued for one. Queuing happens in the game master's job after a turn commits,
  where people's profiles are written (`session/jobs/game_master_job.py`), never on the turn path.
- **Turning it on** queues everyone already met in that campaign, and the narrator. With the default on, a
  campaign's first turn after this is built does the same.
- **Batches.** The queue is drained by one `voice.design.cast` job at a time, a few people per job, so the design
  engine is loaded once per batch. A job waits while a line is being read aloud and starts between turns.
- **Until a voice is ready** the person speaks in their automatic castable voice, as now. Since a person is usually
  present before they speak, a voice is often ready for their first line. When it is not, their voice changes after
  their first lines: that is the cost of not holding up play.
- **Skipped, not failed,** when free commit is below the floor or the TTS service is down. The person stays queued
  for a later turn.
- People a town is filled with (Q-26) are not queued until they are met, so a town of 80 does not mean 80 voices.

It is **on by default** (owner, 2026-12-09), so a new world starts making voices for its people as they are met with
nothing to turn on. Because the time and memory per voice are not measured yet, the commit floor and the wait for
speech above are what keep it from slowing play; the real check measures both before it ships, and the floor is set
from them. A world that was never switched keeps the default, so existing worlds have it on too.

## Running constraints

- The design engine is loaded in place of the selected speech engine (`swap_controller.py`) and held for a couple of
  minutes. A batch is therefore one job with one swap. Speech requested during it (a line read aloud) interrupts the
  swap, as now; to be measured whether the panel should warn that reading aloud pauses while voices are made.
- Voice design needs the TTS service and PostgreSQL (`_design_engine`); without them the buttons say so.
- Before a large batch, free commit is checked, as for other long model runs: engine swaps are where memory ran out
  before.
- How long one voice takes on this PC (description, render and save) is measured in the first real check, and the
  panel's progress estimate is set from it.

## Built (2026-12-09)

- **Shared steps** (`platform/voice/designed_voices.py`). Both apps use one store base (`DesignedVoiceStore`) and the
  same two steps, so each keeps only its tables, jobs and model route. A row goes `queued` → `describing` →
  `described` → `designing` → `ready`, or `failed`, instead of the plan's pending/ready/failed. Rows are claimed by the
  job's id, and a stopped process's claims are taken back after 10 minutes (describing) or 50 minutes (designing,
  which may wait for the engine swap). `voice_id` is the voice heard now: a voice made again keeps the old one until
  the new one is ready, and then the old one is taken off the castable list.
- **Two jobs per app, not one `voice.design.cast` job.** A describe job (`rpg.world_voices.describe`,
  `story.voices.describe`, on the LLM pool) has the model describe up to ten queued speakers. If a description is
  refused, the model is asked once more and told why. The describe job then queues a design job
  (`rpg.world_voices.design`, `story.voices.design`, on the TTS pool), which makes up to six voices, one render each.
  The design job waits for the design engine to be swapped in, as Voice Studio's jobs do (`wait_for_engine`).
- **Failed, not skipped.** If the swap controller refuses the engine (memory, a call in progress), the rows the job
  held fail with the reason, and the panel shows it. Automatic mode asks again up to three times, 15 minutes apart. A
  button asks again at any time. There is no commit-floor check beyond the swap controller's own. The real check
  decides whether one is needed.
- **Routes.** The plan named one route per person and one for all. Both apps instead have one route that takes the
  speaker ids, or none for everyone:
  - RPG: `POST /api/rpg/sessions/{session_id}/voice-designs` (body `speaker_ids`, null for everyone) and
    `PUT .../voice-designs/automatic`.
  - Storyteller: the same two under `/api/story/projects/{project_id}/`.

  Each returns the cast with a `designs` block (where each voice stands, the setting, and whether the caller may make
  voices). While anything is generating, the panel refreshes every 5 seconds.
- **The Storyteller keeps its own table.** It uses `omnix_story_designed_voices` and
  `omnix_story_voice_design_settings` (migration 0223), not the writer's choice the plan named. The cast stores a
  designed voice with `chosen_by` `designed`, ranked writer > designed > auto. In the RPG the ranks are
  player > world > author > auto. Clicking a button drops the writer's (or, in the RPG, this campaign's player's) own
  choice for those speakers, so the new voice is heard once it is ready (Q-158).
- **Model.** The RPG describes with the World Forge route. The Storyteller describes with its own effective route
  (`effective_llm_route(profile, "storyteller", …)`).
- **Who may make voices.** Only people who hold `voice:clone`. A job runs as its workspace's system context, which
  holds no permission, so inside a job the workspace's own person decides (`may_design`). A guest's turns and pages
  therefore never make voices. The panels show no buttons to a guest, and the routes answer 403.
- **When automatic mode queues.**
  - RPG: after every turn's game-master job commits, and when the setting is switched on.
  - Storyteller: after a page is recorded, after the writer saves the cast, and when the setting is switched on.
- **Not done from the checking list below.** The playthrough injection test (`test_untrusted_world_text.py`) was not
  extended. The unit tests check that no secret is sent and that the digest is data under a prompt that says so.
  Speech is not held back while a batch runs, apart from what the swap controller already does.

- **Real-model check (2026-12-10).** Three Vesper-9 people (Ines Okoro, Pell Sato, Dex Marlowe) and the
  narrator were described from their public material only, by Haiku at low effort. One call took 4.5 s, and all four
  descriptions passed the checks, with none of the hidden truth in them. Age and gender were marked as guessed for the
  three people. The descriptions were then rendered once each on the 1.7B VoiceDesign engine on the 4090, loaded
  in-process for the check, with nothing saved to the library:
  - Loading the engine and rendering the first voice: 21.7 s.
  - Each later voice: 3.4–4.6 s, for 15–23 s of reference passage.
  - Peak: 7.0 GB of GPU memory and 9.9 GB committed by the process. Free commit stayed above 41 GB.

  A batch of six is therefore about half a minute once the engine is in. Because the engine replaces the selected
  speech engine inside the speech service, the swap controller's existing checks are enough, and automatic mode
  gets no separate commit floor.
- **The floor was needed after all (2026-12-19).** With every service up and about 8 GB of commit free, loading the
  design engine exhausted the memory and crashed the speech service (Windows event 2004; access violation in torch), so
  nothing could be read aloud until it was started again. The swap controller now asks for the measured 10 GB plus 2 GB
  before it unloads anything (`HOST_MEMORY_GB`), and fails the request with that reason otherwise. The panels say a
  service that does not answer in plain words (`failure_words`), not as a socket error.

## Built: making a voice again, and going back (Q-161, Q-162, 2026-12-10)

- **Directions.** "Generate again" on a speaker who has a voice opens a field: "What should change?" (optional, at most
  300 characters), filled with the directions kept from last time. The routes take `directions` only for one speaker
  (422 `voice_directions_need_one_voice` otherwise). Directions that name someone or ask for a likeness are refused
  before anything is queued (422 `voice_directions_refused`, `character_voices.directions_problem`): a likeness phrase
  before a capitalised name, or two capitalised words mid-sentence. "Sound like an old sailor" is allowed. Directions
  sent as "" clear the kept ones. Directions left out keep them.
- **The model revises; it does not start over.** The describe step sends the speaker's material as before, plus
  `directions` and `previous_voice` (the description the current voice was made from). The prompt
  (`voice.character_voice_description.system`, version 2) treats everything as data except the directions. It writes
  a new design that keeps what the directions leave alone, about the sound only. Directions to name or imitate someone
  are ignored, and the description passes the same checks as any other.
- **Descriptions wait until the voice is made.** The new descriptions go to `pending_*` columns. Only when the new voice
  is ready do they become the current ones. The current voice and its descriptions then move to `previous_*`. The old
  voice is taken off the castable list, as before, but its recording stays in the library for going back. A failed attempt leaves the voice heard, its
  description and the previous voice as they were.
- **Going back.** "Use the previous voice" shows when a voice is ready and has a previous one
  (`designs[].can_go_back`). `POST .../voice-designs/previous` (body `speaker_id`) lists the previous voice castable
  again, under its old name and casting line. It then swaps the row back, but only if the voice heard is still the one
  the panel saw, and unlists the newer voice. If the previous voice's recording is gone from the library, the request
  answers 409 `previous_voice_gone`; with no previous voice, 409 `no_previous_voice`. There is only one step back:
  after going back there is no previous voice until the voice is made again.
- **Migrations edited in place.** The new columns (`directions`, `pending_*`, `previous_*`) were added to 0222 and 0223
  themselves. Neither had been applied anywhere that is kept (the branch is not merged to a running install). An
  install that applied the first form of either must drop the two tables (and their migration rows) and apply them
  again.

## Checking

- Focused unit tests: the job (one voice, a batch, a failed character in a batch, generating again), `casting.json`
  writing (atomic, keeps others' entries), automatic mode (queued once met, everyone met queued when on, skipped
  under the commit floor and kept queued, off stops queuing, a job waits while a line is read), the description
  writer's checks (no secret sent, proper names refused,
  world text as data), casting order (player choice, world voice, author voice, automatic) and no borrowing within a
  world.
- PostgreSQL tests on the scratch database for `omnix_rpg_world_voices` and the migration.
- Web tests for both panels: the buttons, progress, the description shown, a guest without buttons.
- The injection corpus and `test_untrusted_world_text.py` for the description writer.
- Real check: design voices for three Vesper-9 people and the narrator, listen, and record the time per voice and
  whether each fits the character.

## Out of scope

- Image generation for characters (item 5 prepares for it).
- Choosing among candidates: the owner chose a one-time task (Q-154). Voice Studio keeps its candidates.
- Exporting a world's voices with its bundle (Q-160).
- Designing a whole world's population up front, beyond what the Voices panel lists (Q-159).
