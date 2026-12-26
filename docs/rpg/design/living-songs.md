# Songs of the world: made by its people, sung again, and changed on the way

**Status:** proposal, 2026-12-26, from the owner's ideas of that day. Not reviewed, not built. Q-1116 to Q-1126 are open
(section 10). It goes on from [music.md](music.md), which stands as built, and asks Q-1115 again, as that answer foresaw.

**The heart of it: a song is a thing in the world with a name, a maker and a source.** The engine knows that *The Last
Night of the Flagon* exists, what it is about, who made it and which towns sing it. Whether anyone has had its sound made
is another matter. People can remember, ask for and argue about a song nobody has rendered yet.

## 0. What there is

| Wanted | Today |
|---|---|
| Words from verified events only | A song about the hero's own deed, from what its chronicle row says (`session/campaign_songs.py`) |
| The model writes, the music engine sings, the result is kept | The same: a draft, one take, a compact copy that is the campaign's |
| Sung in the world | In an inn of an evening, from the day after it was asked for; heard in the journal |
| A song's own identity, makers, spread, variants | Nothing. The song is a table row no rule reads, and changes nothing in the game |
| How a story travels and blurs | Built for news: a word, its transmissions over open routes, and a settlement's telling by band (`here`, `near`, `far`, `distant`; news-and-reputation.md, 4 and 5) |
| A people's own ways | Cultures with languages, feasts and customs (belief-and-culture.md); no music |
| Who lost whom, who loves whom | Kin, ties, grief and great events (family.md, social-life.md, conduct-and-character.md) |

So the travelling and the changing need no new machinery. **A song travels as word does.**

## 1. What the player meets

- **A bard at the inn** sings of a famous person of the region, or of what happened there. The words are true to what that
  town has heard, which may be less than the player knows.
- **A company on the road or in a camp** has its marching song: a battle lost, a commander, the country they left.
- **A people's own songs** sound like that people. A road town and the northfolk don't share a sound.
- **Somebody's own song**, for a companion who died, a love that ended, a journey survived. Its maker sings it, to
  people they are close to.
- **The same song elsewhere.** Weeks later, three towns away, another singer has it: the name of the hero gone, four
  brigands become a dozen. The player can say so, or let it stand.
- **The journal's *Songs* page:** each song heard, who made it, what it is about, where it was heard and in which
  version, with *Play* where it has a sound.

## 2. The song

A bounded section of the campaign's document, `songs`:

`{id, title, kind, source, maker, made_day, made_at, culture, mood, verses, versions}`

- `kind`: `ballad`, `march`, `folk`, `personal`.
- `source`: exactly one word, chronicle row, history entry or great event, by id. **No source, no song.**
- `verses`: which of the source's facts each verse uses. It is what code can check, and what a variant leaves out.
- `versions`: at most four, each `{band, arrangement, text_id, asset}`.

The words themselves and the sound are kept outside the document (`omnix_rpg_campaign_songs`, extended), so a campaign
doesn't grow by its lyrics.

A world may bring songs of its own (`songs` in the bundle, with authored words and, where the author made them, their
sound). These are the folk songs a campaign starts with.

## 3. Who makes one, and when

Code decides, once a day in the world's tick, with seeded rolls named by purpose, and at most **one new song a week**
in a campaign (Q-1118):

| Kind | Maker | From |
|---|---|---|
| Ballad | Somebody whose work or talent is singing, else an innkeeper | A word of weight 3 or more known in their settlement |
| March | A soldier, guard or caravan hand | A battle, a siege or a death their side saw |
| Personal | The person themselves | A death, a parting or a rescue in their own great events |
| Folk | Nobody: authored, or a ballad that has been sung in three settlements for a year (section 5) | Its first source |

A secret is never a source. A personal song uses only what its maker knows, and is sung only to those who may be told.
An offence nobody has named the hero for stays without a song, as now.

## 4. The words

1. Code hands over the facts of the source as the maker knows them, with the names that may be used, the kind, the
   culture and the mood.
2. The chat model writes the verses, saying which fact each one rests on.
3. Code checks them: every name was handed over, no secret, no fact outside the list. What fails is written again with the
   reason. A song that fails twice isn't made.

Poetry may exaggerate, and code can't judge a metaphor. So the check is on names, numbers and events. What a song says is
**never evidence**: it makes a fact known only as a telling would, by its band.

## 5. Spreading and changing

- Singing a song where others hear it is a transmission of its source, by the one maker, under the source's own id. The
  song's place in a settlement is read from it: known from the day it arrives.
- A settlement sings **the version of its band**. `here` and `near`: as made. `far`: the hero described unless known
  there, numbers one step bigger. `distant`: the act alone, the names gone. The four bands are the most versions a song
  can have, so it can't branch without end.
- A changed version is **the same words with only the affected verses written again**, so it is recognisably the same song.
- **Folklore:** sung in three settlements and a year old, it belongs to nobody. Its maker's name is no longer told, and
  the culture's list has it.
- The hero can correct a singer, praise a song, ask for it, or have it banned where they rule. These are asks the
  dialogue plan already knows how to weigh.

## 6. The sound

**Playing never makes a sound be made** (Q-1109 stands). A song has words the moment it exists. Its sound is made when

- the player presses *Hear it* on the song, or
- *Settings* has **Make songs while I'm away** on (off by default), which makes one at a time when Omnix has been quiet,
  through the queue and rules the Music Studio has already.

Until there is a sound, the narrator tells of the singing and the words can be read.

**Versions share a melody.** The first sound is made from the words. A changed version, or another arrangement (quiet and
acoustic, a march, a choir, a mournful instrumental), is made as a **cover of that first sound**, which keeps the tune and
takes new words and style. The Music Studio has that operation; how well a tune survives four covers is to be heard first.

**Culture gives the style:** an authored line per culture (instruments, tempo, manner of singing), by default from its
era and lands. It is world data and never names a real artist.

A singer's voice can't be a given character's: the engine has no way to say whose voice sings. The same person may sound
different from song to song.

## 7. Does it change anything?

Little, and by rules that exist: a hero's deed sung in a town is heard there as word, so it counts towards what that
place knows of them (`reputation.py` reads it already). A personal song sung to someone it is about is a moment between
the two (`rules/social`). It moves nothing else.

## 8. Limits

Forty songs in a campaign, folk songs included. The oldest that nobody sings and the hero never heard goes first. One
sound at a time. A sound is a compact copy, about 2.4 MB for two minutes.

## 9. Build order

1. **Songs as things:** the section, its document version and upgrade; authored songs in a world; the journal's page;
   the deed ballad of music.md moved onto it.
2. **Spread:** transmissions, versions by band, folklore.
3. **Makers:** bards and soldiers, then personal songs.
4. **Sound:** *Hear it*, covers for versions and arrangements, a culture's style. First an hour's trial of covers of covers.
5. **Asks:** requesting, correcting, praising.

Each step stands alone. After step 1 and 2 the feature is worth having without another sound made.

## 10. Questions

| Question | Recommended |
|---|---|
| **Q-1116** Are songs part of the campaign, with rules reading them? It revises Q-1115 | Yes. Without it they can't be remembered or spread |
| **Q-1117** May people of the world make songs unasked? It revises Q-1114 for the words, not the sound | Yes, words only |
| **Q-1118** How often? | At most one new song a week in a campaign |
| **Q-1119** Do songs travel by the word system, or by singers' own journeys? | By word. Singers who travel can come later |
| **Q-1120** May a song tell something untrue? | Only as a telling blurs it: by band. A song made to lie is `tales.py`'s business and a later step |
| **Q-1121** Do variants keep the melody? | Yes, as covers of the first sound, if the trial says the tune holds |
| **Q-1122** Is sound made only when pressed, or also while Omnix is quiet? | Pressed; the other as a setting, off |
| **Q-1123** Does a sung deed count towards reputation? | Yes, exactly as the same word told aloud, never twice |
| **Q-1124** May the hero make songs? | Later, with a trade of its own |
| **Q-1125** Do the three shipped worlds get songs of their own? | Yes, four each, words by Claude for the owner's review |
| **Q-1126** Is it one plan with "a bard as a person with a trade"? | Yes for who sings. Paying for silence waits |

## 11. Tests

A source for every song; a secret or an unheard event never in one; the names and numbers check; a version per band and no
fifth; the same campaign and seed giving the same songs; the goldens unchanged for a world without them until the first
week has passed; a rewind taking away a song whose source is gone; the bundle's round trip; no model or music call on the
turn's path.
