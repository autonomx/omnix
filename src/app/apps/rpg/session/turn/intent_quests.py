"""What a line says of the hero's quests that the model's reading missed: a quest of the log given up, set aside or
taken up again by its title, and what somebody spoken to can tell of, named in the line itself (dynamic-quests.md, 7;
deep-quests.md, 3). Read by ``session/turn/intent.py`` after the model has answered."""
from __future__ import annotations

import re
from collections.abc import Mapping
from dataclasses import replace
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.rules.dialogue.asks import payable_asks
from app.apps.rpg.rules.intent.reading import IntentCandidate, ReadingSlots, SceneEntity, SceneView
from app.apps.rpg.rules.contracts import only_the_try_is_left
from app.apps.rpg.rules.quest.marks import TALKED_ROUND, open_ways, way_row
from app.apps.rpg.rules.quest.progress import asked_here
from app.apps.rpg.rules.secrets import meaning_words

# What is left of a line that manages a quest when its title is taken out, by what it does to it. Each alone.
_MANAGES = (
    ("abandon", re.compile(r"(?:abandon|drop|quit|give up(?: on)?|walk away from|let go of) _")),
    ("inactive", re.compile(r"(?:set|put|leave) (?:_ aside|aside _)")),
    ("active", re.compile(r"(?:take|pick) (?:_ (?:back )?up|(?:back )?up _)|resume _|(?:go back|return) to _")),
)
_AROUND = re.compile(r"\b(?:i|i'll|i'm going to|i will|i want to|i'd like to|please|the|my|quest|job|gig|called|again|for now|for later)\b")
# The player's own log, looked into: every other game calls it a journal.
_LOG_OPENED = re.compile(r"(?:i )?(?:check|open|read|look (?:at|in|into|through)|consult|show(?: me)?|review) "
                         r"(?:my|the) (?P<book>(?:quest )?(?:journal|log)|quests)(?: again)?")
# A question about one of them that names nobody and nothing else: "What do I have to do for Old Debts?"
_LOG_ASKED = re.compile(r"(?:what|what's|whats|where|who|how)(?: (?:do|does|is|are|am|should|must|can|have|has|need|needs|to|for|in|"
                        r"with|about|next|go|find|finish|start|complete|left|still|now|want|wants|ask|asks|of|me|supposed|on|get|"
                        r"done|see|going|it|about|there))* _(?: (?:now|next|again|about|need|needs|ask|asks|want|wants|of|me|to|do|done|left|still))*")
_MATTERS_MOST = 2
_BOUGHT = re.compile(r"\b(?:buy|buying|purchase|pay(?:ing)?\b.*\bfor)\b", re.I)

_LOG_TOLD = IntentCandidate(family="status", confidence=1.0, reason="model_reading", asks=True,
                            slots=ReadingSlots(status=("quests",)))


_TITLE_GOES_ON = re.compile(r" (?:of|at|in|on|under|over|beneath|behind|from|with|for|and|to|that|who) ")


def _called(title: str, said: str) -> str:
    """How a line calls a quest: by its whole title, or by what comes before the title goes on, two words of it at least
    ("What is left to do for The Winter Vigil?", of "The Winter Vigil of Saint Lull", told of the hero's skill Vigil)."""
    bare, short = (re.sub(r"^(?:the|an?) ", "", name) for name in (title, _TITLE_GOES_ON.split(title)[0]))
    return next((name for name in (title, *(name for name in (bare, short) if " " in name)) if name and name in said), "")


def _for_the_quest(called: str, title: str, said: str) -> bool:
    """Its short name may be the thing it is about ("I drop the winter vigil"): it is the quest's where the line calls it
    one, or where nothing but the title's own article is left out ("I drop Empty Shift", but "I drop my stone idol")."""
    name = re.escape(called)
    if re.search(rf"\b{name} (?:quest|job|gig|contract)\b|\b(?:quest|job|gig|contract)(?: called)? (?:the )?{name}\b", said):
        return True
    return title.split(" ", 1)[-1] == called and not re.search(rf"\b(?:the|an?|my|our|his|her|their|this|that) {name}\b", said)


def _plain(text: str) -> str:
    return " ".join(re.findall(r"[^\W_]+", text.casefold()))


def quest_managed(simulation: Mapping[str, Any], text: str) -> IntentCandidate | None:
    """The log itself, opened; or a quest of it named by its title and nothing else said but what becomes of it: "I drop The Empty Shift"
    was read as a thing dropped, and ten minutes went by on nothing."""
    said = " ".join(text.casefold().replace("\u2019", "'").strip(" .!").split())
    if opened := _LOG_OPENED.fullmatch(said):
        # "I check my journal" was told the pack, and nothing of the quests; a journal they carry is that journal.
        carried = _l(_d(_sections.inventory_state_of(_d(_sections.player_state_of(simulation)))).get("items"))
        if not any(opened["book"].split()[-1] in _plain(_s(_d(row).get("name"))).split() for row in carried):
            return _LOG_TOLD
    for quest in map(_d, _l(_d(_sections.quest_state_of(simulation)).get("quests"))):
        title = " ".join(_s(quest.get("title")).casefold().replace("\u2019", "'").split())
        called = _called(title, said)
        if not called or quest.get("status") not in {"active", "inactive", "awaiting_chapter"}:
            continue
        rest = " ".join(_AROUND.sub(" ", said.replace(called, " _ ", 1)).split())
        if _LOG_ASKED.fullmatch(rest.rstrip(" ?")):
            # a man at his bench was asked it, and said the slip was Nell's business; it is told of that quest alone
            return replace(_LOG_TOLD, slots=ReadingSlots(status=("quests",), topics=(_s(quest.get("quest_id") or quest.get("id")),)))
        if called != title and not _for_the_quest(called, title, said):
            continue
        for action, pattern in _MANAGES:
            if pattern.fullmatch(rest):
                return IntentCandidate(family="quest", target_id=_s(quest.get("quest_id") or quest.get("id")),
                                       target_kind="quest", confidence=1.0, reason="model_reading",
                                       slots=ReadingSlots(quest_action=action))  # type: ignore[arg-type]
    return None


def with_matters(reading: IntentCandidate, them: SceneEntity | None, text: str, *,
                 kept: tuple[str, ...] = ()) -> IntentCandidate:
    """``reading``, a line said to ``them``, with what it asks about where the model named nothing they can tell of:
    a matter of theirs two of whose words are in the line ("Wil, was Lomax up on crane four last night?" named the
    street and the crane's cab, and the docker who was there said he had been asleep). ``kept`` are those code found
    for itself, which the reading was never shown (``rules/dialogue/matters.kept_named``)."""
    if reading.family != "talk" or them is None or them.kind != "person":
        return reading
    theirs = {topic for topic, _ in them.topics}
    if theirs & set(reading.slots.topics):
        return reading
    said = f" {_plain(text)} "

    def named(about: str) -> int:
        words = {_plain(part) for part in about.split(",")}
        return sum(1 for part in words if part and f" {part} " in said)

    found = sorted(((named(about), topic) for topic, about in them.topics if named(about) > 1),
                   key=lambda row: -row[0])[:_MATTERS_MOST]
    matters = [*(topic for _, topic in found), *kept][:_MATTERS_MOST]
    if not matters:
        return reading
    return replace(reading, slots=reading.slots.model_copy(
        update={"topics": tuple(dict.fromkeys([*matters, *reading.slots.topics]))}))


def on_their_step(reading: IntentCandidate, them: SceneEntity | None, text: str,
                  simulation: Mapping[str, Any]) -> IntentCandidate:
    """``reading``, a line said to ``them`` about a quest by its title, as the word its open step waits for: "I talk to
    Maren about the lives owed at changeover" was talk of the quest, and the step that asks for that very talk stayed
    open, where the card of the same words did it. Only where the quest has one such step with them."""
    if reading.family != "talk" or reading.slots.step or them is None or them.kind != "person" or not them.steps:
        return reading
    said = f" {_plain(text)} "
    named = {_s(quest.get("quest_id")) for quest in map(_d, _l(_d(_sections.quest_state_of(simulation)).get("quests")))
             if (title := _plain(_s(quest.get("title")))) and f" {title} " in said}
    steps = [address for address, _ in them.steps if address.partition("|")[0] in named]
    if len(steps) != 1:
        return reading
    return replace(reading, slots=reading.slots.model_copy(update={"step": steps[0]}))


def sold_by_step(readings: list[IntentCandidate], scene: SceneView, text: str,
                 simulation: Mapping[str, Any]) -> IntentCandidate | None:
    """A story's thing bought from the one who has it, as the word its open step waits for, or as the paying of what
    they have asked for it: "I buy a chit from Dunmore Rell", the step's own words, was told that no one by that name
    sells anything (the Hollowmere playtest). A thing on sale here by that name is bought as any other is."""
    first = scene.entity(readings[0].target_id or "") if readings else None
    if not _BOUGHT.search(text) or text.rstrip().endswith("?") or (first is not None and first.kind == "offer"):
        return None
    names = {_s(_d(row).get("id")): _plain(_s(_d(row).get("name")))
             for row in _l(_d(_sections.world_model_of(simulation)).get("items"))}
    said = f" {_plain(text)} "
    for way in open_ways(simulation):
        them = scene.entity(way.person) if way.needs == "item" and way.person else None
        if them is None or not them.here:
            continue
        if any((name := names.get(item, "")) and f" {name.split()[-1]} " in said for item in way.gives):
            asked = next((row for row in payable_asks(simulation, way.person) if row.get("subject") == way.address), None)
            if asked is not None:
                return IntentCandidate(family="pay", target_id=_s(asked.get("ask_id")), target_kind="ask", confidence=1.0,
                                       reason="model_reading", slots=ReadingSlots())
            return IntentCandidate(family="talk", target_id=way.person, target_kind="person", confidence=1.0,
                                   reason="model_reading", slots=ReadingSlots(step=way.address))
    return None


def tried_by_step(reading: IntentCandidate, scene: SceneView, text: str,
                  simulation: Mapping[str, Any]) -> IntentCandidate | None:
    """A deed no rule covers that is, in its own words, what a story's open step tries on someone here: "I turn the
    listening cups over before Hollis can pour them" did the step's "turn the cups over before they are poured", a
    persuading of Hollis, and was told as an act that changed nobody's mind, tried as a sneaking, or refused as a use of the
    hero's own cup (the Hollowmere playtest). So is one that begins with the thing the way asks them to hold: "I read the
    copy-stub aloud at the gate, and persuade Gannet to stand by the count" was a look at the stub. So is the thing itself
    said to them: "Bring the return-page to the vote yourself" is the try at making them bring it, not talk of it."""
    aimless = reading.family in {"attempt", "use_item", "take", "drop", "wait"} or reading.family == "check" and not reading.target_id and not _UNSEEN.search(text)
    said_to = reading.target_id if reading.family == "talk" and not reading.slots.step else ""
    if (not (aimless or said_to or reading.family == "look" and reading.target_id)
            or reading.asks and not (said_to and _WOULD_THEY.search(text))):
        return None
    said, close = _stems(text), []
    for way in open_ways(simulation):
        if reading.family == "look" and all(row.get("hold") != reading.target_id for row in way.conditions):
            continue
        tries = [row for row in way.conditions if _s(row.get("check")) and _s(row.get("target"))]
        them = scene.entity(_s(tries[0].get("target"))) if len(tries) == 1 and only_the_try_is_left(simulation, way.conditions) else None
        words = _stems(_s(way_row(way.step, way.index).get("label")))
        shared = len(words & said)
        if said_to and (them is None or them.entity_id != said_to or _s(tries[0].get("check")) not in TALKED_ROUND):
            continue
        if them is not None and them.here and shared >= 2 and shared * 2 > len(words):
            close.append((shared, them.entity_id, _s(tries[0].get("check"))))
    if not close:
        return None
    _, person, kind = max(close)
    return IntentCandidate(family="check", target_id=person, target_kind="person", confidence=1.0, reason=f"check:{kind}")


def asked_by_step(reading: IntentCandidate, scene: SceneView, text: str,
                  simulation: Mapping[str, Any]) -> IntentCandidate | None:
    """A line that is, in its own words, the way of an open step that goes by talk with someone here: "I sign the slate
    and ask Hesk about the boy", the very words the log shows for that way, was a harmless deed and the step stayed
    open (the Hollowmere playtest), and "I ask Lusk to read the weigh-book against the waybill" looked at the waybill.
    Two ways it could be alike are left to the player's next words."""
    if reading.family not in {"attempt", "talk", "check", "look", "inspect"} or reading.family != "check" and reading.slots.step:
        return None
    said, close = _stems(text), []
    for way in open_ways(simulation):
        them = scene.entity(way.person) if way.person else None
        words = _stems(_s(way_row(way.step, way.index).get("label")))
        shared = len(words & said)
        if (them is None or not them.here or reading.family == "talk" and reading.target_id != them.entity_id
                or any(not (row.get("talk") or row.get("reach")) for row in way.conditions)):
            continue
        if shared >= 3 and shared * 4 >= len(words) * 3:
            close.append((shared, them.entity_id, way.address))
    close.sort(reverse=True)
    if not close or len(close) > 1 and close[0][0] == close[1][0]:
        return None
    _, person, step = close[0]
    slots = reading.slots if reading.family == "talk" else ReadingSlots()
    return IntentCandidate(family="talk", target_id=person, target_kind="person", confidence=1.0,
                           slots=slots.model_copy(update={"step": step}))


def learnt_by_step(reading: IntentCandidate, scene: SceneView, text: str,
                   simulation: Mapping[str, Any]) -> IntentCandidate | None:
    """What an open step wants to know here, asked of somebody in nearly its own words, is the persuading that step takes:
    "I ask Tessa which buyers want to wake the god and which want it finished", said to two people in turn, was answered
    and the step "Learn which buyers want to wake the god and which want to finish it" stayed open (the Hollowmere
    month). So is a persuading read as one that says what the step does, and not that it is for it: "I choose that the
    workers learn it: the clause which could void the monopoly should be read aloud" won the archivist over for nothing."""
    them = scene.entity(reading.target_id or "")
    if them is None or them.kind != "person" or not them.here:
        return None
    asking = asked_here(simulation)
    tried = reading.family == "check" and reading.reason == "check:persuade" and not set(reading.slots.topics) & set(asking)
    if not tried and (reading.family != "talk" or reading.slots.step):
        return None
    said, close = _stems(text), []
    for quest_id, (step, checks) in asking.items():
        words = _stems(step)
        shared = len(words & said)
        if "persuade" in checks and shared >= 4 and shared * 4 >= len(words) * 3:
            close.append((shared, quest_id))
    if not close:
        return None
    return IntentCandidate(family="check", target_id=them.entity_id, target_kind="person", confidence=1.0,
                           reason="check:persuade", slots=ReadingSlots(topics=(max(close)[1],)))


_DECIDES = re.compile(r"(?:decide|choose|settle) (?:whether|who|whom|which|what|how|to|between|if)\b", re.I)
# A line that opens by saying what is chosen; how it is done may follow.
_CHOSEN = re.compile(r"\s*(?:i|we)(?: have|'ve)? (?:decide|chose|choose|decided|chosen) to (?P<course>[^:;,.!]+)", re.I)
# What a line says of deciding, as ``_stems`` leaves it, and of saying so.
_DECIDED = frozenset({"decide", "decid", "choose", "chose", "chosen", "resolve", "resolv", "have", "tell", "told", "will"})


def decided_by_step(scene: SceneView, text: str, simulation: Mapping[str, Any]) -> IntentCandidate | None:
    """One of the courses an open step here has the hero decide between, said as taken: "I decide to shut the Cutters
    down", with "Decide whether to shut down, buy from or ally with the Cutters" open, was told that nothing could be
    made of it (the Hollowmere month). It is that step's try: put to somebody named, or weighed by what the hero knows.
    Every word of the line is the step's own, so that a plain deed is never taken for it; one that opens with "I choose
    to" may go on to say how, and name whose it is: "I choose to expose Sister Aubrel's gambit: I tell everyone in the
    bed-rows …", carried, had left the choice open."""
    if text.rstrip().endswith("?"):
        return None
    them = next((one for one in scene.of("person", here=True)
                 if any(f" {_plain(name)} " in f" {_plain(text)} " for name in one.names if name)), None)
    theirs = _stems(" ".join(them.names)) if them else set()
    chosen = _CHOSEN.match(text)
    named = {word for one in scene.of("person") for name in one.names for word in _stems(name)} if chosen else theirs
    said = _stems(chosen["course"] if chosen else text) - named - _DECIDED
    for quest_id, (step, checks) in asked_here(simulation).items():
        kind = ("persuade" if them and "persuade" in checks else
                next((one for one in ("recall_lore", "notice", "search") if one in checks), "persuade" if them else ""))
        if kind in checks and _DECIDES.match(step) and len(said) >= 2 and said <= _stems(step):
            whom = them.entity_id if them and kind == "persuade" else None
            return IntentCandidate(family="check", confidence=1.0, reason=f"check:{kind}",
                                   slots=ReadingSlots(topics=(quest_id,)), target_id=whom,
                                   target_kind="person" if whom else None)
    return None


def kept_by_step(reading: IntentCandidate, scene: SceneView, text: str,
                 simulation: Mapping[str, Any]) -> IntentCandidate | None:
    """A deed no rule covers that says what a quest's open step asks of the hero here, aimed at nobody: "I keep the
    dawn vigil on the floor", for "Keep three dawn vigils on the floors of Lamplit Rest", was a gesture that nothing came
    of. It is the watching, or the searching, that step takes. Two quests it could be alike are left as it was read."""
    if reading.family != "attempt" or reading.asks:
        return None
    said = _stems(text)
    alike = sorted(((len(said & _stems(quest.now)), quest.entity_id, quest.checks) for quest in scene.of("quest", here=True)
                    if quest.checks), reverse=True)
    if not alike or alike[0][0] < 3 or alike[0][0] * 4 < len(said) * 3 or len(alike) > 1 and alike[1][0] == alike[0][0]:
        return None
    _, quest_id, checks = alike[0]
    kind = next((check for check in ("notice", "search") if check in checks), checks[0])
    return IntentCandidate(family="check", confidence=1.0, reason=f"check:{kind}", slots=ReadingSlots(topics=(quest_id,)))


_WOULD_THEY = re.compile(r"\b(?:will|would|won't|could|can) you\b", re.I)
_UNSEEN = re.compile(r"\b(?:sneak\w*|creep\w*|hid(?:e|ing|den)|unseen|unnoticed|stealth\w*|quietly|silently)\b", re.I)


def sneaked_by_step(reading: IntentCandidate, scene: SceneView, text: str,
                    simulation: Mapping[str, Any]) -> IntentCandidate | None:
    """A journey made unseen that says what a step has the hero slip through at its end is that step's try: "I walk back
    to Lamplit Rest with the bread cart, keeping to its shadow", for "Escort or shadow the cart to Lamplit Rest",
    carried, and the step stayed open (the Hollowmere month)."""
    place = reading.target_id or ""
    if reading.family != "move" or reading.reason != "check:sneak" or not place or reading.asks:
        return None
    there = scene.entity(place)
    said = {word for word in _stems(text) if not _UNSEEN.fullmatch(word)} - _stems(" ".join(there.names if there else ()))
    any_line = asked_here(simulation, at=place, unnamed=True)  # a step that says nothing of what the try is about
    alike = [(len(said & _stems(step)) + ("sneak" in any_line.get(quest_id, ("", ()))[1]), quest_id)
             for quest_id, (step, checks) in asked_here(simulation, at=place).items() if "sneak" in checks]
    shared, quest_id = max(alike, default=(0, ""))
    return replace(reading, slots=reading.slots.model_copy(update={"topics": (quest_id,)})) if shared else None


def _stems(text: str) -> set[str]:
    return {re.sub(r"(?:ing|ed|es|s)$", "", word) if len(word) > 4 else word for word in meaning_words(text)}


def offered_by_them(simulation: Mapping[str, Any], giver: str, text: str) -> str:
    """The quest of the log ``giver`` offers that a line takes on, by its id: the only one, or the one the line has the
    most words of; "" for none, or when it could be either of two."""
    said, found = _stems(text), {}
    for quest in map(_d, _l(_d(_sections.quest_state_of(simulation)).get("quests"))):
        if quest.get("status") == "available" and giver in {_s(quest.get("offered_by")), _s(quest.get("giver_id"))}:
            found[_s(quest.get("quest_id") or quest.get("id"))] = len(said & _stems(
                " ".join(_s(quest.get(key)) for key in ("title", "objective", "hook"))))
    most = [quest_id for quest_id, words in found.items() if words == max(found.values())]
    return most[0] if len(most) == 1 else ""


def as_reported(reading: IntentCandidate, scene: SceneView, simulation: Mapping[str, Any]) -> IntentCandidate:
    """``reading``, a word to a fixer of a job of theirs that only waits to be reported, as the report of it: "Nell, I
    found the name under the paint" was talk, and she said "say it straight, then" and paid nothing."""
    if reading.family != "talk" or reading.asks:
        return reading
    done = {_s(entity.entity_id).rpartition("|")[2]: entity.entity_id for entity in scene.of("broker", here=True)
            if entity.entity_id.startswith("broker:report:")}
    for quest in map(_d, _l(_d(_sections.quest_state_of(simulation)).get("quests"))):
        job = done.get(_s(quest.get("opportunity_id")))
        if job and _s(quest.get("giver_id")) == reading.target_id and _s(quest.get("quest_id")) in reading.slots.topics:
            return replace(reading, family="broker", target_id=job, target_kind="broker", slots=ReadingSlots())
    return reading


__all__ = ["quest_managed", "as_reported", "kept_by_step", "offered_by_them", "on_their_step", "sold_by_step", "tried_by_step", "with_matters"]
