"""A campaign's voices (evolution roadmap EV-13): the narrator and every person who speaks, each heard in a voice.

The cast is presentation, kept outside the campaign document (``omnix_rpg_voice_cast``), so it changes no turn and
no replay. Who is cast: the narrator, and each person the hero has heard (anyone with an exchange in the dialogue's
record) or meets now. How (``auto_cast``): deterministically, seeded by the campaign and the person, among the
castable voices only (``platform/voice/voice_casting.py``, ``match_voices``), the voice whose description shares most words with the
person's lore (their role, their description), and where the castable list has enough, never one already given to
someone in the same scene. The world's author may name voices for its people (a person's ``voice``); a castable one
is kept. A person (or the narrator) with a voice designed for the world (``world_voices``, designed-voices.md) is heard
in it over the author's or an automatic one, and that voice is never given to anyone else of the world automatically. A player who may clone voices (``voice:clone``: the library's own people, not a guest) may choose any voice
in the library for anyone in their campaign (``choose``), as a writer may for a story's parts; anyone else chooses
among the castable voices. The choice wins and is kept while that voice's recording stays the same; a player
who may not use it hears a castable voice in its place, and the choice stays. A voice that is not castable is never cast automatically, and never offered to a guest:
the library is the install's, shared on disk, and its clones are private (``offered_voices``).
"""
from __future__ import annotations

from collections.abc import Iterable, Mapping
from typing import Any

from app.apps.rpg.foundation.core.determinism import rng_seed_from_session_id
from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections, pronouns

NARRATOR = "narrator"

# What a voice's own description says, for somebody whose pronouns are stated.
_SAID_OF_A_VOICE = {pronouns.SHE: " female woman", pronouns.HE: " male man"}


def speakers(document: Mapping[str, Any]) -> list[dict[str, str]]:
    """Who has a voice in the campaign: the narrator, then each person heard or present, with their lore to cast by."""
    simulation = _d(_sections.simulation_state_of(document))
    people = _d(_d(_sections.world_model_of(simulation)).get("npcs"))
    heard = list(_d(_d(simulation.get("dialogue")).get("exchanges")))
    present = [_s(npc) for npc in _l(_d(_sections.present_npc_state_of(simulation)).get("present_npc_ids"))]
    found = [{"speaker_id": NARRATOR, "name": "The narrator", "lore": "storyteller narrator", "voice": ""}]
    for npc_id in dict.fromkeys([*heard, *present]):
        row = _d(people.get(npc_id))
        if row:
            found.append({"speaker_id": str(npc_id), "name": _s(row.get("name")) or str(npc_id),
                          "lore": f"{_s(row.get('role'))} {_s(row.get('description'))}{_SAID_OF_A_VOICE.get(pronouns.of(row), '')}",
                          "voice": _s(row.get("voice"))})
    return found


def auto_cast(campaign_id: str, people: Iterable[Mapping[str, str]], voices: list[dict[str, Any]],
              cast: Mapping[str, Mapping[str, str]]) -> dict[str, dict[str, str]]:
    """The voices for the people not cast yet: the author's where castable, else the best fitting castable voice not
    already heard in the scene, ties broken by a roll seeded by the campaign and the person."""
    from app.platform.voice.contracts import match_voices

    return match_voices(people, voices, cast, _tie_break(campaign_id))


def _tie_break(campaign_id: str) -> Any:
    from app.apps.rpg.foundation.core.determinism import rng_for, stable_sub_index

    seed = rng_seed_from_session_id(campaign_id)
    return lambda speaker: rng_for(seed, 0, "voice_cast", stable_sub_index(speaker)).random


def offered_voices(context: Any) -> list[dict[str, Any]]:
    """The voices this caller may choose by hand: the whole library for one who may clone voices, else the castable
    ones only (a guest never sees, chooses or hears the library's private clones)."""
    from app.platform.voice.contracts import offered_voices as offered

    return offered(getattr(context, "roles", ()) or ())


def cast_for(work: Any, context: Any, campaign_id: str, document: Mapping[str, Any]) -> list[dict[str, Any]]:
    """The campaign's cast as this caller hears it, the people first heard or met since cast now: each speaker with
    their voice. The stored cast is judged against the whole library; a caller who may not use a voice stored for
    someone (``offered_voices``) hears a castable one in its place, and the stored choice stays."""
    from app.platform.voice.contracts import heard_cast, library_voices

    library = library_voices()
    castable = [row for row in library if row["castable"]]
    revisions = {row["voice_id"]: row["revision"] for row in library}
    castable_ids = {row["voice_id"] for row in castable}
    people = speakers(document)
    # A voice gone from the library, or whose recording changed, is no longer this campaign's; nor is one cast
    # automatically that has been taken off the castable list. The player's own choice stays while its voice does.
    stored = work.rpg_voice_cast.cast(context, campaign_id)
    cast = {speaker: row for speaker, row in stored.items()
            if revisions.get(row.get("voice_id", "")) == row.get("voice_revision")
            and (row.get("chosen_by") == "player" or row.get("voice_id") in castable_ids)}
    # The world's designed voices (designed-voices.md): each person's own, over an automatic or the author's voice and
    # under the player's choice (Q-158). No one else of the world is given another's designed voice automatically.
    designed = _world_voices(work, context, document, library)
    fresh = {}
    for person in people:
        speaker, own = person["speaker_id"], designed.get(person["speaker_id"])
        held = cast.get(speaker)
        if own is None or (held is not None and (held.get("chosen_by") == "player" or (
                held.get("voice_id"), held.get("voice_revision")) == (own["voice_id"], own["voice_revision"]))):
            continue
        fresh[speaker] = {**own, "chosen_by": "world"}
    taken = {row["voice_id"] for row in designed.values()}
    fresh.update(auto_cast(campaign_id, people, [row for row in castable if row["voice_id"] not in taken],
                           {**cast, **fresh}))
    for speaker, row in fresh.items():
        # A stale row is replaced only while it is still the one stored, and a speaker with no row yet takes the
        # automatic voice unless the player chose one meanwhile (every spoken sentence reads the cast, so a choice
        # can land during playback). What is stored after is what is returned.
        work.rpg_voice_cast.put(context, campaign_id, speaker, **row, replace=stored.get(speaker))
        cast[speaker] = row
    if fresh:
        cast.update({speaker: row for speaker, row in work.rpg_voice_cast.cast(context, campaign_id).items()
                     if speaker in fresh})
    cast = heard_cast(people, cast, offered_voices(context), _tie_break(campaign_id))
    return [{"speaker_id": person["speaker_id"], "name": person["name"], **cast.get(person["speaker_id"], {})}
            for person in people]


def _world_voices(work: Any, context: Any, document: Mapping[str, Any],
                  library: list[dict[str, Any]]) -> dict[str, dict[str, str]]:
    """The world's designed voices still in the library as made and still castable, by speaker."""
    from app.apps.rpg.session.world_voices import world_of
    from app.platform.voice.contracts import owned_voices

    world_id = world_of(document)
    return owned_voices(work.rpg_world_voices.voices(context, world_id), library) if world_id else {}


def choose(work: Any, context: Any, campaign_id: str, speaker_id: str, voice_id: str,
           document: Mapping[str, Any]) -> dict[str, str] | None:
    """The player's choice of a voice offered to them (``offered_voices``) for someone who speaks in their campaign
    (None: no such voice for them, or no such speaker)."""
    voice = next((row for row in offered_voices(context) if row["voice_id"] == voice_id), None)
    if voice is None or speaker_id not in {row["speaker_id"] for row in speakers(document)}:
        return None
    work.rpg_voice_cast.put(context, campaign_id, speaker_id, voice_id=voice_id, voice_revision=voice["revision"],
                            chosen_by="player")
    return {"voice_id": voice_id, "voice_revision": voice["revision"], "chosen_by": "player"}


__all__ = ["NARRATOR", "auto_cast", "cast_for", "choose", "offered_voices", "speakers"]
