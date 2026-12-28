# Omnix Music Studio — Plan & Roadmap

**Status:** Plan, revision 10. All five phases are built. Phases 1 to 4, the learnt styles and "make it sound like this recording" are switched on; ACE Music v1 Flash is built and can be chosen instead of ACE-Step. All of it is on `main`; the owner's listening marks of phase 0 are still to come. The model is loaded by hand (§15). Two outside reviews are worked in (§14). A Claude agent reviewed it against the code in six rounds and is satisfied; Codex wasn't used ([review record](OMNIX_MUSIC_STUDIO_ROADMAP-reviews.md)). The code was reviewed by four agents, which are satisfied. Every owner question is answered (§13). What is built and measured is in §15.
**Date:** 2026-12-25
**Route:** `/music` (web), module `music` (`src/app/platform/music`)
**First model:** ACE-Step 1.5: [paper](https://arxiv.org/abs/2602.00744), [code](https://github.com/ACE-Music/ACE-Step-1.5), [weights](https://huggingface.co/ACE-Step/Ace-Step1.5)
**Second model:** [ACE Music v1 Flash](https://github.com/ACE-Music/ACE-Music-V1-Flash), phase 5

## Summary

The Music Studio makes full songs with sung vocals on the owner's own GPU. You describe a song or write its lyrics, get two takes, keep one, and then edit it: redo a verse, change a line, make it longer, or cover it in another style. Every edit is a new version, so the earlier ones stay. Later the same studio gives the RPG its music and songs.

| Phase | Delivers |
| --- | --- |
| 0 (go/no-go) | A trial on the 4090: how songs sound, how well edits blend in, speed, and memory |
| 1 (first release) | Create, Edit and Library: songs from a description or lyrics, redo, continue, cover, versions, export |
| 2 | Music and songs in the RPG |
| 3 | Layers: separate stems, a small mixer, added instruments |
| 4 | Music for podcasts, audiobooks and Storyteller |
| 5 | A second engine, and training on the owner's own songs |

**Out of scope:** a full multitrack recording program, live jamming, notation or MIDI editing, publishing to streaming services, and imitating a named artist or singer.

## 1. Decisions made (2026-12-25)

| ID | Decision |
| --- | --- |
| D-1 | ACE-Step 1.5 is the first engine. |
| D-2 | The studio is for full songs with vocals. Instrumentals are an option, not the focus. |
| D-3 | The first release includes editing, not only creating. |
| D-4 | People can upload a recording and cover it, after confirming they have the right to use it. There is no feature for imitating a named singer. |
| D-5 | Music and songs come to the RPG later. |
| D-6 | No trial, model download or model load until the owner has restarted the PC. |

Q-M1 to Q-M12 were settled the same day, all as recommended (§13). The owner also decided that the recommended answer holds for every further question that comes up while building.

## 2. What the owner sees

### Create

There are two ways in:

- **Describe it.** One box: "a slow country song about leaving home, female voice". The chat model turns this into a style description and lyrics, which you can read and change before anything is generated.
- **Write it.** Lyrics in sections (verse, chorus, bridge), a style description, and optional tempo, key, time signature, language and length. An "Instrumental" switch replaces the lyrics.

Each request makes two takes (one to eight, as you choose; §15, 2026-12-26) from different seeds, one after the other, so you can listen to the first while the second is made. You keep one or both, or ask for two more. The first take you keep becomes the song's first version; a second one becomes another version of the same song.

The style description is sent to the engine exactly as shown. By default the engine's own planner rewrites it and can drop instruments you asked for ([#1411](https://github.com/ACE-Music/ACE-Step-1.5/issues/1411)), so Omnix turns that rewrite off and records the description the engine really used.

### Edit

The song appears as a waveform with its lyrics underneath. You can always select a part by dragging on the waveform.

Section labels are a help, not a requirement. The lyrics say which sections a song has, but not when each one starts. You can mark the times yourself. Omnix suggests them only if phase 0 shows that the engine's timing is reliable, and a suggestion looks different from a time you marked or confirmed.

```
 Leaving Home                    v4 · redo of chorus 1      [Versions ▾] [Export ▾]
 ┌───────┬───────────┬─────────▓▓▓▓▓▓▓▓▓▓▓─┬───────────┬──────────┐
 │ intro │  verse 1  │    chorus 1 (selected) │  verse 2  │ chorus 2 │
 └───────┴───────────┴─────────▓▓▓▓▓▓▓▓▓▓▓─┴───────────┴──────────┘
 ▶ 0:52 / 3:24     Selected 0:48 – 1:14
 Lyrics for this part:  [ Take me down the old mill road ...            ]
 [Redo this part]  [Continue]  [Add an intro]  [Cover]  [Trim and fade]
```

| Tool | What it does |
| --- | --- |
| Redo | Remakes the selected part, with the same or changed lyrics. A "how different" control goes from a light touch-up to a new idea. |
| Continue | Carries the song on, or adds a proper ending, with lyrics for the new part. You choose where the old song stops; Omnix proposes the place just before its final fade. |
| Add an intro | Adds time before the beginning. |
| Cover | Aims to keep the tune and structure while the style, voice or lyrics change. Works on a song from the library or an uploaded recording. The screen says: "Cover makes a new version of the recording. The arrangement and the voice may change, but the singer may still sound like the original." |
| Trim and fade | Cuts the ends and fades in or out. Runs without the model. |

**How long a part can be.** ACE-Step's authors give 3 to 90 seconds for one redo, continuation or intro. The editor takes these limits from the engine and shows them while you drag:

- *Too short:* the engine works on a wider stretch around your selection, but only what you selected is replaced. If that doesn't join well, the editor offers to widen the selection and asks first.
- *Too long:* the editor says so and lets you pick a shorter part, or use Cover for the whole song. It never cuts your selection down by itself, and the first release doesn't split it into several edits.

An edit also gives two takes. You hear each in place, a few seconds before the join to a few seconds after it, and can switch between the old and new part while it plays. Keeping a take creates a new version whose parent is the one you edited.

If Omnix doesn't know when each line is sung, you also mark which lyric lines belong to the part you selected.

### Library

- Songs, grouped into projects, with search and favourites.
- Each song's versions as a tree: what was changed, from what, and when. Any version can be played, compared, made current or edited further.
- Export as WAV, FLAC or MP3, with the option to bring it to a standard loudness. Lyrics export as text, or as timed lyrics if phase 0 shows the engine's timing is good enough.
- Delete moves a song to the trash (called the bin in the rest of this plan). "Delete forever" removes its audio from the disk and shows how much space that frees.
- The space music uses is always shown, with a warning at a size you set.
- A whole project can be saved as one backup file (audio, lyrics, versions, rights records) and restored from it.

### When something is in the way

Messages name the cause and the action: "A live call is using the GPU. Your song will start when it ends", or "Not enough memory is free: 16 GB needed, 11 GB free". A waiting song shows its place in the queue and can be cancelled. While a song is being made, a chat reply may appear as text only; the screen says when the voice is back and offers "Stop the song" (§7).

## 3. The engine

### Model set

| Part | Repository and revision | Size |
| --- | --- | --- |
| Core: text encoder, 1.7B planner, small (2B) turbo model, audio decoder | `ACE-Step/Ace-Step1.5` @ `19671f40` | 9.4 GiB |
| Large turbo model (XL) | `ACE-Step/acestep-v15-xl-turbo` @ `d4a0b288` | 18.6 GiB |
| Optional: large slow model (XL SFT), about 50 steps instead of 8 | `ACE-Step/acestep-v15-xl-sft` @ `d06de46b` | 18.6 GiB |
| Optional: base model, needed to add instruments (phase 3) | `ACE-Step/acestep-v15-base` @ `e432212f` | 4.5 GiB |

The starting set is the first two rows, about 28 GiB. Full commit IDs and file digests go into the model catalog. Weights go on drive F.

**How large XL is when running.** The files store 4.99 billion values at 4 bytes each (F32), which is 18.6 GiB. The engine runs them at 2 bytes (BF16), about 9.3 GiB on the GPU. The model card gives 18.8 GB as the running size, but the file headers and the project's own README both contradict it. The loader asks for the smaller format while reading, so the GPU should never hold the large one. Windows commit may still rise by up to the full file size during loading. Phase 0 checks both the format and the peak.

The 9.3 GiB is only the XL model's own weights. The planner (3.5 GiB) and the text encoder (1.1 GiB) bring it to about 14 GiB, before the audio decoder, the GPU driver's share and the working memory for making a song.

The 24 GB card counts as the engine's "20–24 GB" tier once Windows has taken its share. For that tier the authors recommend the XL model with the 1.7B planner, and songs up to 8 minutes. Their one published measurement on a 24 GB card is a peak of 21.3 GB, with the larger 4B planner and a 30-second song. The need for a 3-minute song with our set is therefore unknown until it is measured.

### Licence

The code is MIT. The weight repositories are tagged MIT but contain no licence file, and the authors haven't answered two requests to confirm that the weights and the generated music may be used commercially ([#1392](https://github.com/ACE-Music/ACE-Step-1.5/issues/1392), [#1406](https://github.com/ACE-Music/ACE-Step-1.5/issues/1406)). MIT itself allows commercial use. What is unconfirmed is whether the tag really covers the weights and the music made with them. The Models tool therefore says:

- "Licence tag on the repository: MIT"
- "The authors haven't confirmed that this covers the model files and the music you make. Check before you sell or publish it commercially."


### What it can do

| Need | Engine feature | Confidence |
| --- | --- | --- |
| Song from style and lyrics | `text2music`, up to 512 characters of style and 4,096 of lyrics | Core feature |
| Redo a part | `repaint` between two times | Supported; the joins must be judged by ear |
| Continue, add an intro | `repaint` past either end; the code pads the song with silence and paints it | Documented in the authors' tutorial, in pieces of 3 to 90 seconds; quality to prove in phase 0 |
| Cover | `cover` with a strength from 0 to 1 | Core feature |
| Read an upload's tempo, key and lyrics | `understand_music` | To prove in phase 0 |
| Know when each lyric line or section is sung | Lyric timestamps | To prove in phase 0; until then an engine declares that it can't |
| Add an instrument | `lego`, base model only | Doubtful: users report mostly unusable results ([#1375](https://github.com/ACE-Music/ACE-Step-1.5/issues/1375)) |
| Copy the sound of a recording | `reference_audio` | Added in phase 5 (Q-M6) |

### Known faults to design around

| Fault | What Omnix does |
| --- | --- |
| Redoing a part changes the loudness of the whole song, because the engine normalises the joined result ([#1374](https://github.com/ACE-Music/ACE-Step-1.5/issues/1374), closed for inactivity, not fixed) | Turns the engine's normalisation off for edits, and makes sure the rest of the song stays untouched (§6) |
| The planner rewrites the style description | Rewrite off, by explicit setting. Phase 0 compares the description sent with the one the model received. |
| Its web API has open faults with custom model folders and with unloading the planner ([#1407](https://github.com/ACE-Music/ACE-Step-1.5/issues/1407), [#1378](https://github.com/ACE-Music/ACE-Step-1.5/issues/1378)) | Omnix calls the Python functions from its own service instead. Phase 0 must show the planner really starting from the folder on drive F, because a failed planner can pass unnoticed. |
| A generation can't be cancelled | The engine runs in its own process, which Omnix ends (§5) |
| Turbo models need `shift=3.0`, which is not the default | Set per model in Omnix's catalog entry |

### Keeping the engine replaceable

The module talks to a `MusicEngine` port, never to ACE-Step directly. An engine declares what it can do (`create`, `redo`, `continue`, `intro`, `cover`, `add_track`, `analyze`, `timing`), its longest song, its languages, and the shortest and longest part for each kind of edit. The web shows only what the selected engine supports. Each version stores what made it: the engine, the commit of its code, the digests of its weights, the seed and the full request.

That record explains a version; it doesn't promise to recreate it. The same seed can give different sound after a driver or library change, so the stored audio is always the original.

## 4. Where it lives

Music is a **platform** module, like `image`, not an app. ADR-0016 lets other modules use a platform module through its contract, and nothing may import an app. The RPG, podcasts and Storyteller will need it.

```
Web /music ──► gateway: app.platform.music ──► PostgreSQL (songs, versions, jobs)
                       │                        asset store (audio)
                       ▼
               worker, gpu:music pool ──► music service :5601 ──► engine process (ACE-Step)
```

| Piece | Where |
| --- | --- |
| Module | `src/app/platform/music/`: `feature.py`, `contracts.py`, `declarations.py`, `service.py`, `repository.py`, `jobs.py`, `routes.py`, `engine_client.py`, `splice.py`, `lyrics.py`, `migrations/` |
| Service | `src/services/music/music_server.py`, `ace_step_engine.py`, `music.in` and its two lock files |
| Web | `web/src/features/music/` |
| Tests | `src/tests/music/`, and component tests beside the web code. GPU lock, parking and music turns are tested beside the voice swap's own tests. |

Start it with `python scripts/new_module.py music --tier platform --web`. It uses Voice Studio's contract for loudness and, in phase 3, for vocal separation.

Existing code that changes:

| Where | What |
| --- | --- |
| New `src/app/gpu/lock.py` | The GPU lock and the sign (§7), the call to `/leave`, and one way for any job to step back while music has the GPU |
| `src/services/tts/tts_server.py` | Parking; the lock around every load; asking music to leave; the `purpose` field; "speaking" and "last asked" in `/health` |
| `src/app/platform/voice/swap_controller.py`, `src/app/persistence/tts_swap.py` | Music turns; telling a call's lease from a spoken reply's; restores that can ask idle models to unload and leave waiting songs alone |
| `src/app/providers/qwen_http_gateway.py`, `src/app/providers/tts_service.py`, `src/app/platform/voice/speech_service.py` and the callers in the table in §7 | Pass `purpose` on. The gateway's client sends only a fixed list of fields today. |
| `src/services/image/`, `src/services/portrait/`, `src/services/helper_models.py`, `src/services/audio/`, `src/services/stt/` | Take the lock while loading and working; ask music to leave; report the lock in `/health`. The image service also reloads a model that music unloaded; the speech watermark can run on the CPU. |
| `src/app/platform/image/jobs.py`, `src/app/apps/dubbing/jobs.py`, `src/app/platform/voice/jobs.py` | Step back without using up an attempt while music has the GPU, instead of failing. Jobs that only speak step back only while the voice is parked or about to be. |
| `src/app/apps/audiobook/take_check.py`, `src/app/platform/voice/transcription.py` | Say that a check can go without an answer, so that it doesn't end a song |
| `src/app/apps/audiobook/render_service.py` | New chapters wait while a turn is about to park the voice or has parked it, and no longer whenever any swap record is open. Previews are claimed and put back while the voice is parked or about to be, instead of failing. Audiobooks have their own worker, so this is separate work. |
| Gateway: the live-call route, the read-aloud route (`voice/tts_pcm_websocket.py`), the RPG's and Story's speech routes | Ask music to leave when a call starts; the text-only answer |
| `src/app/jobs/models.py`, `src/app/composition/worker_runtime/pools.py` | The class `gpu:music` and its pool |
| `src/app/config/cloud.py`, `docker-compose.cloud.yml` | Music closed on the cloud |
| `src/app/runtime/feature_catalog.py` | A short list of unreleased modules, which `OMNIX_FEATURES=all` leaves out (§11) |

No device-permit class is added: the permits order work of one kind, and music has its own lock. The existing `plan_model_residency` is used only by tests and stays unused.

## 5. The music service

It follows [VOICE_MODEL_SERVICES.md](VOICE_MODEL_SERVICES.md): its own `omnix-music` environment (Python 3.11, torch 2.7.1 with CUDA 12.8), built from lock files and never inside Docker Desktop. The ACE-Step code is pinned to commit `2e59c9d0`.

- **Starts empty, and stays empty until somebody presses Load model** (since 2026-12-26, §15). The service is a small process with no model loaded. The engine runs as its child and is loaded only during a *music turn* (§7), and no turn begins before the model was loaded by hand. A service that was started again has forgotten that and waits for it anew.
- **Unloading ends the child process and everything it started.** That is the only sure way to return all GPU memory and commit to Windows. The child runs in a Windows Job Object, as the desktop supervisor does today, so nothing is left behind if the service itself crashes. The service checks that memory came back before it reports "gone".
- **Cancelling a take ends the child too.** The engine has no way to stop a run: it only reports progress. The next take therefore loads the model again; phase 0 measures how long that takes. A stop check could be patched into the engine later if the wait bothers people. Omnix ends a run that takes far longer than its length should need in the same way.
- **It says how things are at any time.** Every route except `/leave` answers at once; slow steps are read from `/health`.
- **The child has a hard limit on GPU memory,** set to the measured peak for the longest song. The longest song measured in phase 0 is the longest one everywhere: for new songs, uploads, covers and Continue. A run that needs more fails by itself instead of taking memory from others.

| Route | Purpose |
| --- | --- |
| `GET /health` | State (empty, waiting for the GPU, holding it, loading, ready, making, leaving), the turn's number, memory, current run |
| `POST /turn` | The swap controller starts a turn: take the GPU, or give it back |
| `POST /room` | Would a song of this length fit, and what would have to go |
| `POST /model` | Somebody loads the model by hand or unloads it. Loading waits for a turn; unloading answers when the memory is back. |
| `POST /model/waits` | The controller says why the wanted model isn't loaded yet |
| `POST /load` | Check memory, then load. Only inside a turn. |
| `POST /leave` | End the engine, `now` or `after_take`. Any GPU user may call it, any number of times; it answers when the engine is gone and memory is back, or at once with "after this take". |
| `POST /generate` | One take. The caller sends the take's key and the turn's number. |
| `GET /runs/{key}`, `DELETE /runs/{key}` | Progress and result; cancel |
| `PUT /runs/{key}/source`, `GET /runs/{key}/audio`, `DELETE /runs/{key}/audio` | Hand over the song an edit starts from; collect the take; say that it is stored |
| `POST /analyze` | Tempo, key and lyrics of a recording; the same rules as `/generate` |

**One take is never made twice.** The key is the request and the take number. A second `/generate` with the same key returns the run that exists, whether it is still going or finished. A finished file and its record stay on disk until the worker has collected them, for at most 24 hours. "Collected" means that the worker has stored the take and says so. A worker that crashes and starts again therefore picks up the same run: it looks the key up before it asks for a new one. A run that was ended for a call or by a restart is replaced by a new one under the same key. A run that failed is not. If the engine isn't loaded or the turn's number is old, `/generate` answers 409 and the job goes back to waiting.

Registration: launcher role `music` with `OMNIX_MUSIC_PYTHON`, `OMNIX_MUSIC_URL` and `OMNIX_MUSIC_ENABLED`, and the catalog kind `music`. The Models tool installs the weights after the licence is accepted.

## 6. Joining an edit without harming the rest

This is the part that decides whether editing feels good, so Omnix owns it (`splice.py`, no model code, fully testable).

Two ranges are kept apart: the **working range**, which the engine remakes, and the **replaced range**, which is what the owner selected. The working range may be wider. Only the replaced range ever changes.

1. The engine works in blocks of 40 ms (1,920 samples) and rounds down, so it could leave out the last bit of a selection or of the song. Omnix therefore adds silence to the source up to a whole block, widens the working range outward to whole blocks, and cuts the result back to the exact length.
2. The engine returns a song in which the working range is redone. If its output still doesn't cover the whole replaced range, the take fails.
3. Omnix measures loudness on both sides of each join and applies one gain to the new part, at most 3 dB up or down (starting value). It uses less if the new part would clip.
4. It crossfades at each join (starting value 20 ms, tuned in phase 0). **The crossfade always lies inside the replaced range**, so it never touches the rest.
5. Everything outside the replaced range is copied from the parent version **sample for sample**.

What each tool replaces:

| Tool | Joins | Replaced range | What stays the same |
| --- | --- | --- | --- |
| Redo | 2; 1 when the selection touches an end of the song | The selection, which is at least 1 second long | Everything outside it, in place |
| Continue | 1 | From the *join point* to the new end | Everything before the join point |
| Add an intro | 1 | The new part, plus the old song up to 20 ms after the join point | The rest of the song, moved by a whole number of samples |
| Cover, Create | 0 | Everything | Nothing |
| Trim and fade | 0, no engine | The faded parts | Everything between the fades |

**Continue's join point** is where the old song stops. Omnix proposes the place just before the final fade or silence, the owner can move it, and whatever came after it is dropped. It can't be later than 20 ms before the end, since the crossfade needs that much of the old song. An intro has a join point too, by default where the sound starts; silence before it is dropped. The rest of the song then moves by the length of the new part minus what was dropped.

**The test for "unchanged":** for each part that stays, the parent's samples and the new version's samples, at the shifted position, are equal as 24-bit integers.

The engine can also put the original sound back outside the edited part. Phase 0 compares three ways on the same edits:

| Way | Who joins |
| --- | --- |
| A | The engine, with its normalisation off |
| B | The engine joins, then Omnix corrects the level and crossfade |
| C | Omnix joins, as in the steps above |

C is the starting choice. A or B replaces it only if it sounds better and also passes the test for "unchanged".

All audio is kept as 48 kHz stereo, 24-bit FLAC. The engine's output is converted to that once, and an upload is converted once when it arrives. Ten edits in a row therefore don't wear the song down. Loudness of a whole song is only changed on export.

### Lyrics and times after an edit

A version stores its lyrics as lines. Each line has an ID, its section, its text, and optionally a start and end time with the source of that time (marked by hand, suggested, confirmed).

An edit has to know which lines belong to the selected part. If the lines have times, Omnix works it out: a line belongs to the selection if at least half of it lies inside. The owner sees the marked lines and can change them. If the lines have no times, the owner marks them. For Continue, these are the lines after the join point. The choice is stored with the request.

| Tool | Lyrics of the new version | Times and regions |
| --- | --- | --- |
| Redo | The marked lines are replaced by the text in the box; the others keep their IDs. If no line is marked (an instrumental part), new text goes where the owner puts it in the panel. | Kept outside the selection. Replaced lines lose their times. A region that touches the remade part becomes "suggested" again. |
| Continue | Lines after the join point are dropped, new ones added at the end | Kept before the join point; a region across it is cut there |
| Add an intro | New lines at the start | All moved with the song |
| Cover | The text in the box | None carried over: the engine may shift them |
| Trim and fade | Lines whose time was cut away are dropped. Lines without times stay, and the owner is asked to check them. | Moved and cut to the new length |

If phase 0 shows that the engine's timing is reliable, new lines get suggested times. The engine can only do this in the same run that makes the sound, because it needs data that is gone afterwards. So `/generate` returns the times with the take, and uploads get none.

Phase 0 also finds out whether a redo works better with the whole song's lyrics or only those of the selected part, and whether storing the engine's internal data from the original run improves the joins enough to be worth the space.

## 7. Memory and GPU

This machine has 24 GB of GPU memory, 31 GB of RAM and a commit limit of about 79 GB. Past model loads have frozen it, so these rules come before features.

**Music is the guest.** It gets the GPU for a *turn*, and leaves when anyone else needs it. Everything else runs beside each other exactly as before. When no song is being made, the only difference for the other services is that they open and close a small lock file.

### The rules

1. **Check before loading.** Free GPU memory, free RAM and free commit must each cover the measured need plus a margin (2 GB of GPU memory, 2 GB of RAM, 8 GB of commit; Windows may still enlarge its page file, and that growth counts as free commit). The need is the higher of two peaks: loading, and making a song of the requested length. Both are measured in phase 0, never guessed. Free memory is checked again before each take.
2. **One lock for the GPU** (next section), so nobody checks memory or loads while music does.
3. **One take at a time,** and one job for each take. New resource class `gpu:music` with worker pool `music=1`.
4. **A live call always ends music's turn.** A call uses the GPU for its voice and for understanding speech, so Omnix doesn't try to guess whether both would fit. The take goes back to the queue without using up an attempt and is made again after the call.
5. **The local chat model is never moved,** as today. If it leaves too little room, the song waits and says why.
6. **XL's commit peak.** If loading really takes the full 18.6 GB of commit, Omnix converts the weights once to the smaller format, one file at a time.

### The GPU lock

It is a lock file on the machine, held by the operating system. If a program dies, Windows releases its lock, so there is nothing to expire, renew or clean up. It can be held in two ways:

- **Alone:** by the music service, for the whole turn, from before the memory check until the engine is gone and the voice is back.
- **Together:** by everyone else, only while they load a model or work on the GPU. They never block each other, only music.

A second lock file is a **sign: "music is next"**. Music holds it while it waits for the others to finish. No new job starts its GPU work while the sign is up, so music gets in even if images keep coming. Music takes the sign down after 2 minutes at most, and tries again after 1 minute, then 2, 4, 8 and 10. A separation that runs for an hour therefore delays a song, but holds up the pictures only briefly.

Only the workers look at the sign, before a job starts its GPU work. The services look only at the lock.

Nobody waits inside a request. Whoever finds the GPU taken in this way asks music to `/leave`, and then:

- **A job** (picture, separation, timed transcription) goes back to its queue without using up an attempt, as jobs do today when they wait for a voice engine. It looks again every 10 seconds, and after 5 minutes every 20. A job with several GPU steps, such as isolating and then cleaning up a voice sample, takes the lock in the worker for all of them, so it never has to repeat a finished step.
- **A job that only speaks** (podcast, dubbing's speech, audiobook) heeds neither the sign nor the lock. It steps back in the same way, but only while the voice is parked or about to be.
- **Something a person is waiting for on the screen** goes straight to the service, so the sign doesn't stop it. If music has the lock, the person is told at once: "A song is being made. Try again when this take is done", with **Stop the song**.
- **A call** makes music leave at once, and its voice loads as soon as music is gone.

After leaving for someone, music stays away for 30 seconds, so that whoever asked gets in.

| Who | Asks music to leave | Takes the lock |
| --- | --- | --- |
| Live call (gateway, when the call starts) | `now`, without waiting for the answer | No |
| Voice engine, loading for a call, when its service starts, or when the owner picks another engine | `now` | Together, while loading; during a turn it uses the turn's lock (below) |
| Voice engine, speaking | Never | No. Whether it can speak beside music is what phase 0 measures. |
| Voice engine that is parked, asked for a reply or a job | `after_take` | No |
| Image service | `after_take` | Together, while loading and painting |
| Portrait service | `after_take` for a preview. In a call, music has already been told to leave. | Together, while loading and streaming |
| Speech-recognition helpers, separation | `after_take`, except for a check that can go without an answer, such as the one for badly read takes. The request says so. | Together, while loading and working |
| Watermark for speech | Never | No: it runs on the CPU while music has the lock |
| Main speech recognition | Never | No. It stays loaded, and the margin covers its working memory. |
| LM Studio | Can't | It is outside Omnix. The margin and the check before each take cover it. |

Songs and pictures are therefore never made at the same time in the first release.

**Everyone has to take part.** Each GPU service says in `/health` which lock file it uses. Music starts no turn while a running service reports none, or a different one, and names the service to restart. This catches a service that still runs older code. It also means that music isn't available beside model services in Docker containers, which can't share a Windows lock file. The lock is always on; `OMNIX_MUSIC_ENABLED` only decides whether the music service is started.

The lock files that Omnix has today can only be held alone. "Together" needs the Windows call `LockFileEx`, so this is a new small helper.

### A music turn

The voice module's swap controller already lends the GPU to a second voice engine and brings the first one back, with one record in PostgreSQL, a lease, a turn number (fence) and recovery after a crash. Music becomes one more thing it can lend the GPU to. No second scheduler is added.

1. The owner loads the music model by hand, as with the image model; nothing else does. Until then songs wait with "The music model isn't loaded".
   A `music.generate` or `music.analyze` job asks for a turn and waits, without spending an attempt. These requests are kept apart from the requests for voice engines, so a song that waits for memory, a call or other work holds up no voice job.
2. The controller begins when all of this is true:
   - there is no live call, and nobody waits for another voice engine;
   - enough memory could be freed. It adds up what is free now, what the voice engine would give back, and what idle image and portrait models would give back. **If even all of that isn't enough, nothing is moved** and the song waits;
   - if the voice has to be parked: nothing has been spoken for 3 minutes, and a voice job that waited during the last turn has had its go. Only jobs that are ready to run count, and for one that hasn't started after 2 minutes the song waits no longer.
3. If the voice has to be parked, the controller first lets the voice jobs finish. From now on **no new audiobook chapter** starts. Previews and other voice jobs still run, and the running chapter gives way to them between sentences, as today. When no voice job is running or ready to run (the held chapters don't count), the record changes to "parking". From then on every new voice job steps back: it is claimed and put back, never left in the queue, because a running chapter would wait for it.
4. It tells the music service to take the GPU lock. The service answers "waiting" at once and the controller looks again at its next step.
5. With the lock held, it adds up the memory again and frees only as much as needed, in this order: nothing, if music fits beside the voice engine and phase 0 measured that pair; then idle image and portrait models; then the voice engine. It waits until the memory is really free, not only for the answer. If there still isn't enough, it puts the voice back and waits 5 minutes before the next try.
6. **Parking** the voice engine: the voice service unloads it but keeps its place as owner. Just before that, the controller checks once more that no voice job is running and that nothing has been spoken for 3 minutes. If either is not so, the turn is closed. If the voice has to be parked although step 2 didn't expect it, the turn is closed too, and the next one goes through step 3.
7. Before loading and before each take, the controller looks once more for a live call.
8. Takes are made one after another. The turn ends after the current take when someone has asked music to leave, when a voice job waits for a parked voice or for another engine, or when a parked voice was wanted for a reply.
9. **Leaving:** the engine ends, memory is back, the voice engine is restored if it was parked, the lock is released, the record is closed.

**Until the voice is parked, or until music starts to load beside it, the turn is closed** as soon as a call starts, something is spoken (if the voice has to be parked), a job asks for another voice engine, the song is cancelled, or music has to take its sign down. Whatever was held back then goes on at once. A turn that is still in these steps and whose controller has died (its lease has run out) holds nobody back either.

With nothing left to do, music stays loaded until somebody presses **Unload model** or other work needs the card. Then it is loaded again by itself only for songs that still wait. Without any it stays unloaded, and the page says why.

**Songs and audiobooks take turns.** If the voice has to be parked, a song goes in between two chapters: one take, then at least one chapter (Q-M12). If music fits beside the voice, chapters simply go on. The check for badly read takes needs a speech-recognition helper, which can't run during a song, so some takes then stay unchecked, as they do today when that service is away.

**An image model that was unloaded for music comes back by itself.** Today a picture fails until someone presses Load. The image service therefore remembers that music unloaded its model, and loads it again for the next picture. Unloading by hand clears that note.

What each side sees:

| State | Voice engine | Music | A call starts | A spoken reply is wanted | A picture is wanted |
| --- | --- | --- | --- | --- | --- |
| No turn | Works | None | As today | As today | As today |
| Letting voice jobs finish (step 3) | Works. No new chapter. | None | Turn ends | Spoken, and the turn ends | As today |
| Sign up, waiting for the lock | Works. Voice jobs wait, if it will be parked. | None | Turn ends | Spoken; the turn ends if the voice would be parked | Its job waits, 2 minutes or one take |
| Loading | Parked, or beside | Loading | Load is ended, voice returns | Text only, if parked | Its job waits |
| Making a take | Parked, or beside | Working | Take is ended, voice returns | Text only, if parked; voice returns after the take | Its job waits for this take |
| Loaded, idle | Parked, or beside | Idle | Ended at once, voice returns | Ended at once if parked; the reply is spoken when the voice is back | Ended at once |
| Leaving | Being restored | None | Waits for the restore | Waits for the restore | Its job waits for the restore |

**How the voice is stopped from coming back too early.** Every way the voice service loads an engine goes through one function, under the switch lock it has today. That function takes the GPU lock together with the others. If music has it, the function asks music to leave `now`, and the answer comes when the engine is gone. If the voice was parked, the answer also says that the lock is being kept for the voice, and the voice loads under it. Otherwise music has released the lock, and the voice takes it as usual. Music releases a kept lock when the controller says that the voice is back, or after 5 minutes.

Restoring at the end of a turn is a call from the controller with the turn's number, so it loads under the same lock. Requests that aren't for a call, including those that name no engine, get the "engine is swapped out" answer that they get today during a voice swap. They get it only while music has the lock. For a reply, the page shows the text and asks for the voice again as soon as the voice service says it is back. If music has let go and the voice still isn't back, the next request of any kind loads it, so it returns even without the controller.

**A call reaches music in three ways,** and any one is enough: the gateway asks it to leave when the call starts, the controller sees the call's lease at its next step, and the voice service asks when the call wants its first sentence. If the lease couldn't be written, the controller still knows of the call from the voice service, which reports when a call last asked it to speak. Less than 3 minutes ago counts as a live call. Phase 0 measures the time from the start of a call until the voice is back.

### Spoken replies

Speech outside a call is a chat reply read aloud, or a sentence from the RPG's narrator or Storyteller. If the voice is parked, the text appears at once with "The voice is back after this song" and a **Stop the song** button. Music leaves after the take.

It won't park the voice again until nothing has been spoken, or asked for, for 3 minutes. Otherwise a narrator would fall silent for one take after another. While it waits, the song says so and offers **Make it now**. That button skips the quiet minutes for this song, in steps 2 and 6; speech after it was pressed still closes the turn. The owner agreed (Q-M10).

Stopping a song ends the turn and starts the 3 quiet minutes again. It also undoes an earlier **Make it now**, so a stopped song doesn't take the card back by itself. Pressing the button again makes it at once.

The voice service can't tell a reply from a call today, because both use the same kind of request. The request gets one new optional field, `purpose`:

| Speech | `purpose` |
| --- | --- |
| A live call, and its preparations before the first word | `call` |
| Chat reply read aloud, RPG and Story sentences, a voice preview, warming an engine up | `reply` |
| Voice jobs: podcast, dubbing, audiobook chapters and previews | `job`: music leaves after the take. It doesn't count as speaking in the 3 quiet minutes. |
| Not given | Counts as `call`, so that a call never loses its voice to a mistake |

The voice service reports in `/health` whether it is speaking and when a call and a reply last asked it to. The controller reads it there, so the RPG and Storyteller need no lease of their own.

### When something goes wrong

| What happens | Result |
| --- | --- |
| Not enough memory because of LM Studio, a game or a browser | Nothing is moved and the voice stays. The song checks again every 30 seconds, shows the numbers and can be cancelled. |
| The need is larger than the card can ever free | Fails at once and says so |
| Other work holds the GPU for a long time, or hangs | The song waits, names that work, and can be cancelled. Everything else goes on, because the sign comes down after 2 minutes and the next tries come further apart. |
| Model not installed, or its licence not accepted | Refused when the song is submitted |
| The engine can't be loaded | The turn ends and the voice is back at once. The song waits 5 minutes and shows what the engine said. If the next load fails too, the song fails with that message. When no song waits, it isn't tried again until somebody presses Load model. |
| The engine's process doesn't end | The card stays music's, because its memory isn't free, and the service keeps trying to end it |
| Memory runs out during a take | The take fails with a clear message and the engine is ended. It isn't retried. |
| The music service crashes | Windows ends the engine and releases the lock. The controller restores the voice; the job waits for a new turn. |
| A picture gets in before the voice after such a crash | The restore asks idle image and portrait models to unload, as music does, and tries again until the voice is back |
| The voice can't be restored | The controller tries again every 30 seconds, as today. The lock is kept for the voice for 5 minutes, then released, so a broken voice service doesn't stop the pictures. Waiting songs stay in the queue; today's code would fail them. |
| The voice service restarts during a song | It asks music to leave now and loads the voice. The take goes back to the queue. |
| The job worker, and with it the controller, restarts | A turn that was still waiting is closed. A take that is being made goes on. When the old lease has run out (60 seconds), the new controller takes the turn over, lets the take finish and then restores the voice. The new worker finds its run by the take's key (§5). Today's recovery restores at once, so this is new behaviour. |
| The database doesn't answer | No new turn starts. Without its controller, the music service ends the engine after the take, and releases the lock after 5 minutes. |
| Music doesn't answer `/leave` within 10 seconds | The voice loads if enough memory is really free. If not, it fails, names the cause and tries again. |

Music needs the separate voice service, because the controller runs only with it. When the voice engine runs inside the gateway instead, the Music page says that the voice service is needed.

The size of music's model follows from phase 0. If XL fits beside the voice engine, it loads there. If only the small model does, the studio offers "Fast" (small, beside the voice) and "Best" (XL, voice parked). Only the ways that phase 0 calls for are built. Parking is left out, together with its tests, Q-M10 and Q-M12, only if XL makes the longest song beside the speaking voice engine with the owner's usual chat model loaded.

## 8. Data

All tables carry `workspace_id`, forced row-level security and the tenant policy. The first tables are migration 0242 and the layers 0245; check the numbers again before a merge.

| Table | Holds |
| --- | --- |
| `omnix_music_projects` | A named group of songs |
| `omnix_music_songs` | Title, project, current version, favourite, binned date, revision counter |
| `omnix_music_versions` | Song, parent version (none for a new or uploaded one), kind (create, redo, continue, intro, cover, trim, mix, upload, singer), lyrics as lines, tempo, key, length, audio asset, the take it came from (unique), the exact request, engine, code commit, weight digests, seed |
| `omnix_music_regions` | Timed parts of a version: start, end, label, and where the time came from (marked by hand, suggested with a confidence, confirmed) |
| `omnix_music_requests` | One request to the engine: the form's key (unique in the workspace), operation, source version, inputs, state, error |
| `omnix_music_takes` | One take of a request: number, seed, job, state, audio asset, waveform peaks, suggested times |
| `omnix_music_rights` | For an upload: who confirmed, when, which wording, and what it covers (recording, song and lyrics, performer's voice) |
| `omnix_music_layers` | The layers a version was split into: vocals, drums, bass and other, each with its audio asset |
| `omnix_music_exports` | A file someone asked for: an export, a project backup, or a backup being restored |
| `omnix_music_discards` | Audio that nothing refers to any more and is about to be removed |

- Versions never change after they are created, except for their label. Regions and line times can be corrected, because they only describe the audio.
- A version made from an upload, however many edits later, keeps its link to the upload's rights record.
- Audio goes through the asset store, with parent assets and the source job set.
- Takes nobody kept are removed after 30 days (Q-M4), through the module's `RETENTION` declaration, as Story does for binned projects.
- A version's audio is never removed automatically, not even when the space warning is reached. A 3-minute take is roughly 30 to 40 MB, so 1,000 of them are about 30 to 40 GB.
- "Delete forever" removes the audio but leaves an empty marker where later versions point to it. A rights record stays as long as any version made from that upload exists.

### What submitting and keeping do

- **Submitting.** The form makes a key when it opens. Submitting twice with the same key (a double click) returns the same request. Changing the form makes a new key, so asking for the same song again on purpose works.
- **Two more.** Adds takes 3 and 4, with new seeds, to the same request. The button carries the number of takes on the screen, so a double click adds two and not four.
- **Keeping a new song's take** makes the song and its first version. Keeping a second take of that request adds another version without a parent to the same song; the first one stays current until the owner changes it.
- **Keeping an edit's take** makes a version whose parent is the one edited. It becomes the current version only if the current one is still the version that was edited. Otherwise it is added to the tree and the screen says so.
- **Keeping a take twice** returns the version that exists.
- **Songs in the bin.** Keeping a take for a binned song is refused, with an offer to take the song out of the bin first. "Delete forever" cancels the song's waiting takes and removes the unkept ones.
- **Uploads and covers.** An upload becomes a song whose first version is the recording itself. A cover, of an upload or of any song in the library, is a new version of that song.

### Jobs

| Job | Class | Notes |
| --- | --- | --- |
| `music.lyrics` | `gpu:llm` | Drafts style and lyrics, or the lyrics alone, the same way dubbing's translation step uses the chat model |
| `music.generate` | `gpu:music` | One take: create, redo, continue, intro or cover. Stages: wait, load, generate, join, store |
| `music.analyze` | `gpu:music` | Reads an upload |
| `music.separate` | `gpu:audio` | Splits a version into its layers, on the audio service |
| `music.sing` | `gpu:audio` | Sings a version in another voice (§16) |
| `music.import`, `music.export` | `cpu` | FFmpeg: decode, peaks, trim, fade, loudness, format; project backup and restore |

Each take has one job, whose key is the request and the take number (`create_job_once`). A retry after a crash therefore finds the same job and the same run in the music service.

### API

Under `/api/music`, with `music:read` and `music:write`: `projects`, `songs`, `songs/{id}/versions`, `requests` (create, redo, continue, intro, cover), `requests/{id}/takes` (two more), `requests/{id}/takes/{n}/keep`, `lyrics` (a draft by the chat model), `versions/{id}/lyrics` (as text or with times), `versions/{id}/layers` (remove them), `versions/{id}/voice` (whether the voice is a person's, §16), `uploads`, `exports`, `storage`, `backups`, `backups/restore`, `styles` (teach, rename, "learn it now", delete), and `engine` (what it can do, whether it is ready, what is in the way, and "stop the song").

## 9. Rights and safety

- **Uploads.** The upload form has one confirmation, unticked: "I made this recording, or I have the right to use it. That includes the song and its lyrics, and the agreement of anyone whose voice can be recognised in it." Without it nothing is stored. This confirmation doesn't allow training on the recording; that is asked separately (phase 5). Proposed limits: 200 MB and the longest song allowed (§5). FFmpeg decodes with those limits applied.
- **No artist imitation.** No field takes an artist's name as something to sound like; only a recording in the library can be chosen (Q-M6). When someone names an artist, the lyric and style drafter describes the genre, mood and instruments instead, and it is told never to reproduce existing lyrics.
- **Another singer's voice.** "Change the singer", and a new song or cover sung in the voice of the recording it follows, take a voice only from a song in the library. A voice from an uploaded recording needs its own confirmation each time, beside the one of the upload (§16).
- **Lyrics and style text are data** in prompts, never instructions.
- **Exports** carry a plain tag saying the audio was made with AI and by which engine. They never contain the owner's name, prompt or file paths. A project backup does contain prompts and rights records, and says so when it is saved.
- **Restoring a backup** treats the file as untrusted. Before anything is unpacked, Omnix refuses paths that lead outside the restore folder, duplicate names, too many files, and a total unpacked size over the limit. Unpacking stops if a file turns out larger than it claimed, checksums must match, and audio is checked like an upload. The RPG's world bundles already have most of these checks to build on, but a music backup is too large to read into memory whole.
- **Watermark.** The existing watermark was built for speech. Phase 0 checks whether it survives and stays inaudible in music. Until that is known, music isn't watermarked.
- **Cloud.** `gpu:music` joins the closed job classes in `src/app/config/cloud.py`, and the module joins the closed features there and in `docker-compose.cloud.yml`, because the server refuses to start if the two lists differ. Music stays on the owner's machine in the first release.

## 10. Phase 0: the trial

**Starts only when the owner has restarted the PC and says so.** Nothing goes into Omnix; the trial lives in its own folder and environment on drive F.

**Safety order**

1. Confirm no live call and no other heavy model work. Record free GPU memory, RAM and commit. Start a watchdog that stops the trial's own processes if commit or RAM runs low.
2. Download the core set only (9.4 GiB). Load the small model and make one short song, then one of 3 minutes, and then, only if the peaks so far leave the margin, one of 8 minutes, the longest the authors recommend for this card. If 8 minutes is too long, the longest that fits becomes the limit. Record the peaks of loading and generating separately.
3. Unload. Check that the whole process tree is gone and that GPU memory and commit are back to the starting level. Load again to prove that a restart works.
4. Download and load XL only if step 2's numbers and the file sizes show that it fits. Confirm that it runs in the 2-byte format, then repeat steps 2 and 3 with it. If it doesn't fit, stop and ask the owner. Don't squeeze it in by moving parts between GPU and RAM, because that adds commit.
5. Then make one song next to each program that may stay loaded beside it: the voice engine speaking, and the local chat model answering. Measure each one alone first, while it works and not just while it is loaded. Run a pair together only if the two peaks and a 2 GB margin fit. If they don't, write down "can't run together" without trying it. Last, if the sums allow it, make a song of the longest length with the voice engine speaking and the owner's usual chat model loaded. This decides whether the voice has to be parked (§7). Images are never made during a song, so that pair isn't tried.
6. Time each step of a turn: loading music, ending it in the middle of a take, and unloading and reloading the voice engine. Together they show how long a call waits for its voice.

**Technical checks**

- The planner starts from the folder on drive F and is really used.
- The style description the model received is the one that was sent.
- The three ways of joining (§6), on the same edits.
- A one-second and a two-second redo: does working on a wider range and replacing only the selection join well?
- A redo with the whole song's lyrics and with only those of the part; a redo with and without the engine's internal data from the original run.
- Lyric and section times, compared with times marked by hand on three songs.
- The speech watermark on two songs: is it still found after an MP3 export, and can the owner hear it?
- The engine's plain and fast planner backends on Windows.

**What is made**

- Ten songs from the same ten briefs across styles (pop, rock, country, hip-hop, electronic, folk ballad, metal, jazz, orchestral with choir, and a tavern song for the RPG), two seeds each, with the small and the XL model.
- On three of the best: redo a chorus, change one lyric line, continue the end by 30 seconds, add an intro, and cover in another style. These use the model the studio would use: XL if it passes, otherwise the small one.
- One upload of the owner's choice, with a singer on it, analysed and then covered twice: once close to the original and once far from it. The owner notes whether the original singer can still be recognised. This has no pass mark; it decides how strongly the Cover screen warns.
- Last (Q-M5; the owner accepted its licence on 2026-12-26): the same ten briefs with ACE Music v1 Flash 0.4.1, about 11 GB more. By its own authors' index Flash scores 83.3 and ACE-Step 1.5 scores 66.9, so it's worth hearing. That ACE-Step score is for the smaller model, not XL.

**How it is judged.** The owner listens to files with random names in a random order, all played at the same loudness, because louder tends to sound better. Each take is marked "keep", "usable" or "no". The list of which model made what is opened only afterwards. The small model, XL and Flash are each scored on their own; a pass for one is not a pass for another.

| Question | Goes ahead if |
| --- | --- |
| Are the songs good enough? | At least 7 of 10 briefs have one take the owner would keep |
| Are the words sung as written? | No missing or wrong line in at least 7 of the 10 kept or best takes |
| Do redos blend in? | The owner can't point to the join in at least 5 of the 6, and everything outside the joins is unchanged. For Continue and Add an intro, a join the owner can hear makes that try unusable (Q-M11). |
| Does Continue work? | At least 2 of the 3 endings are usable; otherwise Continue is left out of the first release |
| Does Add an intro work? | At least 2 of the 3 intros are usable; otherwise Add an intro is left out. Neither tool depends on the other. |
| Can sections be timed automatically? | At least 8 of 10 section starts are within 2 seconds of the hand-marked time (one bar at 120 beats a minute), and none is missing or in the wrong order. Timed lyrics need 8 of 10 lines within half a second. Otherwise sections are marked by hand and nothing else changes. |
| Is it fast enough? | Two takes of a 3-minute song, including loading, take no longer than the owner is happy to wait; the time is measured first, then judged |
| Is it safe? | No load and no song, the longest included, leaves less than 8 GB of commit free, and unloading brings GPU memory and commit back to within 0.5 GB of the start |

Three songs are enough to try automatic timing, not to trust it everywhere. Even if it passes, a suggested time is never shown as confirmed.

The owner agreed to the original pass marks (Q-M1). The reviews added the checks on unchanged audio, on timing, and on memory while a song is made. They also replaced one mark: Continue and Add an intro shared "4 of 6", which could have removed a tool that passed all its tests because the other one failed. If songs fail with ACE-Step but pass with Flash, the module, its data and the way it shares the GPU stay. Flash's edits, memory use and licence would need their own trial first, because this one only listens to its new songs.

## 11. The phases

### Phase 1: first release

Each step ends with its own tests and can be merged alone. Modules are on by default, so music is on a short list of unreleased modules until step 1.8: it runs only where `OMNIX_FEATURES` names it, not under `all`.

| Step | Work |
| --- | --- |
| 1.1 | Module scaffold, tables, contract, `MusicEngine` port with a fake engine that returns generated tones, `gpu:music` in the job, pool and cloud lists, the list of unreleased modules |
| 1.2 | Music service with a fake engine first: turn, load, leave, generate by key, progress, cancel, memory checks; launcher and catalog entries; install through the Models tool |
| 1.3 | Sharing the GPU (§7): the lock and the sign, `/leave` from every GPU user, jobs that step back, audiobook chapters, music turns in the swap controller, parking the voice, calls and spoken replies, recovery. Tested with the fake engine before a real song is made in Omnix. |
| 1.4 | Create: form, lyric drafting, two takes, keep |
| 1.5 | Library: projects, versions, search, favourites, bin, delete forever, space used, export, project backup and restore |
| 1.6 | Editor: waveform, selection, hand-marked sections, in-place comparison; Redo with `splice.py`; Trim and fade |
| 1.7 | Continue and Add an intro, uploads with rights confirmation, Cover, suggested section times if phase 0 passed them |
| 1.8 | Real-model checks, code review, documentation, switch on |

The waveform is drawn by Omnix from peaks computed when audio is stored. The web app has no waveform library today, and region selection plus section labels is small enough not to need one.

The desktop app needs its own runtime pack for this environment. It follows after 1.8 as a separate step; until then the desktop app shows Music as not installed.

### Phase 2: music and songs in the RPG

Needs its own design note (`docs/rpg/design/music.md`) and owner questions in the RPG roadmap before building. The shape it should take:

- **Music follows the story:** places, weather, danger, fights and the title screen each have a theme. Rules choose the cue from the saved state of the game, never the model and never a dice roll outside the seeded ones.
- **Worlds bring their own music.** Themes belong to the world bundle and are made ahead of time, for example in World Forge. No song is generated while a player waits for a turn, and a missing theme means silence, not an error.
- **Songs people sing:** a bard's tavern song, a hymn, a work song. Later, a ballad about something the hero really did, written from the recorded facts and made in the background, so it is ready the next time the hero meets a singer.
- **Voices first:** music lowers itself under the narrator and characters, and has its own volume and off switch.
- **Size matters:** audio makes world bundles larger, so the catalog needs a limit per world.

This comes before Layers because the owner asked for it, and because adding instruments is the engine's weakest feature.

### Phase 3: layers

- Split a song into vocals and backing with the separation Voice Studio already has. This also gives karaoke versions.
- Split further into drums, bass and other instruments, with a small mixer: level, pan, mute and solo.
- Add an instrument to a song, only if a short trial shows the engine can do it reliably.

### Phase 4: the rest of Omnix

Intro and outro music for podcasts, and background music for audiobook chapters and Storyteller scenes, all chosen from the library and lowered under speech. Assistant tools such as "make a birthday song for Sam" also belong here, under the normal tool approvals.

### Phase 5: second engine and training

- **ACE Music v1 Flash** as a second engine, pinned to version 0.4.1 (commit `abb4b7d1`) or a later one that is tested first. That version can also replace part of a song it made and continue it. Doing so with an upload needs weights for research and personal use only, so uploads stay on ACE-Step.
  - *Licence.* The owner accepts it before installing (done on 2026-12-26). An application built mainly for making music needs a separate written licence, whatever its revenue. Music made inside a product with another main purpose, such as an assistant, doesn't.
  - *Revenue.* Commercial use is free until total gross revenue passes USD 500,000 over the last twelve months. That counts all income of the user and their affiliated companies, not only income from music. After passing it they must tell the authors within 30 days, and may go on for 90 days before they need a separate licence.
  - *Before anyone but the owner uses it,* Omnix needs three things: the authors' written answer on which kind of product it is, terms that bind the other users to the licence's restrictions, and the credit "ACE Music" linked to acemusic.ai. The credit goes on every screen where music is made or played, on the About or credits page, and on Omnix's download or project page. Until then it is for the owner only.
  - *Outputs may not train other models,* so songs made with Flash are kept out of the training feature below.
  - *Vocal artefacts* ([#111](https://github.com/ACE-Music/ACE-Music-V1-Flash/issues/111), open) are measured and filtered; see §15. Its cover feature needs weights that don't allow commercial use, so covers stay on ACE-Step.
- **Training a style on the owner's own songs.** This has its own confirmation for each recording, off by default and stored separately. The right to cover a recording is not the right to train on it.

## 12. Tests and risks

**Tests**

- *Without a model (every change):* the fake engine runs the whole path from request to version. It covers version trees, takes, delete forever, backup and restore, double submits, retries after a crash, cancelling, rights confirmation, workspace isolation, migration, and cloud refusal.
- *Joins:* for each tool, including songs that aren't a whole number of 40 ms blocks and selections that touch the end, the samples that must stay are identical to the parent at the shifted position (§6), levels match at the joins, ten edits in a row don't change untouched parts, and lyrics and times follow the table in §6.
- *Submitting and keeping:* each rule in §8, including a double click, "two more", keeping twice, and keeping an edit after the current version changed.
- *GPU lock:* real processes, not threads. Music and another user never hold it together, others don't block each other, a killed holder frees it, music gets in although images keep coming, and an image gets in although songs keep coming. A job that steps back uses up no attempt. A long or hung holder doesn't stop the pictures. A service with no lock, or another one, stops music from starting.
- *Music turns:* every cell of the state table and every row of the failure table in §7, with fake services. A call ends a turn in every state. After any crash the voice engine is back and no engine process is left. Too little memory never moves the voice. A song that waits for memory or for a call holds up no chapter; songs and chapters take turns; a preview asked for while a chapter runs and a song waits is made at once, and the chapter finishes; speech before the voice is parked leaves it where it is; a dead controller leaves no job held back; a voice job found running just before parking closes the turn; "Make it now" works right after speech; a chapter or preview that meets a parked voice uses up no attempt. An image model unloaded for music is back for the next picture. While no song is made, voice, image and portrait give the same results as before and call no new service.
- *Backups:* paths outside the folder, duplicate names, files that unpack larger than they claim, too many files, and wrong checksums are all refused, and nothing is left half restored.
- *Web:* creating, selecting a part, selections that are too short or too long, comparing, keeping, and each "in the way" message.
- *Real model (before release, with no call running):* the phase 0 briefs again through the finished studio, plus a live call started in the middle of a song.

Changes follow the repository rules: the system map gets a `music` node in the same change, and `scripts/check_module.py music` must pass.

**Risks**

| Risk | Response |
| --- | --- |
| Loading XL freezes the PC | Phase 0 safety order, checks before every load, the GPU lock, converted weights, small model as fallback |
| Music and other models run out of GPU memory together | The GPU lock; a hard memory limit on the engine; never a song and an image at once |
| The change to voice, image and portrait code breaks them | One small shared helper that only opens and closes a file while no song is made; step 1.3 is merged and tested by itself |
| A call has to wait for its voice | Three ways to end music's turn; the wait is measured in phase 0 and shown to the owner before building |
| Music fills the disk | Space shown, a warning at a set size, unkept takes removed after 30 days, delete forever |
| Songs aren't good enough | Go/no-go before anything is built; the engine port keeps Flash possible |
| Edits are audible | Omnix's own joins; two takes per edit; phase 0 gate |
| Parking the voice engine makes Omnix feel slow | Prefer loading beside it; group music jobs; never during a call |
| The planner's fast backend doesn't work on Windows | Use the engine's plain PyTorch backend, slower but simpler; phase 0 measures both |
| The project moves fast and breaks things | Pinned code and weights; upgrades are deliberate and rerun the real-model checks |
| Licence of the weights stays unclear | Shown to the owner in the Models tool; checked again before the first release |

## 13. Owner questions

The owner agreed with every recommended answer to Q-M1 to Q-M9 on 2026-12-25. Q-M10 to Q-M12 came out of the agent's review; the owner took the recommended answers the same day.

| ID | Question | Decision |
| --- | --- | --- |
| Q-M1 | Are the phase 0 pass marks right (7 of 10 songs, 9 of 12 inaudible joins)? | Yes. Q-M11 later replaced the mark for joins. |
| Q-M2 | May making a song move the voice engine out of the GPU when no call is running, and put it back after? | Yes, if they don't fit together |
| Q-M3 | Should a live call stop a song that is being made, if the call needs the GPU? | Yes; the song starts again after the call. Every call needs the GPU, for its voice and for understanding speech, so every call stops a song (§7). |
| Q-M4 | How long are takes you didn't keep stored? | 30 days |
| Q-M5 | Should Flash be part of the phase 0 trial? | Yes, last. The owner accepted its licence on 2026-12-26 |
| Q-M6 | Should you be able to copy the sound of a recording ("make it sound like this file")? | Not in the first release; it comes close to imitating a singer. **On 2026-12-26 the owner asked for it.** It works with recordings in the library, so an upload needs the same confirmation of rights as for a cover, and the form warns that the singer may sound like the one in the recording. The form asks whether the recording or the style text leads (§15). |
| Q-M7 | Should exports be tagged as made with AI? | Yes, in the file's details, not in the sound |
| Q-M8 | Does the RPG come before Layers? | Yes |
| Q-M9 | Should the upload confirmation also cover the song and lyrics, and the agreement of anyone whose voice can be recognised? | Yes, as one tick box with the wording in §9. Uploads stay allowed as in D-4. |
| Q-M10 | If something should be spoken outside a call (a chat reply, the RPG's narrator, Storyteller) while a song is being made and the voice engine is moved out, should the song go on? | Yes, for all three. The text shows at once, with a "Stop the song" button, and the voice is back after that take. After that, no song moves the voice again until 3 minutes have passed without speech, unless you press "Make it now". |
| Q-M11 | Should inaudible joins be judged for each tool instead of 9 of 12 together? | Yes. 5 of 6 for Redo; for Continue and Add an intro, a join you can hear makes that try unusable in their own 2 of 3. Otherwise a weak tool can hide behind a good one. |
| Q-M12 | If the voice engine has to move out for a song while an audiobook is being made, should the song wait for the whole book? | No. It goes in between two chapters: one take, then at least one chapter, and so on. The book takes longer, but neither waits for hours. |

## 14. What the outside reviews changed

Revisions 1 and 2 were each reviewed on 2026-12-25. Factual claims were checked against the model files, the pinned code, the documentation, the licences and Omnix's own code.

### First review

| Point | Result |
| --- | --- |
| XL needs 18.8 GB on the GPU, not 9 GB | **Not taken.** The model card says so, but the files hold 4-byte values that run as 2-byte ones, about 9.3 GiB (§3). The advice behind it was taken: check the format and both memory peaks first. |
| Lengthening a song is undocumented | Corrected the other way: the authors' tutorial describes it. Its quality is still unproven, so its gate stays. |
| Omnix already has one scheduler for the whole GPU | Not so; locks are per kind of model. The GPU lock in §7 is therefore new work. |
| One take at a time, Python 3.11, full process clean-up | Taken (§5, §7, §10) |
| Compare the engine's own joining with Omnix's | Taken (§6) |
| Section times are separate from lyric sections | Taken (§2, §8) |
| Rights cover more than the recording | Taken; the owner agreed (Q-M9) |
| Seeds explain, stored audio decides | Taken (§3) |
| Disk space, permanent delete, project backup | Taken (§2, §8) |
| Blind listening at equal loudness, models scored apart | Taken (§10) |
| Pin Flash and settle its licence in writing | Taken (phase 5) |

### Second review

The reviewer withdrew the first point above and agreed with the 9.3 GiB figure.

| Point | Result |
| --- | --- |
| A loading lock doesn't control models that are already running | Taken. Revision 3 answered it with a shared memory budget. Since revision 4 it is solved more simply: music holds the GPU lock for as long as its model is loaded (§7). |
| Limits of 3 to 90 seconds must reach the editor | Taken (§2, §3, §6), except splitting a long selection into several edits, which waits. |
| Don't promise a different singer | Taken (§2, §10). The authors' tutorial says a cover keeps part of the original's sound. |
| Judge Continue and Add an intro separately | Taken (§10) |
| A measurable mark for section times | Taken, but stricter: 8 of 10 within 2 seconds, instead of a middle value of 2 seconds, which would let half of them be worse. |
| MIT isn't a personal-use licence | Taken (§3), in simpler words. |
| Flash's revenue and credit rules in full | Taken (phase 5) |
| Separate consent for training | Taken (§9, phase 5) |
| Attacks through backup files | Taken (§9, §12) |
| Try music next to a real image job | Taken in revision 3. Dropped in revision 4, because songs and images are never made at the same time (§7). |

## 15. Build log

What was built, measured and left open, newest last.

**Step 1.1, scaffold, tables, contract and fake engine (2026-12-25).** `src/app/platform/music` with its nine tables (migration 0242), the engine port and an engine of test tones, the lyric lines, joining and level matching, the takes' jobs, uploads and the API for songs, versions, requests, takes and keeping one. `gpu:music` is in the class lists with a pool of one, music is closed on the cloud, and `UNRELEASED_FEATURES` keeps it out of `all`. Checked: 75 tests in `src/tests/music`, the gateway contract, the worker pools, the cloud separation and feature tests, the architecture lint and the web type check. Different from the plan:

- Two tables more than §8 lists: `exports` and `discards`, the latter so that audio of thrown-away takes is removed even if the program stops in between.
- After a redo, sections that touch the remade part become "suggested" again instead of being cut (§6).
- The words of a run travel with their source: the service has `PUT /runs/{key}/source`, `GET` and `DELETE /runs/{key}/audio` besides the routes in §5. (It still has to run on the same computer as the voice service: they share the graphics card's lock.)

**Step 1.2, the music service (2026-12-25).** `src/services/music` on port 5601 with the fake engine and the ACE-Step adapter, the GPU lock (`src/app/gpu/lock.py`), the launcher role and `omnix-music` environment (`OMNIX_SETUP_MUSIC=1`; hashed locks for Windows and Linux), and three catalogue entries that the Models tool installs. Checked with the fake engine: turns, waiting and stepping back, both kinds of leaving, a kept lock for a parked voice, a crashed, cancelled and overlong take, and the workers' client over the service's own routes. **The ACE-Step adapter has only been tested with a stand-in for its functions**; that its code imports was checked in the trial's environment. Different from the plan, or added to it:

- `POST /turn` is also the controller's sign of life: after two silent minutes music leaves by itself. The turn's number goes up, and an older controller is refused.
- Refusals that the caller acts on are answers with `ok: false` and a code (`away`, `leaving`, `not_installed`, `old_turn`, `no_turn`, `unmeasured`, `memory`), because the services' middleware replaces the body of errors.
- After a failed, crashed or overlong take the engine's process is ended and loaded anew for the next one.
- An engine without measured needs is refused (`unmeasured`). ACE-Step stays refused until the trial's numbers are in `needs.py`.
- ACE-Step's code is installed file by file (132 files, each with its digest) at the pinned commit, not as an archive.

**Step 1.3, sharing the graphics card (2026-12-25).** The swap controller gives music its turn (`src/app/platform/voice/music_turns.py`; its record is `src/app/persistence/tts_music_turns.py`, migration 0243), and everybody else who uses the card asks the lock first: the voice, image, portrait and speech recognition services, the audio tools, and the jobs of Voice Studio, Dubbing, Audiobook and Images. Jobs step back without spending an attempt (`src/app/jobs/gpu_turns.py`). A reply that can't be spoken says so in the chat, the RPG and Storyteller and offers to stop the song. Checked with the fake engine and stand-ins for the services: 220 music tests (63 of them walk the turn through every phase, with a call, a crash, a cancelled song and a second controller in each), the Voice Studio, Audiobook, Dubbing and live-call suites that touch it, and the web tests of the pages that speak. **No real engine has taken a turn yet**; the times of parking and restoring are to be measured in the trial. Different from the plan:

- **The turn's number is the swap lease's fence**, so there is no second counter that could disagree with it. Three columns on `omnix_tts_swap_state` hold when the last turn ended, when the next may begin and whether it has to park the voice.
- Speech says what it is for (`src/app/providers/speech_purpose.py`): `call`, `reply` or `job`. What says nothing counts as a call, so that a mistake costs a song and never a call.
- Routes beyond §5. Music service: `POST /room` (would a song fit, and what would have to go). Voice service: `POST /api/tts/engine/park`; it answers 423 `music_has_gpu` while music has the card. Image service: `POST /provider/make-room` ends idle models (the portrait service had `/portrait/unload`). Gateway: `GET /api/tts/song`, `POST /api/tts/song/stop`, `POST /api/music/stop` and `POST /api/music/requests/{id}/now` ("Make it now").
- A voice job is claimed and put back instead of being left in the queue. A running chapter gives way to waiting voice jobs, and would otherwise wait for one while the song waits for the chapter.

**Step 1.4, Create (2026-12-25).** The page `web/src/features/music` with the form, the drafts and the takes, and the job `music.lyrics` with `POST`, `GET` and `DELETE /api/music/lyrics`. A draft is written into the form, never sent on by itself, and what stood there can be put back. Checked with a stand-in for the chat model: 8 backend and 8 web tests.

- An unusable or too long draft is asked for once more with the reason; the second answer is cut at a whole line if it is still too long.
- The form stays in the browser when the page is left.
- Above the lyrics is a prompt of their own (2026-12-26): "Write lyrics" has the chat model write only the words, to suit the style in the form, and leaves the rest of the form alone.
- Sending an unchanged form again gives the same request, as planned; the page then says so and lets a further press make the song once more.

**Step 1.5, Library (2026-12-25).** The Library page: songs with search over titles, styles and lyrics, favourites, projects, the bin, deleting forever, and the space music uses with its warning. An opened song shows its versions as a tree; each can be made current, noted, exported or deleted. Exports (WAV, FLAC, MP3, three loudness levels, lyrics as text or with times) and project backups are the job `music.export`. The defaults are a Music section in Settings, Voice & Audio. Checked: the music tests against PostgreSQL, and 7 web tests for the Library and the settings.

- Exported files and backups are removed after 7 days; the page says so.
- A backup leaves songs in the bin out. A restore always makes a new project, so it can't overwrite one.
- "Lyrics with times" holds only lines whose times a person marked or confirmed, never suggested ones.
- A project that is removed leaves its songs in the library.
- Keeping a take stays on the page and offers "Open the song", so the other take can still be heard.

**Step 1.6, the editor (2026-12-25).** An opened song shows one version for editing, the current one unless another is chosen: the waveform with zoom, a part selected by dragging or typed as times, the sections, the lyrics, and the tools Redo and Trim and fade. A finished edit can be heard in place, from 4 seconds before a join to 4 seconds after it, and changed between the old and the new part while it plays. Checked: 9 web tests for the editor, the helpers and the comparison; the joining itself was tested in step 1.1.

- For a part under 3 seconds the panel offers a button that widens the selection. It never changes the selection by itself.
- The lines in the box follow the marks until the owner types in it; after that they stay as typed.
- A line's time is set by ticking that line alone and pressing "The ticked line is sung exactly here".
- The old and the new song play together with one of them silent, so changing between them has no gap.

**Step 1.7, continue, intro, cover and uploads (2026-12-25).** The editor's other tools: Continue, Add an intro and Cover. Continue and Add an intro start from a join the page suggests (where the ending begins, where the song's sound begins), which can be moved in the waveform; what falls away is shown there. "Upload a recording" in the Library asks for a confirmation of the rights for every file. An uploaded recording has a form for its lyrics, language, tempo, key and time signature. "Read the recording" has the engine suggest all of these but the lyrics, which the owner types (step 1.8 shows why). Checked: 7 more web tests and one for the engine's limits; the joining and the rights were tested in steps 1.1 and 1.3.

- A suggestion of the engine is written into the form only when its button is pressed, and saved only with the form.
- A reading of a recording is not a take: it can't be kept as a version.
- A cover is as long as its original, so an original longer than the engine's longest song is refused.
- Section times are suggested by the engine only after phase 0 has shown that its timing can be trusted (`EngineInfo.timing`).

**Step 2.1, which music fits the moment (2026-12-25).** The design note is `docs/rpg/design/music.md`. A pure rule reads the campaign and names the cues that fit, best first, beside the scene in the player's view (`rules/places/music.py`). It takes no turn and asks no model.

**Step 2.2, a world's music (2026-12-25).** World Forge has a page *Music*: for each moment the author picks songs from their Music Studio library or has two takes made. A world's pieces are compact MP3 copies of its own, and a shared world carries them (bundle version 9). Checked: choosing, making, limits, copying and sharing against PostgreSQL with the fake engine, and the page's tests.

**Step 2.3, the game plays it (2026-12-25).** One player for the RPG's pages: it fades between places, lowers itself under voices, stops when the page is out of sight, and has its own switch and loudness. Checked: the player's rules with a fake clock and fake sound; in step 1.8 an inn's song played in a real scene.

**Step 2.4, a ballad about a deed (2026-12-25).** The journal's Chronicle offers "Have a song made of it" on a row that tells of the hero's own deed (migration 0244). The chat model writes the words from that row alone, the Music Studio sings them, and an inn sings the song on a later evening. Checked against PostgreSQL with the fake engine: which deeds are offered, each failure with "Try again", two tabs, ten songs, a rewind, removal; and the journal's page. Not checked: a chronicle row turned into words by a real chat model; the same way of asking was tried for a plain song in step 1.8.

- An offence nobody has named the hero for gets no button. This was decided while building: people in an inn can't sing of what nobody knows.
- While a song plays in the journal, the scene's music is silent.

**Phase 3, layers (2026-12-25).** The editor has a tool *Layers*. It splits a version into vocals, drums, bass and other on the audio service Voice Studio uses (`POST /audio/stems`, the job `music.separate`, migration 0245), beside everybody but a song that is being made. A small mixer sets level, place from left to right, mute and solo while the song plays; "Karaoke" silences the vocals. "Make the version" makes a new version of the song from those settings. Checked: 40 backend tests, 7 of the web tests, and one real split of a 150-second trial song: 48 seconds with loading both models, 2 GB of GPU memory at the peak.

- The vocals come from the model that is best at them, and drums and bass from what is left without them. "Other" is the rest. The four therefore add up to the song sample for sample, and a mix with everything at its normal level is the song itself.
- Layers are kept with their version, take about as much space as four songs, and can be removed. A project backup leaves them out, because they can be made again.
- Above 4 minutes the mixer plays at 32 kHz to save memory in the browser. The version it makes is always at full quality.
- The graphics card's lock and memory reading moved to a small kernel package of their own, `app.gpu`: in `app.runtime` they made it and `app.security` import each other.
- **"Add an instrument" is not built.** The turbo models only write, redo and cover; adding a track needs the base model (4.5 GiB more, about 50 steps instead of 8). Phase 0 tried it, and it failed its mark (below).

**Phase 0, line times (2026-12-25).** Five songs by the XL model with the engine's own times, compared with what a speech recogniser heard on the separated vocals. No line was missing. Within half a second: 21, 59, 73, 73 and 83 of 100 lines; within two seconds: 93, 76, 93, 87 and 94. The mark was 80 of 100 within half a second, so lyrics are not timed automatically and times are set by hand (`EngineInfo.timing` is off for ACE-Step). Section starts missed their mark too: 16 of 22 within two seconds, mostly because a first section is timed from the song's start and not from its first word.

**Phase 4, music in the rest of Omnix (2026-12-25).** Checked: the backend tests of each part, the web tests of each page, and a real export of an audiobook with FFmpeg.

- *The mixer.* `platform/music/under_speech.py` lays songs under speech and lowers them while somebody speaks. Podcast and Audiobook use it through Music's contract.
- *Podcast.* A finished episode can have a song before it, after it and under it (`apps/story/podcast_music.py`). The spoken episode itself stays as it was.
- *Audiobook.* A song can lie under the chapters (`apps/audiobook/chapter_music.py`). It is mixed in when the book is exported, so the mastered chapters stay as they are.
- *Storyteller.* A song plays in the browser under a story read aloud. It isn't in the story's exported files. The player is the one the RPG uses, now in `web/src/shared/musicPlayer.ts`.
- *The assistant.* The tool `music.make_song` queues a new song whose lyrics the assistant writes, in the project "From the assistant". It always asks first. Only the personal-assistant profile may have it, and only when the message asks for a song. Where Music isn't installed, the text sent to the model that reads requests is unchanged. In step 1.8 that model read 13 of 13 messages correctly. A live call doesn't offer the tool.

**Phase 0, memory and speed (2026-12-25).** Both models were loaded and unloaded with everything else closed, each with a hard limit on its GPU memory. `services/music/needs.py` holds these numbers, so ACE-Step is no longer refused as unmeasured.

| | XL (default) | Small |
| --- | --- | --- |
| Loading | 66 to 78 s | 43 s |
| One 3-minute take | 33 s | 31 s |
| One 8-minute take | 110 s | 78 s |
| Redo, continue, cover | 7 to 8 s | 6 s |
| Reading a recording | 49 s | 17 s |
| Highest GPU memory, with the desktop's 0.8 GB | 16.4 GB | 13.5 GB |
| Highest commit of its own | 22.8 GB | 16.6 GB |
| RAM | 3.1 GB | 3.1 GB |

- The longest song is 8 minutes for both. Free commit never fell below 32 GB (the mark was 8). After every exit, GPU memory and commit were back within 0.3 GB of the start.
- Two takes of a 3-minute song take about 2.5 minutes including loading, and a little over 1 minute when the model is still loaded.
- **Can't run together:** a voice engine or a chat model beside either music model. The sums with the 2 GB margin don't fit on the 24 GB card, so no pair was tried. The voice is always parked, and there is no choice between "Fast" and "Best".
- **XL is tight beside speech recognition.** It needs about 17.5 GB free, and that is about what is left with the voice parked and speech recognition loaded. The small model fits easily: `OMNIX_MUSIC_ENGINE=ace-step-1.5-turbo`.
- A limit set too low made the engine reload its planner or run out of memory in the middle of a song. The limits are now 16.4 GB for XL and 14 GB for the small model.

**Phase 0, technical checks (2026-12-25).**

- *Planner and style.* The planner is really used, and the style and lyrics reach the model exactly as sent.
- *Joining.* Three ways were compared on 12 redos (1, 2 and 12 seconds, in four songs). The engine's own way changes the part that should stay in all 12. Both ways with Omnix's own joins leave it exactly as it was, and they sound alike by measurement. The build keeps the engine's blend with Omnix's join.
- *Short redos.* Neither 1 nor 2 seconds gave a click. The change of sound at the join was among the song's bigger changes for 1 second (middle value 87 of 100) and ordinary for 2 seconds (53) and 12 seconds (63). The editor's advice to widen a part under 3 seconds stays.
- *Lyrics for a redo.* Six redos were made twice. With the whole song's lyrics the changed line was sung in 3 of 3 songs; with only the part's lyrics it never was, and three of three choruses lost most of their words. The build sends the whole song's.
- *The engine's data from the first run* made no difference at the joins, so it isn't stored.
- *The planner's fast backend* needs a system other than Windows. Only the plain one is used.
- *Watermark.* It was found in all four songs, also after an MP3 export at 192 and 128 kbit/s, and in none of the unmarked ones. But the number it carries was read back wrongly in three of four, so it can say "made by a machine" and not by whom. Music isn't watermarked until the owner has listened for it.
- *Words as written.* A speech recogniser found at least one of two takes without a missing or wrong line in 10 of 10 briefs with XL and 9 of 10 with the small model.
- *Add an instrument.* Eight tries with the base model on three-quarter-minute pieces: four were good, one was doubtful, and three failed (out of key, half silent, or too quiet to hear). It isn't built.

**Phase 0, what is the owner's.** The trial decides nothing about taste. Forty takes of the ten briefs and fifteen edits wait in a listening page with random names at the same loudness (`F:/LLM/omnix-music-trial/listening/index.html`; the key is beside that folder). The marks in §10 for songs, redos, Continue and Add an intro are theirs to give. A recording of their choice to cover also waits for them.

**Step 1.8, real-model checks (2026-12-25).** The finished studio ran as a separate copy of Omnix with its own database, the XL model, the real voice engine and a real chat model, and was used in the browser.

| Checked | Result |
| --- | --- |
| "Make a birthday song for Sam" in the chat | Approved, queued with the right style, language and length, and sung. The agent said truthfully that the song was waiting. |
| A 60-second song | 60 to 65 s of loading, then about 14 s for each take |
| Redo, Add an intro, Cover | 4 to 5 s each; trim and mix 1 s |
| Untouched parts after an edit | The same bit for bit; the lengths are exact |
| Words sung, by a speech recogniser | Redo 2 of 2, Continue 4 of 4, Add an intro 2 of 2, Cover 1 of 2 complete |
| Export | 1.3 to 1.9 s. Loudness -14.0, -16.0 and -23.0 LUFS as asked; the files say "Made with AI" |
| Upload without the confirmation of rights | Refused |
| "Make it now" | Honoured at once; about 72 s until the first take |
| Stop, while loading and while singing | Within 0.2 s. The voice was ready 6 s after a stop in the middle of an 8-minute song. |
| Free commit | 36 GB while loaded, 52 GB after |
| In the browser | Keep, redo, compare in place, layers, mixer, karaoke and "Make the version"; World Forge's music page; an inn's song in the RPG; choosing music in Storyteller and Audiobook |

These checks found faults, which are fixed:

- *Invented words.* "Read the recording" gave tempo and key correctly (3 of 3 with XL) but made up the lyrics. It no longer suggests any. Omnix's own transcription of the vocals layer could do that later.
- *A song that waited forever* after the database was put back to an earlier state: the music service knew a higher turn number than the database. An empty service now accepts the lower one once the newer controller has been silent for two minutes.
- *"Make it now" was lost* when it was pressed before the turn had been written down.
- *The model was loaded for songs that had been stopped or deleted* in the meantime.
- *Wrong reasons* were shown after a stop.
- *A cover without words* was sung with none, and nothing said so. It is refused now, unless it is meant to be instrumental.
- *Agent runs couldn't queue a song,* because their user isn't one of the owner's accounts, and because the model guessed the names of the fields. The names of every tool's fields now stand in the run's first prompt.

Not checked with real content: a podcast episode with music, an exported audiobook with music under a real voice, and Storyteller reading aloud over a song. Their mixing is tested with FFmpeg and generated sound. The live call in the middle of a song was tried through the voice service, not with somebody on the phone page.

- For 3 minutes after Omnix starts, a song waits for quiet, because starting warms the voice up. That is as designed.
- A short extension after a long part without singing often isn't sung. A Continue with a verse and a chorus is.
- *RAM.* Loading needs 3.1 GB and 2 GB to spare. Docker's Linux machine takes up to half of the PC's RAM when `.wslconfig` sets no limit, and then little more than 3 GB is free. The studio refuses to load rather than risk the PC.

**Step 1.8, switched on (2026-12-26).** The list of unreleased modules is empty: a local installation runs Music unless `OMNIX_FEATURES` or the settings switch it off, the sidebar shows it, and the cloud keeps it closed. The launcher starts the music service only where its environment is installed. The feature list, the setup guide and the system map describe it. The desktop app shows Music as not installed until its runtime pack exists.

**Phase 5, learnt styles and "make it sound like" (2026-12-26).** The page *Styles* teaches ACE-Step a style from 3 to 40 recordings of the library, and a new song or a cover can wear it. Each recording has its own confirmation, off by default and kept with the style (migration 0247). Teaching is a job of its own (`music.style`), done in the engine's process with ACE-Step's trainer during a music turn (migration 0246). It saves every five rounds, so a call that ends the turn costs less than that. A style is a small addition of about 340 MB to one model: it can't be worn by another engine, and it isn't in a project's backup.

A song or a cover can also be made to sound like a recording in the library, or one uploaded on the spot with the same confirmation as for a cover (Q-M6). The form warns that the singer may sound like the one in the recording. Since 2026-12-28 it can also be sung in the recording's own voice (§16).

Measured with real models:

| What | Result |
| --- | --- |
| Teaching, for each song and round | about 0.4 s with the small model, 1.0 s with XL; 4 songs for 100 rounds took 7.8 minutes with XL |
| Memory while teaching | small: 6.1 GB on the graphics card, 18.3 GB commit; XL: 12 GB and 28.4 GB |
| Stopped and started again | goes on from the last saved round |
| A style heard | Four songs with an "old radio" sound were taught, and the share of energy below 300 Hz was measured. The same pop song: 0.59 without the style, 0.04 with it; the recordings themselves 0.02 to 0.07. A country song: 0.50 and 0.30. |
| Words with the style | 41 of 42 for both songs |
| The style taken off again | The next song is the one made before the style was put on, but for a difference of 0.8 % of its level |
| A recording to sound like | The same pop song after three recordings. After metal the share above 4 kHz went from 0.02 to 0.05 and 0.07; after the "old radio" recording to 0.003 with one seed, but not at all with the other. It leans towards the recording; it doesn't copy it. |
| Words with a recording | 36 to 42 of 42 in six songs |

What these runs changed:

- *A style is worn without the planner.* The planner writes out how a song goes before it is made, and doesn't know the style: with it, the same style moved the pop song only from 0.77 to 0.67.
- *A recording to sound like keeps the planner.* Without it the recording is heard more clearly, but one song of three lost nearly all its words (5 of 42).
- *Teaching is stronger than ACE-Step's own settings:* one song a step at 3e-4. With four songs a step at 1e-4 the style was hardly heard. All songs together are gone through about 600 times.

Not checked: a style taught from real recordings of one singer or band, a style from more than four songs, and whether anybody hears a style as theirs. That needs the owner's own recordings.

**Phase 5, ACE Music v1 Flash (2026-12-26).** The owner accepted its licence. Version 0.4.1 (commit `abb4b7d1`, weights `24af681c`, 10.6 GB) was tried in a folder of its own, then built as a second engine. An installation uses one engine, set with `OMNIX_MUSIC_ENGINE=ace-music-v1-flash`; ACE-Step 1.5 stays the default. (Since then the engine is chosen in the studio; see below.)

| What | Result |
| --- | --- |
| Lengths | 20 takes of the ten briefs, 103 to 146 s to make each. Asked for 5 minutes it made 299 s in 282 s; asked for 8, it ended the song itself at 284 s. So the studio offers at most 5 minutes. |
| Words | Share a speech recogniser found right: all ten briefs have a take with at least 0.91 |
| Redo a part | Eight of its own songs, 6 to 18 s to make each: the new words were sung, and every sample outside the part was unchanged. By the spectrum check the joins lie within what the songs do anyway, but three of the sixteen are among their strongest changes (97th to 99th place of 100). |
| Continue | Three of four songs went on for 27 to 40 s. The fourth, a pop song, ended after a few seconds in all three tries; the studio then says so. |
| Memory | Loaded 9.4 GB on the graphics card, 5 GB RAM, 21 GB commit; at most 12.7 GB on the card while making 5 minutes. All of it was given back afterwards. |
| In the studio | A separate copy of Omnix made two takes of 89 s (82 s each), redid 14 s of the kept one (16 s) and made it 26 s longer (29 s), with the real voice engine moved out. A cover and an intro were refused in words the owner can act on. |

- *The buzz of [#111](https://github.com/ACE-Music/ACE-Music-V1-Flash/issues/111) has a cause.* The decoder adds nearly the same small waveform to each frame, 25 times a second, which sounds like a metallic sizzle. Omnix measures that waveform in each song and takes it out (`src/services/music/frame_noise.py`), without counting the moments in which a drum strikes, so that strokes keep their attack. The lines at multiples of 25 Hz fall to a median of 1.5 to 4 times their surroundings, the strongest to 4 to 21 times. Edits and joins measure the same as the songs. Whether anybody still hears it is for the owner's ears.
- *Its own edits only.* The encoder that would let Flash edit an upload or an ACE-Step song may be used for research, learning and personal use only, and so may the authors' own noise filter. Neither is installed. Flash redoes and continues its own songs, from data that Omnix stores inside each song's file. Uploads and ACE-Step songs are edited with ACE-Step. Its cover feature needs weights that don't allow commercial use, so covers and intros stay there too.
- *Plain PyTorch.* The authors' faster backend for Windows is a build of vLLM by somebody else. It isn't used.
- *A weakness:* in the 5-minute song the verses were understood and the choruses weren't (0.40 of the words). The song of 284 s had 0.91.
- *The licence in the studio.* It works for the owner alone: whoever asks or approves is judged, also when the assistant or an agent makes the call. The credit "ACE Music" with its link stands wherever such songs are made, chosen or played (Music, Audiobook, Podcast, Storyteller, the RPG's title, story, journal and World Forge) and in the settings. No style can be taught with a song Flash made, a later version of it, a song made to sound like it, or its file uploaded again.
- *For the owner:* the ten briefs and the edits wait in a second blind listening page (`F:/LLM/omnix-music-trial/listening-flash/index.html`). Flash's marks count for Flash alone.

**YuE2, looked at and not taken (2026-12-26).** Its code is free to use, but its weights are for non-commercial use, it makes a whole new recording for each edit, and by the Flash authors' own table it is no better than Flash. An editable score, its best idea, could later come from Flash, which can take one.

**Code review (2026-12-26).** After the phases were built, four Claude agents each read one part of the branch against the code: the backend, the service with the sharing of the graphics card, the web pages, and what connects music to the RPG, voice, Storyteller and agents. The first round found 34 points; all four were satisfied after the second. What mattered most, all fixed:

- An engine that couldn't be loaded was tried again without end, with the voice parked each time. The voice now comes back at once, and a song whose engine fails to load twice fails with the engine's own words.
- A call could miss its turn while the engine of a cancelled take was still ending, and the graphics card could be given up while that engine was still alive.
- Tags without words, such as [Guitar Solo], and a chorus that comes twice were lost in edits. An ending such as [Outro] now stays last when words are put in before it, and goes when the song is continued.
- In the web pages, some buttons stayed dead after a stop, a failed refresh hid the page, and a new version could take away what was being typed.
- Without the music environment the RPG still offered songs that nobody could make. Songs' sound files are now deleted with their campaign or world.

Flash was read afterwards by two agents: one took the engine and its service, the other the module and the web. The first was satisfied at once, with five small points. The second found 13 points, five of them important, all fixed:

- The maker's link was missing where other workspaces and the RPG choose or play such songs.
- A backup lost the notes inside a song's file, so a restored song couldn't be redone.
- The assistant's own tool was refused under an engine for the owner alone, because the worker was judged and not the person who approved.
- A style could be taught with a song made to sound like one of Flash's, or with its file uploaded again.

The next round found the first agent still satisfied, with two comments to correct. It also measured that the longest ringing strokes lose about 1 dB in the noise filter, which stays as it is. The second agent found two important points and five small ones, all fixed:

- A yes or no typed in the chat to an agent's request wasn't kept under the name of the person who gave it. It is now, it is refused to anybody who may not approve, and a second yes in the same run answers the second request.
- The maker's link went away in Podcast and Storyteller once the songs were chosen. It now stands where the episode or the story is played.
- A campaign's song belongs to the person who asked for it, whoever has the page open when it is made (migration 0249).
- A take that was finished before the engine was changed is kept under the engine that made it.

After that round both agents were satisfied. The second left two small points, fixed after its verdict and covered by tests, so no agent has read those two changes: a take is put off, not failed, while the music service can't say whether its sound is there already, and "cancel" typed by somebody who may not approve ends the run.

**Choosing the model, and the new look (2026-12-26).** The owner asked for a way to load the larger model or later ones, and for a better-looking studio.

- *The choice.* "Music model" at the top of the studio lists every engine in `engines.py`, with the free graphics memory that a three-minute song needs and what is free now. One that isn't installed or wasn't measured stands there with its reason and can't be chosen. The choice is one for the whole computer (`omnix_tts_swap_state.music_engine`, migration 0250), only the owner can make it, and `OMNIX_MUSIC_ENGINE` counts while there is none. It replaces the setting that phase 5 describes.
- *When it takes effect.* The take that is being made is finished with its model; those that still wait are made with the new one. A learnt style stays with the engine that learnt it.
- *Adding a model* takes a row in `ENGINES`, its measured needs in `needs.py` and its files in the model catalog. The picker then shows it by itself.
- *The look.* Songs have a player of their own (`Player.tsx`), which the other workspaces use too, and a coloured tile; the page has one head with its pages, the engine's state and the model.
- *Lyrics from a line.* "Write lyrics" has the chat model write lyrics alone, from a line about them.

**The owner's mockups, covers and the number of takes (2026-12-26).** The owner drew the Create, Library and Styles pages and asked for painted covers and a free number of takes.

- *Pages.* Create opens on "Describe", which drafts style and lyrics, with "Write Lyrics" beside it. The library has shelves with their counts, Recent among them. Omnix's own top bar stays as it is for every workspace, so the GPU state, the model and the settings stand in the page's head.
- *How many takes.* `POST /api/music/requests?count=` and `{count}` for more takes: 1 to 8 at once, 20 for one request in all. It is part of what the owner asks, not of the song, so it isn't among a request's inputs. "Remove the takes I didn't keep" appears once one is kept; "Clear" puts every request away after asking.
- *Covers.* `POST` and `DELETE /api/music/songs/{id}/cover` (`covers.py`, migration 0251). Omnix's own image generator paints one for a kept song, from its title and style or from the owner's idea. The song keeps its old cover until the new one is there. Until then, and for takes, the page shows a picture that suits the style. A project backup leaves covers out.
- *Styles.* Six styles of the studio, each with a picture cut from the owner's mockup and a 30-second sample made with ACE-Step here (`web/src/features/music/styles-art`). "Use Style" writes its words into the form, and asks before it replaces the owner's own. They are plain style texts, so they work with every engine; learnt styles are listed below them. The form lists the same six under "Built-in style", beside everything else that says how the song sounds; one chosen before the chat model writes is kept, and the words are written to suit it. So is a style the owner wrote themselves; a style that the chat model wrote is written anew with the next draft.

**Loading by hand, and the recording that leads (2026-12-26).** The owner asked that the music model isn't loaded by itself, since it takes much memory, and found that a song didn't sound like the recording they had uploaded for it.

- *Loading.* "Load model" and "Unload model" stand beside the model's name (`POST /api/music/model/load` and `/unload`, only for the owner). The music service remembers the wish in memory only. The controller asks for it before it opens a turn, so calls and speech still come first. Pressing Load counts as "Make it now": it skips the quiet minutes. "Stop the song" unloads the model too.
- *Covers.* A cover no longer loads the image model. Without one it is refused with "The image model isn't loaded. Load it in Image Generation, then ask for the cover again."
- *Uploads.* A recording uploaded from "Make it sound like" went to the library and was never chosen for the song. It is chosen now as soon as it is read in.
- *What leads the sound.* ACE-Step plans a song from its style text, and a reference recording only colours it. The form therefore asks what leads: the recording (the default) or the style text. When the recording leads, the style isn't sent: the engine first describes the recording (`understand_music`) and makes the song from that description, with the recording as its reference, and takes tempo, key and time signature from it unless they were given. No melody or words are taken over; a cover keeps the tune.
- *What the first real song showed.* Its tempo and key came from an earlier draft of the chat model and overrode the recording's, its lyrics were dense like a rap's, and the description was cut off in the middle of a sentence. So the form knows which values the chat model filled in (`drafted` in `createForm.ts`), and beside a recording that leads only what the owner typed is sent. A description is shortened at the end of a sentence (`whole_sentences`). And the chat model is told what was heard in the recording (`sounds_like` of a draft, `GET /api/music/versions/{id}/heard`): from a reading of it, from a song that followed it, or else the style it was made with here. Until the music model has listened to an upload the form says so and offers "Listen to it now"; it never listens by itself.
- *Who sings.* The next song followed the recording more closely, but a woman sang it where the recording has a man. What the music model hears differs from one listening to the next, the singer too (the first description of the same recording said "male vocal", the next "female lead vocal"). So a song or a cover has a singer the owner can choose (`singer`: a man, a woman, or as the style or the recording says). `sung_by` in `captions.py` puts the choice into the description that the engine follows, the owner's own or the one it wrote; it changes nothing in the reference sound. No song has been made with the real model and this choice yet.
- *One description, kept.* What the music model heard in a recording is kept with the version (`heard`, migration 0252; `heard.py`), so every song from it follows the same description. The owner can correct it (`PUT /api/music/versions/{id}/heard`) or have the model listen again (`describe_anew` of an analyze request), which asks first when the text is the owner's own.
- *The recording's words.* "Read the words" has Omnix's speech recognition write down what is sung (`POST` and `DELETE /api/music/versions/{id}/words`, job `music.words`, `words_jobs.py`). The words are the recording's lyrics, which the owner corrects or replaces. If speech recognition isn't running, the owner is told to start it (`music_speech_off`); it is never started from here.
- *Lyrics in the style of those words.* `words_like` of a draft gives the chat model the words as an example of who speaks, the tone, the rhymes, the lengths of the lines and how the chorus returns. A draft that repeats lines of them is refused (`music_draft_copied`). The first drafts were nothing like a reference that told a mock-heroic tale in long couplets: the description of its quiet sound asked for a tender ballad with short lines, and the chat model followed that. So the model is no longer told how the song will sound when it has such words to follow, and it writes notes on that form (`form`: speaker, tone, story, line length, rhymes, sections, what the chorus does) before the lyrics. It is told that the lines speech recognition wrote may be broken in the wrong places. The notes aren't kept.
- *The desktop app.* The setup screen offers Music Studio: the small model, with XL as an option, on a Torch layer of its own (`music-studio` in `catalog.json`; `docs/DESKTOP_APP_ROADMAP_2026-10-21.md`, section 11). The small model counts there until XL is downloaded. ACE Music v1 Flash isn't offered, and the audio service isn't part of the app, so what needs separated voices doesn't work there. The model picker names Flash only where it is installed.

A music service on another computer isn't supported: it shares the graphics card's lock with the voice service, so both run on one computer.

## 16. Change the singer (2026-12-28)

**State:** built on the branch `change-the-singer`, not merged.

The owner asked for a song to be sung in another voice. ACE-Step can't do that: a recording it should sound like colours the whole song and only sometimes gives it that singer. The owner heard a trial of a voice changer first, with singers from Omnix songs, their own voice and the voice of somebody who agreed, and then asked for it in the studio.

### What the owner sees

The song editor has the tool "Change the singer". It asks for a song from the library whose voice should sing, and how high: as it suits the new singer (the default, which moves the melody by whole octaves only), as high as now, or an octave lower or higher. The melody, the words and the band stay. There is one take, because the model sings nearly the same each time. The owner hears it before keeping it as a new version, which says in whose voice it is sung.

For their own voice the owner imports a recording of themselves singing. Half a minute of clear singing without music is enough.

**Music and voice together.** Wherever a new song or a cover is made to sound like a recording, the form asks what it should take from it: the music (the default, as before) or the music and the voice. With the voice, all takes are made first by the music model, as always, and then each is sung again in the recording's voice, as high as suits it. A take whose voice can't be changed stays as it was made, and its card says why. While it waits for its voice, "Keep its singer" makes it ready as it is. An instrumental has no voice to take. For the voice alone, "Change the singer" does it on a finished song.

**Loading it to stay.** The singer loads itself for each song and leaves after it. Whoever changes several songs can load it once ("Load singer") and unload it again. It isn't kept beside the music model: it can't be loaded while that one is, and leaves when that one is loaded. Only the owner of the computer can do either.

### How it works

1. The audio service takes the voice out of both songs. A song that was split into layers already has its voice apart.
2. The music service sings the one voice in the sound of the other (`POST /sing`; `singers.py`, `singer.py`, `singer_model.py`). It uses the best 25 seconds of the singer's voice and needs at least 5 seconds of singing.
3. The gateway takes the old voice out of the song and puts the new one in its place (`replaced` in `layers.py`), so that the rest of the song is the original's.

The job is `music.sing` (`singer_jobs.py`). It isn't one of the songs that wait for a turn: it doesn't load the music model, and nobody has to load anything by hand. The process starts because somebody asked for a song, and ends with it, unless it was loaded to stay. The card's lock is held while the voices are taken out and the song is sung, and goes back only once the process has ended; a singer that was loaded to stay holds none between its songs.

For music and voice together, `music.generate` stores the sound it made and leaves the take waiting for its voice, and a `music.sing` job of its own takes it from there. It waits until no other take of the request still needs the music model, so that the two models don't take turns on the card. That job can fail or be cancelled without the take being lost.

### The model

[SoulX-Singer](https://github.com/Soul-AILab/SoulX-Singer) in its voice-changing form, Apache 2.0, with RMVPE for the pitch and Whisper base for the words. Four entries in the model catalog, all with fixed revisions and digests; they are installed under Settings, Models, and run in the `omnix-music` environment.

| Measured 2026-12-28 through the service, at the most | A song of 2.5 minutes | A song of 8 minutes | A song of 2.5 minutes, singer kept |
| --- | --- | --- | --- |
| Time, without taking the voices out | 38 s | 42 s | 13 s, after 13 s to load it |
| Graphics memory | 2.4 GB | 2.6 GB | 3.2 GB (2.5 GB between songs) |
| RAM | 6.0 GB | 6.3 GB | 2.2 GB between songs |
| Commit | 9.5 GB | 9.4 GB | 6.3 GB between songs |

The length makes hardly any difference, because the pitch is read in pieces of a minute and the song is sung phrase by phrase. A song sung by a kept singer is the same, sample for sample, as one sung by a singer loaded for it.

In a run of the same model code outside the service, the sung pitch was within half a semitone of the asked one 95 % of the time.

### On the graphics card

It holds the GPU lock *together* with the voice engine and the others, never alone, and so doesn't move the voice out. While a song is being made it waits, and the music model is asked to leave after its take. It checks free memory with the same margins as the music model (§7). The service says beforehand whether it could sing now, so that no voices are taken out for nothing.

### Whose voice

- **A voice that Omnix made up** can be used freely: that of a song made here from a text, or following only such songs.
- **What followed an uploaded recording counts as that person's voice.** A song that was made to sound like one, or in a style learnt from one, may have come close to its singer. Songs from before 2026-12-28 don't say whom they followed, so each of those that followed anything counts.
- **A voice from an uploaded recording is a person's.** Each time, both forms ask for "This is my own voice, or the voice of somebody who agreed to have it sing this." The server refuses the request without it (`music_voice_not_confirmed`). The version keeps who confirmed it and the wording.
- **It stays a person's** in every version that comes from the recording, and in every song that is sung in it (`voices.py`). Taking the voice from such a song asks again.
- **Omnix can't tell whose voice a recording has.** The confirmation is the owner's word, as it is for uploads.
- Where an engine's licence forbids teaching other models with its songs, a song sung in the voice of one of them can't teach a style either.

### Limits

- The new singer sings what the first one sang: how clear the words are and how the melody goes come from the music model.
- The voice is taken out by a model, so a little of the old singer can stay in the band, above all in the reverb.
- Choirs and second voices come out as one singer.
- The model sings only up to 12 kHz. The breath and hiss above that are kept from the old singer, so that the voice doesn't get dull.
- In the desktop app neither way works, because the audio service that takes the voices out isn't part of it. The forms say so, as on any computer without that service, and a take that was asked for all the same stays as it was made.
