"""What somebody who takes the hero for somebody else does with them (stealth-and-intrigue.md, section 7): the table of
the turn's mechanics, one answer each, and the finder that says who is asked. A mechanic asks right after its own finder
has found the person, before it rolls or takes payment. A person who takes the hero for the hero is never asked. Pure."""
from __future__ import annotations

from typing import Any, Iterable, Mapping

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state import intrigue_book as B
from app.apps.rpg.rules.intrigue import state as S

YES, NO, PART, NOBODY = "yes", "no", "part", "nobody"
# mechanic -> what a fooled person says: ``yes`` (they deal with whoever they see), ``no``, ``part`` (the acts of it
# in ``REFUSED`` and no other), or ``nobody`` (it is done to nobody, or only to one who travels with the hero)
GATE: dict[str, str] = {
    "look": YES, "talk": YES, "use_item": YES, "ability": YES, "steal": YES, "fight": YES, "spare": YES, "law": YES,
    "stealth": YES, "word": YES, "wayside": YES, "ride": YES, "give": YES, "treat": YES,
    "check": PART, "trade": PART, "quest": PART, "undertaking": PART, "broker": PART, "settle": PART,
    "party": NO, "romance": NO, "kin": NO, "lend": NO, "own": NO, "politics": NO, "rite": NO, "growth_service": NO,
    "learn_power": NO,
    "burn": YES, "build": NO, "tell_story": YES,
    "order": NOBODY, "wait": NOBODY, "clarify": NOBODY, "travel": NOBODY, "drop": NOBODY, "take": NOBODY,
    "rest": NOBODY, "practice": NOBODY, "status": NOBODY, "equip": NOBODY, "unequip": NOBODY, "let_go": NOBODY,
    "hotbar": NOBODY, "grow": NOBODY, "rewind": NOBODY, "act": NOBODY, "note_preference": NOBODY, "explore": NOBODY,
    "settings": NOBODY, "provision": NOBODY, "story_arc": NOBODY, "craft": PART, "work": NOBODY, "game": YES,
    "animal": NOBODY,  # said to a beast, or to nobody
    "life_story": NOBODY,  # the player follows a story: nothing is asked of the one it is about
}
REFUSED: dict[str, frozenset[str]] = {
    "check": frozenset({"join"}),  # aimed at an ask to join the hero
    "trade": frozenset({"join"}),  # paying for an ask to join
    "quest": frozenset({"main", "deep"}),
    "undertaking": frozenset({"ask_in", "turn", "advise", "answer_need", "gift", "lend_for", "name_one", "carry",
                              "speak_for", "bring_together", "take_side", "pass_on"}),
    "craft": frozenset({"lesson", "pattern"}),  # what a person teaches the hero
    "settle": frozenset({"settle", "take"}),  # an ending told to somebody, and coin for leaving a question alone
    "broker": frozenset({"join", "take"}),  # ``take``: a job for members only; open work is given to a stranger
}
# mechanic -> the functions that find whom it is about; none for a mechanic whose act names nobody a guise could fool
FINDERS: dict[str, tuple[str, ...]] = {
    "look": ("session.turn.planning.plan_action",),
    "talk": ("session.turn.dialogue.speaker_for",),
    "use_item": ("session.turn.planning.plan_action",),
    "ability": ("session.turn.planning.plan_action", "rules.powers.finding.someone_here"),
    "steal": ("rules.crime.steal.steal",),
    "fight": ("rules.combat.fighters.person_here",),
    "spare": ("rules.combat.yielded.spare",),
    "law": ("rules.crime.dealings._arrest_law",),
    "stealth": ("rules.intrigue.moves.act", "rules.intrigue.free_ways.act"),
    "word": (),
    "wayside": ("rules.wayside.encounter_of",),
    "ride": ("rules.ride_acts.repairer_in",),
    "give": ("rules.interactions.items.give_item",),
    "check": ("rules.checks._target", "rules.dialogue.disposition.aim"),
    "trade": ("rules.economy.trade.sellers_here", "rules.economy.asked_coin.pay_ask"),
    "quest": ("rules.player.requests.accept_quest", "rules.player.requests.manage_quest"),
    "undertaking": ("rules.undertakings.moves._member_here", "rules.undertakings.giving.move",
                    "rules.undertakings.wishing.move", "rules.undertakings.peacing.move"),
    "treat": ("rules.health.treat.may_ask",),
    "settle": ("rules.quest.settling.settle", "rules.quest.minding.offers"),
    "craft": ("rules.crafts.teachers.why_not",),
    "broker": ("rules.brokers.world.keeper_here",),
    "game": ("rules.leisure.not_with",),
    "party": ("rules.party.join.join",),
    "romance": ("rules.party.romance.ask", "rules.party.romance.part"),
    "kin": ("rules.family.acts.act",),
    "lend": ("rules.economy.credit.lenders_here", "rules.economy.credit._lend"),
    "own": ("rules.economy.property._lodging_here", "rules.economy.property._seller_here"),
    "politics": ("rules.politics.acts.holders_here", "rules.politics.acts.act"),
    "rite": ("rules.belief.acts.officiant_here",),
    "growth_service": ("rules.player.services.provider_here",),
    "learn_power": ("rules.powers.learning.teacher_here",),
    "burn": ("rules.crime.arson.burn",),
    "tell_story": ("session.turn.dialogue.speaker_for",),
    "build": ("rules.places.plots.asked_of",),
}


def _person(simulation: Mapping[str, Any], npc_id: str) -> dict[str, Any]:
    """Their row in the world; none for a till, a stall or a town, which take the hero for nobody."""
    return _d(_d(_d(_sections.world_model_of(simulation)).get("npcs")).get(npc_id))


def fooled(simulation: Mapping[str, Any], npc_id: str) -> bool:
    """``seen_as.fooled``, after one lookup for a hero nobody can take for somebody else."""
    from app.apps.rpg.rules.intrigue import seen_as as As

    return bool(npc_id) and As.disguised(simulation) and bool(_person(simulation, npc_id)) and As.fooled(
        simulation, npc_id)


def known_first(simulation: Mapping[str, Any], npc_ids: Iterable[str]) -> list[str]:
    """The same people in the same order, those who take the hero for somebody else after the rest: what a finder that
    may choose among several goes by."""
    from app.apps.rpg.rules.intrigue import seen_as as As

    people = list(npc_ids)
    if not As.disguised(simulation):
        return people
    return sorted(people, key=lambda npc: As.fooled(simulation, npc))


def called(simulation: Mapping[str, Any], npc_id: str) -> str:
    """What a fooled person calls whoever they take the hero for: "Tam", "a masked stranger"."""
    from app.apps.rpg.rules.intrigue.seen_as import seen_as

    whom = seen_as(simulation, npc_id)
    return whom.name or (S.words(simulation, whom.look) if whom.look not in ("", B.FACE) else "") or "a stranger"


def only_knows(simulation: Mapping[str, Any], npc_id: str) -> str:
    """Why ``npc_id`` won't do for the hero what they do for the hero alone: "" when they take the hero for the hero."""
    if not fooled(simulation, npc_id):
        return ""
    name = _s(_person(simulation, npc_id).get("name")) or "They"
    return f"{name} would do that for somebody they knew. They only know {called(simulation, npc_id)}."


def joins(simulation: Mapping[str, Any], subject: str) -> bool:
    """Whether what is asked of a person is that they join the hero: the ask to join, or a way of a quest by which they
    do. No check, no coin and no gift brings them to somebody who isn't there."""
    from app.apps.rpg.rules.party.join import RECRUIT_SUBJECT
    from app.apps.rpg.rules.quest.marks import open_way

    if not subject or subject == RECRUIT_SUBJECT:
        return bool(subject)
    way = open_way(simulation, subject)
    return way is not None and bool(_s(way.marks.get("joins")))


__all__ = ["FINDERS", "GATE", "NO", "NOBODY", "PART", "REFUSED", "YES", "called", "fooled", "joins", "known_first", "only_knows"]
