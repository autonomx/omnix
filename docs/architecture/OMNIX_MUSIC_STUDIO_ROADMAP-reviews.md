# Reviews of Omnix Music Studio — Plan & Roadmap

What each review of [the plan](OMNIX_MUSIC_STUDIO_ROADMAP.md) by the review loop found, and what was done about it. The plan alone says what is to be built. Section numbers are the plan's, as the draft that was read had them. The two outside reviews of revisions 1 and 2 are in the plan's §14.

The owner asked for the agent's review, so Codex was not run.

## Third draft, 2026-12-25

**Claude agent review, round 1 (2026-12-25).** Verdict: not satisfied, for two blocking and nine major points. It read the code and ran nothing. Every point was checked in the code and holds.

| Review point | Fourth draft |
|---|---|
| A1-1, blocking. The voice engine can't be parked today, and the plan has no states for it | Taken: §7 has the turn step by step, a state table, a failure table, and one function through which every voice load goes |
| A1-2, blocking. "Unmeasured counts as not fitting" would stop voice, chat and images from running together as they do now | Taken: the shared memory budget is gone. Music alone takes a machine-wide lock; the others run beside each other as today (§7) |
| A1-3, major. Reading aloud counts as live in the code, though the plan ranks it below a call | Taken: §7 "Spoken replies", a `purpose` field, and Q-M10 for the owner |
| A1-4, major. No rules for a call during a load, for idle loaded music, for an expired lock | Taken: the state table; the lock is the operating system's and can't expire; the call is looked for again before loading and before each take |
| A1-5, major. Portraits, speech helpers, separation, other voice engines and the in-process voice are missing | Taken: the table of who asks music to leave (§7) |
| A1-6, major. How the budget works isn't said | Taken by removing it |
| A1-7, major. Idle models, and refusing against waiting, contradict each other | Taken: idle models are asked to unload; the failure table says what waits and what fails |
| A1-8, major. The engine can't stop at a progress step | Taken: cancelling ends the process (§3, §5) |
| A1-9, major. A worker crash starts the same run twice | Taken: one job for each take, runs found by key (§5, §8) |
| A1-10, major. No joining rules for Continue and Add an intro | Taken: the table by tool, the join point, the test for "unchanged" (§6) |
| A1-11, major. Lyrics and regions of a new version are undefined | Taken: "Lyrics and times after an edit" (§6) |
| A1-12, minor. What submitting and keeping do | Taken (§8) |
| A1-13, minor. Gaps in phase 0; "only the engine changes" isn't supported; 9 of 12 ties tools together | Taken (§10). The 9 of 12 is a mark the owner agreed to, so it is Q-M11 |
| A1-14, minor. Cloud compose file, modules on by default, lists to widen, free RAM, the unused planner | Taken (§4, §7, §9, §11) |

Found while checking, beyond the review:

- `omnix_tts_swap_state.engine` is free text, so a music turn needs no change to that table's shape.
- A lossless 3-minute song in 24 bits is 30 to 40 MB, not 20 to 35.

It didn't run the engine or any service. Memory needs and times are still for phase 0.

## Fourth draft, 2026-12-25

**Claude agent review, round 2 (2026-12-25).** Verdict: not satisfied, for nine major points; none blocking. All points of round 1 are closed. It read the code and ran nothing. Every point holds.

| Review point | Fifth draft |
|---|---|
| A2-1, major. Whether the voice engine takes the lock is contradictory | Taken: it never takes it to speak, takes it together with others to load, and uses the turn's lock when it was parked. `/leave` tells it which case applies (§7) |
| A2-2, major. An image model unloaded for music doesn't come back | Taken: the image service remembers it and loads it for the next picture |
| A2-3, major. Too little memory parks and restores the voice every 30 seconds | Taken: everything that could be freed is added up first; if that isn't enough nothing is moved |
| A2-4, major. A failed restore blocks others, a picture can take the voice's room, waiting songs are failed | Taken: the lock is kept 5 minutes at most, the restore can ask idle models to unload, songs stay queued |
| A2-5, major. Music waiting behind an hour's work blocks every picture | Taken: the door is replaced by a sign that comes down after 2 minutes, and `/turn` answers at once |
| A2-6, major. The RPG's and Storyteller's speech counts as a call | Taken: a table of `purpose` by kind of speech; Q-M10 now asks about all three |
| A2-7, major. Helpers that refuse at once make dubbing and watermarked renders fail | Taken: jobs step back without using up an attempt; the speech watermark runs on the CPU meanwhile |
| A2-8, major. Nothing shows whether every service takes the lock | Taken: each reports it in `/health`; music doesn't start otherwise |
| A2-9, major. A redo at the end of a song can always fail, since the engine rounds down to 40 ms | Taken: padding, widening to whole blocks, cutting back (§6) |
| A2-10, minor. Interrupted runs, "collected", and where the controller runs | Taken (§5, §7) |
| A2-11, minor. `LockFileEx`, order of waiting, the image job's own limit | Taken. Nobody waits inside a request any more, so the limits no longer meet |
| A2-12, minor. Small cases in joining and lyrics | Taken (§6) |
| A2-13, minor. Small cases in keeping | Taken (§8) |
| A2-14, minor. RAM margin, a call without a lease, no controller without the voice service, late memory after unloading | Taken (§7) |

Found while checking, beyond the review:

- The voice service knows itself when it speaks, so the controller can read that from `/health` and the RPG and Storyteller need no lease.
- `PCM16` streaming has more callers than the review named; the plan names them by kind.

It didn't read the audio encoder's code in `diffusers`. The padding makes its rounding harmless either way.

## Fifth draft, 2026-12-25

**Claude agent review, round 3 (2026-12-25).** Verdict: not satisfied, for one major point; none blocking. All points of round 2 are closed. It read the code and ran nothing. Every point holds.

| Review point | Sixth draft |
|---|---|
| A3-1, major. Audiobooks are voice jobs the rules don't know: a waiting song stops them, they can starve, previews fail | Taken: song requests are kept apart, chapters and previews step back, `purpose` has a value `job`, songs and chapters take turns (§4, §7, §12). New question Q-M12 |
| A3-2, minor. A turn that waits for the lock holds up voice swaps | Taken: a job that asks for another voice engine closes a waiting turn |
| A3-3, minor. Behind a long job the sign is up two minutes out of three | Taken: tries come further apart, and on-screen requests ignore the sign |
| A3-4, minor. The speech-recognition service is missing in §4 | Taken |
| A3-5, minor. A job with two GPU steps can repeat the first for ever | Taken, in another way: the worker holds the lock for all its steps. Ignoring the sign alone would leave a gap between the steps |
| A3-6, minor. A call whose lease couldn't be written | Taken: a call's last request to speak counts for 3 minutes |
| A3-7, minor. No controller, no voice for replies | Taken: once music has let go, any request loads the voice |
| A3-8, minor. Many records from stepping back | Taken, with 20 seconds instead of 30, which stays inside the 30 seconds that music keeps away |
| Simpler: one idle time, no 30-minute failure, build only the path phase 0 calls for | Taken, all three |

Found while checking, beyond the review:

- Waiting for a chapter to finish while holding the lock would have blocked pictures. The controller now waits for it before it asks for the lock.

It didn't check real load times, `LockFileEx`, memory figures or the web code.

## Sixth draft, 2026-12-25

**Claude agent review, round 4 (2026-12-25).** Verdict: not satisfied, for two major points, both in the new step 3 of §7; none blocking. All points of round 3 are closed. It read the code and ran nothing. Every point holds.

| Review point | Seventh draft |
|---|---|
| A4-1, major. A held-back preview, the running chapter and the controller can wait for each other for ever | Taken: only new chapters are held back at first; other voice jobs run. Later ones are claimed and put back, never left in the queue |
| A4-2, major. The 3 quiet minutes aren't checked again before parking | Taken: checked again just before, and speech closes a turn that hasn't parked the voice yet |
| A4-3, minor. §4 gives voice jobs another condition than step 3 | Taken |
| A4-4, minor. A dead turn holds back chapters | Taken |
| A4-5, minor. The reasons for closing a waiting turn are incomplete | Taken: one rule for all steps before parking |
| A4-6, minor. "Has had its go" has no end | Taken: 2 minutes |
| A4-7, minor. Only the workers need to look at the sign | Taken. The message to the service goes away |
| A4-8, minor. Under what load XL has to fit beside the voice | Taken |

Checked in the code: `_render_claimed` waits, renewing its lease, while a job of a higher voice class is queued (`render_service.py:40`, `:580-605`), and `SwapState.idle` ignores an expired lease. The deadlock was read, not reproduced.

## Seventh draft, 2026-12-25

**Claude agent review, round 5 (2026-12-25).** Verdict: **satisfied**; no blocking or major point open, seven minor ones. All points of round 4 are closed. It read the whole plan from start to end, walked every step of a turn in both ways, and ran nothing.

| Review point | Eighth draft |
|---|---|
| A5-1, minor. Phase 0 doesn't measure the longest song, or music beside voice and chat model together | Taken (§10 steps 2 and 5, §5). No song longer than the longest one measured is offered |
| A5-2, minor. Do jobs that speak step back when music fits beside the voice? | Taken: only while the voice is parked or about to be |
| A5-3, minor. What happens when the last check before parking fails | Taken: the turn is closed |
| A5-4, minor. "Make it now" against the checks | Taken |
| A5-5, minor. Who asks again for a reply while the voice is coming back | Taken: the page |
| A5-6, minor. The audiobook's own check makes music leave | Taken: a check that can go without an answer doesn't ask |
| A5-7, minor. `music.analyze` needs a turn too | Taken |

It didn't check real load times and memory, `LockFileEx`, the engine in a Windows Job Object, or the licences again. Those are for phase 0 and the build.

## Eighth draft, 2026-12-25

**Claude agent review, round 6 (2026-12-25).** Verdict: **satisfied**. It read only the seven edits and what touches them. All points of round 5 are closed. The review was the agent's alone, as the owner asked; Codex wasn't run.

| Review point | Ninth draft |
|---|---|
| A6-1, minor. Uploads, Continue and the safety mark don't follow the measured longest length | Taken as suggested (§5, §9, §10) |

Beyond the review: §4 now names the two files that carry the field for a check that can go without an answer. No reviewer has read these last changes.
