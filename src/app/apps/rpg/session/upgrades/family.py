"""Version 51 (docs/rpg/design/family.md, build step 1): kin, ages and children's safety.

What a running campaign is given once, moving no number:

- **The ``family`` section**, empty but for what follows.
- **Saves already committed** (Q-407): the earliest vow (by the stage's day, then id) gets its ``couple`` tie,
  ``kin:upgrade:<person>``; any later one is a grandfathered conflict (``family.conflicts``, ``told: false``), which
  family's consequence step tells at the first turn and resolves when either romance ends.
- **Children found by their words** (section 4): a world person with no age whose role names only the young is given
  an approximate band and stage (a party member only by the child words). One already in play is taken out of what
  they are in, moving nothing else: out of the party (the gear the hero lent them back in the pack, as
  ``CompanionLeft`` returns it), out of a stored fight (its participants and order, the turn moved on, the fight
  ended if no foe is left), out of any romance with the hero (its stage back to none; a vow to a child makes no
  tie), and out of any open quest that needs an act against them (failed). Each is recorded in ``family.rebanded``,
  told once at the first turn.

Deterministic and idempotent: a document that has a ``family`` section is left alone.
"""
from __future__ import annotations

from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections

MINUTES_PER_DAY = 24 * 60
_AGAINST = ("defeat", "deliver_person")  # a quest step's acts against a person


def _vows(simulation: dict[str, Any], young: set[str]) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    relations = _d(simulation.get("relationship_state"))
    committed = sorted((int(_d(_d(row).get("romance")).get("since") or 0), _s(npc))
                       for npc, row in relations.items()
                       if _s(_d(_d(row).get("romance")).get("stage")) == "committed" and _s(npc) not in young)
    if not committed:
        return [], {}
    (day, first), later = committed[0], committed[1:]
    a, b = sorted(("hero", first))
    tie = {"id": f"kin:upgrade:{first}", "kind": "partner", "a": a, "b": b, "state": "couple", "since": day,
           "source": "made"}
    return [tie], {npc: {"day": since, "told": False} for since, npc in later}


def _out_of_the_fight(simulation: dict[str, Any], young: set[str]) -> set[str]:
    """The young taken out of a stored fight (a foe keyed by ``npc_id``, a companion by ``actor_id``): who left it."""
    combat = _sections.combat_state_of(simulation)
    if not isinstance(combat, dict) or combat.get("active") is not True:
        return set()
    participants = _d(combat.get("participants"))
    found = {key: next(person for person in (_s(_d(row).get("npc_id")), _s(_d(row).get("actor_id")), _s(key))
                       if person in young)
             for key, row in participants.items()
             if young & {_s(_d(row).get("npc_id")), _s(_d(row).get("actor_id")), _s(key)}}
    gone = set(found)
    if not gone:
        return set()
    combat["participants"] = {key: row for key, row in participants.items() if key not in gone}
    order = [row for row in _l(combat.get("initiative_order")) if _s(_d(row).get("actor_id")) not in gone]
    combat["initiative_order"] = order
    if _s(combat.get("current_actor_id")) in gone:
        combat["current_actor_id"] = _s(_d(order[0]).get("actor_id")) if order else "player"
    if not any(_s(_d(row).get("side")) == "enemy" for row in combat["participants"].values()):
        combat["active"] = False
        combat["ended_reason"] = "no_foe_left"
    return set(found.values())


def _quests_against(simulation: dict[str, Any], young: set[str]) -> list[str]:
    from app.apps.rpg.foundation.state.changes import QUEST_TAKEN
    from app.apps.rpg.rules.quest.progress import step_ways

    found = []
    for quest in map(_d, _l(_d(_sections.quest_state_of(simulation)).get("quests"))):
        if _s(quest.get("status")) not in QUEST_TAKEN:
            continue
        named = {_s(condition.get(key)) for step in map(_d, _l(quest.get("steps")))
                 for way, _ in step_ways(step) for condition in way for key in _AGAINST}
        if named & young:
            found.append(_s(quest.get("quest_id") or quest.get("id")))
    return [quest_id for quest_id in found if quest_id]


def upgrade_family(document: dict[str, Any]) -> dict[str, Any]:
    from app.apps.rpg.foundation.state.changes import CompanionLeft, QuestStatusChanged
    from app.apps.rpg.foundation.state.reducer import ChangeRejected, reduce
    from app.apps.rpg.rules.family.ages import band_by_words, person_words
    from app.apps.rpg.rules.routines import companions

    simulation = _sections.simulation_state_of(document)
    if not isinstance(simulation, dict) or isinstance(simulation.get("family"), dict):
        return document
    world = _sections.world_model_of(simulation)
    people = _d(_d(world).get("npcs"))
    members = set(companions(simulation))
    today = int(_d(_sections.environment_of(simulation)).get("absolute_minutes") or 0) // MINUTES_PER_DAY
    young: dict[str, dict[str, Any]] = {}
    for npc_id, row in sorted(people.items()):
        if not isinstance(row, dict) or row.get("dead") is True or row.get("born") or row.get("age_band"):
            continue
        band, stage = band_by_words(simulation, person_words(row), member=npc_id in members)
        if band:
            row["age_band"], row["stage"] = band, stage
            young[npc_id] = {"day": today, "told": False, "out_of": []}
    ties, conflicts = _vows(simulation, set(young))  # a vow to someone now banded a child makes no tie
    family: dict[str, Any] = {}
    if ties:
        family["ties"] = {tie["id"]: tie for tie in ties}
    if conflicts:
        family["conflicts"] = conflicts
    simulation["family"] = family
    relations = _d(simulation.get("relationship_state"))
    for npc_id in sorted(young):
        romance = _d(_d(relations.get(npc_id)).get("romance"))
        if _s(romance.get("stage")) not in ("", "none"):
            relations[npc_id]["romance"] = {**romance, "stage": "none"}
            young[npc_id]["out_of"].append("romance")
    if not young:
        return document
    for npc_id in sorted(set(young) & members):
        try:
            document, _ = reduce(document, [CompanionLeft(npc_id=npc_id, reason="dismissed")], owned=True)
            young[npc_id]["out_of"].append("party")
        except ChangeRejected:
            continue
    simulation = _sections.simulation_state_of(document)
    for npc_id in sorted(_out_of_the_fight(simulation, set(young))):
        young[npc_id]["out_of"].append("fight")
    for quest_id in _quests_against(simulation, set(young)):
        try:
            document, _ = reduce(document, [QuestStatusChanged(quest_id=quest_id, status="failed")], owned=True)
        except ChangeRejected:
            continue
    simulation = _sections.simulation_state_of(document)
    simulation["family"] = {**_d(simulation.get("family")), "rebanded": young}
    return document
