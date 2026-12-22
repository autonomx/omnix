"""Who a person is (docs/rpg/design/real-people.md, 1; Q-131, Q-136): a bio and a personality the rules read.

A person's profile is the world's: an author writes it on the person (``profile``), the population call writes a made
person's, and a job writes the rest from public canon into the world's store, from which it comes into a campaign
once (``PersonProfiled``). The rules read five traits, 1 to 5 (warmth, caution, greed, candour, temper), the topic
phrases of what draws them (``interests``) and the people, groups and places they shield (``shields``, by id). Their
values, manner and bio colour how they talk. A person with no profile yet is read with every trait at 3, and nothing
is recorded for them.

Pure. Profile text is filtered again each time it is read (a secret can come after a profile), by the checks that keep
secrets out of a line.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Mapping

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state.changes import MANNERS, PersonProfiled

TRAITS = ("warmth", "caution", "greed", "candour", "temper")
PLAIN = 3  # a trait no profile gives yet
BIO_MOST, LINE_MOST, PHRASE_MOST, LISTED_MOST = 600, 200, 60, 3
SPOTS = tuple(manner for manner in MANNERS if manner != "plain")  # soft and sore spots (section 4, version 2)
# What a member judges the hero's deeds by (party.md, 2): a closed list the rules read, each held for or against, at
# most three. Values stay talk-only; leanings are never told to a writer by name.
LEANINGS = ("mercy", "honesty", "law", "freedom", "gain", "loyalty", "daring", "caution")
STANCES = ("for", "against")
# Whether a person is open to a romance with the hero (party.md, 10): open, closed (never) or taken (a partner already).
# Authors set it, else the profile writer proposes it; the player never changes it. With no value yet, a person is open.
ROMANCE = ("open", "closed", "taken")
CLOSED_TO = frozenset({"closed", "taken"})
# Whether they will marry, and whether they want children (family.md, sections 6 and 8): their own wishes, apart from
# romance; author first, then the profile writer; none written reads as ``willing``.
MARRIAGE = ("wants", "willing", "for_house", "never")
CHILDREN = ("wants", "willing", "never")
# What each trait at its ends says of a person, for the card and the line's writer: never a number (Q-134).
_WORDS = {
    "warmth": ("Cold to strangers.", "Slow to warm to strangers.", "", "Easy with strangers.", "Open and warm."),
    "caution": ("Reckless.", "Takes chances.", "", "Careful.", "Guarded."),
    "greed": ("Cares little for money.", "", "", "Money matters to them.", "Money matters most to them."),
    "candour": ("Evasive.", "Guarded in what they say.", "", "Speaks plainly.", "Blunt to a fault."),
    "temper": ("Unflappable.", "Slow to anger.", "", "Quick to anger.", "Explosive."),
}


@dataclass(frozen=True)
class Profile:
    """A person as the rules read them. ``known`` is false for one with no profile yet: every trait 3."""

    temperament: dict[str, int] = field(default_factory=lambda: {trait: PLAIN for trait in TRAITS})
    bio: str = ""
    interests: tuple[str, ...] = ()
    values: tuple[str, ...] = ()
    shields: tuple[str, ...] = ()
    manner: str = ""
    wants: str = ""
    soft_spots: tuple[str, ...] = ()
    sore_spots: tuple[str, ...] = ()
    favour_item: str = ""
    leanings: tuple[tuple[str, str], ...] = ()  # (leaning, "for" or "against"), at most three
    leanings_known: bool = False  # written (even as none), so no extension asks for them (party.md, State)
    romance: str = ""  # open, closed or taken; empty when no one has written it yet (read as open)
    marriage: str = ""  # wants, willing, for_house or never; empty read as willing (family.md, 6)
    children: str = ""  # wants, willing or never; empty read as willing (family.md, 8)
    exclusive: bool | None = None  # whether they'd want to be the only one; no value is exclusive (Q-179)
    known: bool = False

    def trait(self, name: str) -> int:
        return int(self.temperament.get(name, PLAIN))


def leanings_from(value: Any) -> tuple[tuple[str, str], ...]:
    """Leanings as the rules keep them: ``{"law": "for", "mercy": "against"}``, names from the closed list only, each
    for or against, at most three (the first ones written)."""
    found = [(name, _s(stance).strip().casefold()) for name, stance in _d(value).items()]
    return tuple((name, stance) for name, stance in found if name in LEANINGS and stance in STANCES)[:LISTED_MOST]


def _texts(value: Any, most: int = LISTED_MOST, length: int = PHRASE_MOST) -> tuple[str, ...]:
    return tuple(dict.fromkeys(_s(row).strip()[:length] for row in _l(value) if _s(row).strip()))[:most]


def _profile_from(raw: Mapping[str, Any]) -> Profile:
    temperament = _d(raw.get("temperament"))
    return Profile(
        temperament={trait: max(1, min(5, int(temperament.get(trait) or PLAIN))) for trait in TRAITS},
        bio=_s(raw.get("bio")).strip()[:BIO_MOST], interests=_texts(raw.get("interests")),
        values=_texts(raw.get("values")), shields=_texts(raw.get("shields"), length=200),
        manner=_s(raw.get("manner")).strip()[:LINE_MOST], wants=_s(raw.get("wants")).strip()[:LINE_MOST],
        soft_spots=tuple(spot for spot in _texts(raw.get("soft_spots")) if spot in SPOTS),
        sore_spots=tuple(spot for spot in _texts(raw.get("sore_spots")) if spot in SPOTS
                         and spot not in _texts(raw.get("soft_spots"))),  # a spot is soft or sore, never both
        favour_item=_s(raw.get("favour_item")), leanings=leanings_from(raw.get("leanings")),
        leanings_known=isinstance(raw.get("leanings"), Mapping), romance=romance_from(raw.get("romance")),
        marriage=_one_of(raw.get("marriage"), MARRIAGE), children=_one_of(raw.get("children"), CHILDREN),
        exclusive=raw.get("exclusive") if isinstance(raw.get("exclusive"), bool) else None, known=True)


def _valid(key: str, value: Any) -> bool:
    """Whether an extended field holds a value the rules keep: leanings an object, romance one of the three,
    exclusive a plain true or false."""
    return (isinstance(value, Mapping) if key == "leanings" else bool(romance_from(value)) if key == "romance"
            else isinstance(value, bool))


def _one_of(value: Any, allowed: tuple[str, ...]) -> str:
    text = _s(value).strip().casefold()
    return text if text in allowed else ""


def marriage_wish(profile: Profile) -> str:
    """Whether they will marry (family.md, 6): ``wants``, ``willing``, ``for_house`` or ``never``."""
    return profile.marriage or "willing"


def children_wish(profile: Profile) -> str:
    """Whether they want children (family.md, 8): ``wants``, ``willing`` or ``never``."""
    return profile.children or "willing"


def romance_from(value: Any) -> str:
    """A profile's ``romance`` as the rules keep it: one of the three values, else none written."""
    text = _s(value).strip().casefold()
    return text if text in ROMANCE else ""


def open_to_romance(profile: Profile) -> bool:
    """Whether a romance with the hero can grow (party.md, 10): not closed, not taken."""
    return profile.romance not in CLOSED_TO


def is_exclusive(profile: Profile) -> bool:
    """Whether they'd want to be the only one: the profile's own value, else yes (Q-179)."""
    return profile.exclusive is not False


def _first_goal(simulation: Mapping[str, Any], npc_id: str) -> str:
    """A made person's want: the goal deepening gave them (their circumstances are the campaign's, section 1)."""
    from app.apps.rpg.rules.aspirations.view import goals_told

    return next((_s(goal.get("summary"))[:LINE_MOST] for goal in goals_told(simulation, npc_id)
                 if _s(goal.get("summary"))), "")


def authored_profile(simulation: Mapping[str, Any], npc_id: str) -> Mapping[str, Any]:
    """The profile the world gives a person itself: an author's, or a made person's (``profile`` on the person)."""
    person = _d(_d(_d(_sections.world_model_of(simulation)).get("npcs")).get(npc_id))
    return _d(person.get("profile"))


def profile_of(simulation: Mapping[str, Any], npc_id: str) -> Profile:
    """Who ``npc_id`` is, as the rules read them: who they were at first (``at_first``), with what events have made of
    them since laid over it, last of all (conduct-and-character.md, section 6)."""
    from app.apps.rpg.rules.character.now import over

    return over(simulation, npc_id, at_first(simulation, npc_id))


def at_first(simulation: Mapping[str, Any], npc_id: str) -> Profile:
    """Who ``npc_id`` was before anything changed them, which is what a written extension adds to: the world's own
    profile, else the one come into the campaign, else every trait at 3 (``known`` false). A made person's want comes
    with their goals when it has none. Fields a profile was written without come from its extension in the campaign
    (``ProfileExtended``); the author's own values always win."""
    held = _d(_d(_sections.npc_profiles_of(simulation)).get(npc_id))
    raw = authored_profile(simulation, npc_id) or held
    if _d(raw.get("temperament")):  # an extension's fields, for those the profile has none of (or none valid)
        raw = {**raw, **{key: held[key] for key in EXTENDED if not _valid(key, raw.get(key)) and key in held}}
    profile = _profile_from(raw) if _d(raw.get("temperament")) else Profile()
    if not authored_profile(simulation, npc_id):  # an author's profile always comes first (Q-695)
        profile = _with_bent(simulation, npc_id, profile)
    if not profile.wants:
        wanted = _first_goal(simulation, npc_id)
        if wanted:
            profile = Profile(**{**profile.__dict__, "wants": wanted})
    return profile


def _with_bent(simulation: Mapping[str, Any], npc_id: str, profile: Profile) -> Profile:
    """Someone whose bent has decided something that happened (undertakings.md, section 4): its five numbers where they
    would have read 3 or a profile was written since, its leaning first. Nobody in ``bents``: as it was."""
    from app.apps.rpg.rules.undertakings.bent import bent_of, on_bent

    if npc_id not in on_bent(simulation):
        return profile
    bent = bent_of(simulation, npc_id)
    leanings = profile.leanings
    if bent.leaning:
        leanings = (bent.leaning, *(row for row in leanings if row[0] != bent.leaning[0]))[:LISTED_MOST]
    return Profile(**{**profile.__dict__, "temperament": dict(bent.temperament), "leanings": leanings})


def has_profile(simulation: Mapping[str, Any], npc_id: str) -> bool:
    """Whether the campaign knows who ``npc_id`` is: authored, made with one, or come in from the store."""
    return bool(_d(authored_profile(simulation, npc_id).get("temperament"))
                or _d(_d(_d(_sections.npc_profiles_of(simulation)).get(npc_id)).get("temperament")))


def checked_profile(raw: Mapping[str, Any], world: Mapping[str, Any], secrets: list[str]) -> tuple[dict[str, Any], str]:
    """A written profile, as the world may keep it, or the reason it may not (``({}, reason)``): every trait 1 to 5,
    lengths capped, whom they shield and the favour they want things of the world, and no secret named anywhere."""
    from app.apps.rpg.rules.secrets import names_a_secret

    temperament = _d(raw.get("temperament"))
    for trait in TRAITS:
        value = temperament.get(trait)
        if not isinstance(value, int) or isinstance(value, bool) or not 1 <= value <= 5:
            return {}, f"trait {trait} is not 1 to 5"
    if not _s(raw.get("bio")).strip():
        return {}, "no bio"
    known = {*_d(world.get("npcs")), *_d(world.get("groups")), *_d(world.get("locations"))}
    shields = [_s(row) for row in _l(raw.get("shields"))[:LISTED_MOST] if _s(row)]
    if any(row not in known for row in shields):
        return {}, "shields names no person, group or place of the world"
    items = {_s(_d(row).get("id")) for row in _l(world.get("items"))}
    favour = _s(raw.get("favour_item"))
    if favour and favour not in items:
        return {}, "favour_item names no item of the world"
    profile = _profile_from({**raw, "shields": shields})
    texts = [profile.bio, profile.manner, profile.wants, *profile.interests, *profile.values]
    if any(names_a_secret(text, secrets) for text in texts if text):
        return {}, "it names a secret"
    return as_record(profile), ""


EXTENDED = ("leanings", "romance", "exclusive")  # the fields a profile may be extended by once written (party.md, State)


def missing_fields(profile: Profile) -> tuple[str, ...]:
    """The fields the rules read that a written profile has none of: its leanings; whether it is open to romance,
    and with it whether they'd want to be the only one (asked only together: an author who set ``romance`` and no
    ``exclusive`` meant the default)."""
    if not profile.known:
        return ()
    return (*(() if profile.leanings_known else ("leanings",)),
            *(() if profile.romance else ("romance", *(() if profile.exclusive is not None else ("exclusive",)))))


def wants_extension(simulation: Mapping[str, Any], npc_id: str) -> bool:
    """Whether a person with a profile was written without a field the rules now read (their leanings, whether
    they're open to romance): an older profile, or an author's who set none. Asked of the writer once, as a
    ``profile_extension``."""
    return bool(missing_fields(profile_of(simulation, npc_id)))


def checked_extension(raw: Mapping[str, Any], wanted: tuple[str, ...] = EXTENDED) -> tuple[dict[str, Any], str]:
    """An extension's answer as the world may keep it, for the ``wanted`` fields: leanings from the closed list, each
    for or against, at most three (none is an answer too); romance one of open, closed or taken; exclusive a plain
    true or false, else left out (no value is exclusive). Or the reason it may not."""
    fields: dict[str, Any] = {}
    if "leanings" in wanted:
        if not isinstance(raw.get("leanings"), Mapping):
            return {}, "no leanings"
        fields["leanings"] = dict(leanings_from(raw.get("leanings")))
    if "romance" in wanted:
        if not romance_from(raw.get("romance")):
            return {}, "romance is not open, closed or taken"
        fields["romance"] = romance_from(raw.get("romance"))
    if "exclusive" in wanted and isinstance(raw.get("exclusive"), bool):
        fields["exclusive"] = raw["exclusive"]
    return fields, ""


def fold_profile_extension(document: Mapping[str, Any], payload: Mapping[str, Any]):
    """The fields a person's profile was written without, from the world's store, into the campaign once
    (``profile_extension``): refused for one not of the world, with no profile, or whose profile has them already
    (an author's values always win)."""
    from app.apps.rpg.foundation.state.changes import ProfileExtended
    from app.apps.rpg.foundation.state.proposals import Folded, refused

    simulation = _d(_sections.simulation_state_of(document))
    npc_id = _s(payload.get("npc_id"))
    if npc_id not in _d(_d(_sections.world_model_of(simulation)).get("npcs")) \
            and npc_id not in _d(_sections.npc_index_of(simulation)):
        return refused(f"no person {npc_id}")
    if not has_profile(simulation, npc_id):
        return refused(f"{npc_id} has no profile to extend")
    wanted = missing_fields(profile_of(simulation, npc_id))
    if not wanted:
        return refused(f"{npc_id}'s profile has every field an extension gives")
    fields, reason = checked_extension(_d(payload.get("fields")), wanted)
    if reason:
        return refused(reason)
    return Folded([ProfileExtended(npc_id=npc_id, fields=fields)])


def as_record(profile: Profile) -> dict[str, Any]:
    """A profile as a campaign or the world's store keeps it."""
    return {key: value for key, value in {
        "bio": profile.bio, "temperament": dict(profile.temperament), "interests": list(profile.interests),
        "values": list(profile.values), "shields": list(profile.shields), "manner": profile.manner,
        "wants": profile.wants, "soft_spots": list(profile.soft_spots), "sore_spots": list(profile.sore_spots),
        "favour_item": profile.favour_item, "romance": profile.romance, "marriage": profile.marriage,
        "children": profile.children}.items() if value} | (
            {"leanings": dict(profile.leanings)} if profile.leanings_known else {}) | (  # none, once asked, is kept
            {"exclusive": profile.exclusive} if profile.exclusive is not None else {})


def trait_word(trait: str, value: int) -> str:
    """One trait in the same words; "" for the middle, of which there is nothing to say."""
    return _WORDS[trait][value - 1] if trait in _WORDS else ""


def in_words(profile: Profile) -> str:
    """The temperament as the card and the line's writer are told it: words, never numbers."""
    return " ".join(words[profile.trait(trait) - 1] for trait, words in _WORDS.items() if words[profile.trait(trait) - 1])


def _wants_hidden(simulation: Mapping[str, Any], npc_id: str) -> bool:
    from app.apps.rpg.rules.aspirations.view import wants_hidden

    return wants_hidden(simulation, npc_id)


def told(simulation: Mapping[str, Any], npc_id: str, secrets: list[str], *,
         profile: Profile | None = None) -> dict[str, Any]:
    """The profile as a line's writer or the card is told it, filtered again (a secret may have come after it):
    its bio, temperament in words, interests, values, manner and want; nothing for one with no profile yet.
    ``profile``: them as they were at first, for whoever writes what their profile lacks."""
    from app.apps.rpg.rules.secrets import sayable

    profile = profile or profile_of(simulation, npc_id)
    if not profile.known:
        return {}
    from app.apps.rpg.rules.belief.telling import person_belief

    return {key: value for key, value in {
        "bio": sayable(profile.bio, secrets), "temperament": in_words(profile),
        "interests": [sayable(row, secrets) for row in profile.interests if sayable(row, secrets)],
        "values": [sayable(row, secrets) for row in profile.values if sayable(row, secrets)],
        "manner": sayable(profile.manner, secrets),
        # what an author marked they want from life stays out until the hero knows it (npc-lives.md, section 8)
        "wants": "" if _wants_hidden(simulation, npc_id) else sayable(profile.wants, secrets),
        # what they hold, by name and in words (belief-and-culture.md, sections 4 and 14): never a creed's secret
        **{key: sayable(value, secrets) for key, value in person_belief(simulation, npc_id).items()}}.items()
        if value}


def fold_person_profile(document: Mapping[str, Any], payload: Mapping[str, Any]):
    """A person's profile from the world's store, into the campaign once (``person_profile``): refused when they have
    one already, are not of the world, or it does not pass the checks (it is checked again here, against the
    campaign's own secrets)."""
    from app.apps.rpg.foundation.state.proposals import Folded, refused
    from app.apps.rpg.rules.contracts import secrets_held

    simulation = _d(_sections.simulation_state_of(document))
    world = _d(_sections.world_model_of(simulation))
    npc_id = _s(payload.get("npc_id"))
    if npc_id not in _d(world.get("npcs")) and npc_id not in _d(_sections.npc_index_of(simulation)):
        return refused(f"no person {npc_id}")
    if has_profile(simulation, npc_id):
        return refused(f"{npc_id} has a profile")
    # A profile is written once for the world and read by each of its campaigns: whom it shields or the favour it
    # wants, when this campaign has no such id (another campaign's invention), is left out, never the whole profile.
    from app.apps.rpg.rules.undertakings.bent import folded

    raw = folded(simulation, npc_id, _d(payload.get("profile")))  # a kept bent's numbers, here (Q-695)
    known = {*_d(world.get("npcs")), *_d(world.get("groups")), *_d(world.get("locations"))}
    items = {_s(_d(row).get("id")) for row in _l(world.get("items"))}
    raw = {**raw, "shields": [_s(row) for row in _l(raw.get("shields")) if _s(row) in known],
           "favour_item": _s(raw.get("favour_item")) if _s(raw.get("favour_item")) in items else ""}
    profile, reason = checked_profile(raw, world, list(secrets_held(world.get("npcs"))))
    if reason:
        return refused(reason)
    return Folded([PersonProfiled(npc_id=npc_id, profile=profile, provenance="generated")])


__all__ = ["CHILDREN", "CLOSED_TO", "EXTENDED", "MARRIAGE", "children_wish", "marriage_wish", "LEANINGS", "LISTED_MOST", "PLAIN", "ROMANCE", "SPOTS", "STANCES", "TRAITS", "Profile",
           "as_record", "authored_profile", "checked_extension", "checked_profile", "fold_person_profile",
           "fold_profile_extension", "has_profile", "in_words", "is_exclusive", "leanings_from", "missing_fields",
           "open_to_romance", "profile_of", "romance_from", "told", "wants_extension"]
