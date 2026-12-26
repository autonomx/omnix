# Music and songs: the world has a sound

**Status:** plan and build, 2026-12-25, on branch `music-studio`. Phase 2 of the
[Music Studio's plan](../../architecture/OMNIX_MUSIC_STUDIO_ROADMAP.md) (section 11), which the owner approved with "music and songs in
the RPG later" and "go with recommended for all decisions". Q-1107 to Q-1115 are decided that way (section 9).

**The heart of it: a world brings its own music, and the game picks the piece that fits where the story stands.** It is
quiet under the voices, it never holds up a turn, and a world without music is as silent as it is today. In an inn at
evening somebody sings, and one evening the song can be about what you did.

## 1. What the player hears

- **On the title screen**, the world's theme, from the first click or key on.
- **In play**, the music of the place: a town's by day, the inn's, open country, harsh land, under the ground, the
  night. When a fight begins the fight's music takes over within a second, and a boss has its own. A hero who falls hears
  the quiet piece for it.
- **Between places** the music changes slowly, one piece fading into the next. The same cue goes on playing across
  turns; a new turn doesn't start it again.
- **Under voices** it is lowered while the narrator, a character or a passer-by speaks, and comes back afterwards.
- **In an inn, in the evening or at night**, a song is sung now and then in place of the inn's music: one of the
  world's own, or yours (section 5).

*Settings* has **Music**: off, quiet, medium or loud. It is kept on this device and holds at once. No turn is taken. The title
screen, which has no settings, has a small switch of its own while its theme plays.

## 2. Cues

A cue is one word from a closed list, chosen by code from the saved campaign (`rules/places/music.py`, pure):

| Cue | When |
|---|---|
| `title` | The title screen |
| `boss` | A fight with a boss in it, still standing |
| `fight` | Any other fight |
| `fallen` | The campaign has ended with the hero's defeat |
| `song` | The hero is in an inn, it is evening or night, and nobody fights |
| `inn` | Indoors, where lodging, meals or drink are offered |
| `deep` | Under the ground, or in a ruin |
| `harsh` | Desert, snow, volcanic ground, high mountains, swamp; or a storm overhead |
| `night` | Out of doors by night |
| `town` | A street, or any other room |
| `wilds` | Everywhere else |

The rule answers **candidates, best first**, since a world may not have a piece for each: `boss, fight`; `song, inn, town`;
`deep, harsh, wilds`; `night, town, wilds`. The first the world has is played. Three limits:

- **A fight never falls back to calm music.** Without a piece for it there is silence.
- `fallen` and `title` have no substitute either.
- `song` is an evening's extra: it is sung once, then the next candidate plays, and it is sung again after a rest
  (section 6).

The candidates are in the player's view of the campaign, beside the scene (`session.scene.music`), so they come with the turn
that changed them. They say nothing the scene doesn't: whether a boss is a boss is shown by its frame already.

## 3. A world's pieces

A world has at most **three pieces for each cue** and **sixteen songs**, each at most **four minutes**, and all of them
together at most **64 MB** (Q-1110). Each is a **compact copy** (MP3, 160 kbit/s) of a version from the Music Studio's
library. A two-minute piece is about 2.4 MB. The studio's own version isn't touched, and a world keeps its copy when the
song is deleted there.

They are kept in the world's metadata, under `music`:

```
{"pieces": [{"id", "cue", "title", "asset_id", "seconds", "bytes", "made_with"}]}
```

Only the routes of section 4 write that key (`RESERVED_WORLD_METADATA_KEYS`). It is the world's, like its scenery, and
never in a campaign's document, a revision's content or a prompt: a new piece is heard in running campaigns too, without
a turn. With several pieces for a cue, the player's page picks one and doesn't take the same twice in a row. That choice
changes nothing in the game, so it needs no seed.

**A bundle carries them.** `WorldBundleAsset` allows `music` beside `image` (MP3 only), with the same checksums and
paths, and the import checks the same limits. A world with music exports as **bundle version 9**, which an older install
refuses instead of dropping the music without a word. What is still being made (`music.asked`, the requests of section 4)
stays with its author. As with everything else in a world's metadata, taking over an update of an installed world keeps the
music it has.

**Installed from somebody else,** a bundle's audio is data that the browser's own decoder plays. It is served as
`audio/mpeg`, never as a page, and the import refuses a file that isn't an MP3 from its first bytes.

## 4. World Forge: *Music*

A section of World Lore beside *Scenery*, with a row for each cue: what it is for, its pieces with *Play* and
*Remove*, and two ways to add one:

- **Choose from your library** shows the Music Studio's songs. The current version is copied.
- **Make one** opens the words that describe it, filled in from the cue and the world's art style (a table in code, no
  model), which the author can change. It sends an ordinary request to the Music Studio: instrumental, a minute and a
  half, two takes, in a project with the world's name. The author hears the takes on the same row and uses one.
  Nothing is made without that press, and nothing is made while a turn waits.

Where Music isn't installed or can't make songs here, the row says so and *Make one* is left out. The pieces a world
already has go on playing.

An archived world, and one that isn't the author's to change, can't be changed (`require_world_writable`).

The RPG reaches Music only through `app.platform.music.contracts` (ADR-0016), which gives it whether songs can
be made, a request (ask, read, make it now, put away), keeping a take, a version's sound as a compact file, the library's
songs, and a song's draft.

## 5. A ballad about what you did

In the journal's *Chronicle*, a row that tells of the hero's own deed has **Have a song made of it**, when songs can be
made. An offence nobody has named the hero for has no button: no one could sing of it. Then, in the background:

1. The chat model writes the words, through the Music Studio's own song draft, from **what the chronicle's row says**, the
   hero's name, the place and the season. Nothing the hero doesn't know is in a row they can see, so nothing secret goes
   into the song.
2. The Music Studio makes one take, two minutes, sung.
3. Its compact copy belongs to the campaign.

**It is sung at an inn on a later evening than the day it was asked for** (Q-1113), before the world's own songs. The
player can also hear it in the journal at any time, read its words, and remove it.

The song is a picture of the deed, not an event: nobody's opinion changes by it and no turn is taken. A campaign can have
ten. One is made at a time. If the words or the sound can't be made, the journal says why, with *Try again*.

It is kept in a table of its own, `omnix_rpg_campaign_songs` (migration 0244): the deed's line and day, the words, the
state (`writing`, `making`, `ready`, `failed`), the draft's and the request's ids, and the copy's asset. What a step
answered is read when the page asks, and moves the row on. Each step is asked for under the song's own key, and a row
moves only from the state and attempt it was read with, so two tabs make one song.

A rewind doesn't take a song away: it stays in the journal, and an inn sings it only while its deed is on the campaign's
present line of events.

A campaign's rows go with it when it is deleted for good (the sound's file is left to the asset store). An exported campaign doesn't carry its songs; they can be
exported from the Music Studio.

## 6. Playing it

`web/src/features/rpg/sceneMusic/`, with the player itself in `web/src/shared/musicPlayer.ts` because the Storyteller uses it
too: one player for the RPG's pages, two audio elements that fade into each other. Its clock and
its audio elements are injected, so that its tests need neither.

- The browser lets a page make sound only after a click or key. Until then the player waits, without an error.
- A cue's change fades over two seconds; to and from a fight, over half a second.
- A piece loops, or alternates with the cue's others.
- A song is sung once. Then the inn's music plays for four minutes of real time, and the next song follows.
- While something is spoken (the narrator, a character, chatter, a live call), the music is at a quarter of its loudness.
- When the tab is hidden for a minute, it fades out, and it returns with the tab. Leaving the RPG stops it.
- What can't be played is left out until the page is loaded again, and the next candidate is taken.
- Reduced motion doesn't change it. A screen reader isn't told of a change of music.

## 7. What it doesn't touch

No model reads or writes a cue. No turn waits for music or fails by it. The document has no new field and its version stays.
The game never asks the Music Studio for anything by itself.

## 8. Tests

- The rule: each cue from a small document, the order of candidates, that a fight never answers a calm cue, that every
  ground and every cue is covered.
- The world's pieces: limits, whole-list writes under the world's lock, an archived world, a missing Music module, the
  copy's size.
- Bundle: a world with music goes out as version 9 and comes back with new ids and the same bytes; a file that isn't an
  MP3, one too large and one too many are refused; a world without music exports as before, byte for byte.
- The ballad: only a deed the hero knows and did; the steps, each failure, two tabs; it isn't sung on the day itself.
- The player: fades, ducking, the song's turn, silence for a missing piece, waiting for the first click.
- Goldens: the player's view gets one new key.

## 9. Decisions

| Question | Decided |
|---|---|
| **Q-1107** Who chooses the music of a moment? | Code, from the saved campaign, from a closed list. A model could only choose late, and differently each time |
| **Q-1108** What when a world has no piece for a moment? | The next best cue, and silence where none fits. A fight never gets calm music |
| **Q-1109** Where does a world's music come from? | Its author makes it or chooses it in World Forge, ahead of time. Nothing is generated by playing |
| **Q-1110** How much may a world carry? | Three pieces a cue, sixteen songs, four minutes each, 64 MB together, as compact copies |
| **Q-1111** Do running campaigns get a world's new music? | Yes, at once, as with scenery |
| **Q-1112** Is music on by default? | Yes, at a third of full loudness, with an off switch; a world without any is silent |
| **Q-1113** When is a ballad sung? | From the first evening after the day it was asked for, at any inn, so it feels as if it had travelled |
| **Q-1114** May a ballad be made by itself, when a great deed is done? | No, only when the player asks. It uses the graphics card for a minute and the chat model once |
| **Q-1115** Does a song change anything in the game? | No. A song people know could spread word of a deed; that would be a rule of its own, to be asked for separately |

## 10. Out of scope

- Sound effects and the sounds of a place (rain, a crowd).
- Music that follows single blows in a fight.
- A bard as a person with a trade, paid to sing or to be silent.
- Hymns and work songs at their own places. They can be put among the inn's songs today.
