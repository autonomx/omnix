"""What quests and asks wait for while somebody takes the hero for someone else (stealth-and-intrigue.md, section 7): they
don't come with a stranger, don't take a friend's payment from one, and don't open their heart to one. Everything
waits; nothing is lost. Pure."""
from __future__ import annotations

from typing import Any, Mapping, Sequence

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state import intrigue_book as B
from app.apps.rpg.foundation.state.changes import DialogueExchanged, StateChange
from app.apps.rpg.rules.intrigue import state as S
from app.apps.rpg.rules.intrigue.reading import Reading, went, whom_of
from app.apps.rpg.rules.intrigue.seen_as import disguised, knows_whom


def takes_for_another(simulation: Mapping[str, Any], npc_id: str, whom: Reading | None = None) -> bool:
    """Whether they take the hero for somebody else and haven't seen through it: by the turn's reading, or as it is
    now."""
    if not npc_id or not disguised(simulation):
        return False
    taken = whom_of(simulation, npc_id) if whom is None else whom.of(simulation, npc_id)
    return not taken.openly and not taken.knew


def there(simulation: Mapping[str, Any], npc_id: str, whom: Reading | None = None) -> bool:
    """Whether they were with the hero as the action left things, or are now."""
    from app.apps.rpg.rules.routines import present_now

    return (whom is not None and npc_id in whom.present) or npc_id in present_now(simulation)[1]


def stays(simulation: Mapping[str, Any], step: Mapping[str, Any], index: int, whom: Reading | None = None) -> str:
    """The person a way would bring into the party who is there and won't come with whoever they take the hero for."""
    from app.apps.rpg.rules.quest.marks import way_marks

    npc_id = _s(way_marks(step, index).get("joins"))
    return npc_id if npc_id and takes_for_another(simulation, npc_id, whom) and there(simulation, npc_id, whom) else ""


def won_t_come(simulation: Mapping[str, Any], npc_id: str) -> str:
    """How it is said that they stay."""
    from app.apps.rpg.rules.intrigue.gate import called

    name = _s(_d(_d(_d(_sections.world_model_of(simulation)).get("npcs")).get(npc_id)).get("name")) or "They"
    return f"{name} would come with somebody they knew. They only know {called(simulation, npc_id)}."


def too_late(simulation: Mapping[str, Any], quest: Mapping[str, Any], steps: Sequence[Mapping[str, Any]]) -> str:
    """Why nobody can do a quest's step any more ("" when somebody can): every way of it asks for the freedom of someone
    who died held (section 15)."""
    from app.apps.rpg.rules.intrigue.captives import was_freed
    from app.apps.rpg.rules.quest.progress import step_ways

    stage = int(_d(quest.get("progress")).get("stage") or 0)
    if stage >= len(steps):
        return ""
    people = _d(_d(_sections.world_model_of(simulation)).get("npcs"))
    gone = [next((_s(condition["freed"]) for condition in way if condition.get("freed")
                  and _d(people.get(_s(condition["freed"]))).get("dead") is True
                  and not was_freed(simulation, _s(condition["freed"]))), "") for way, _ in step_ways(steps[stage])]
    return f"{_s(_d(people[gone[0]]).get('name')) or gone[0]} is dead" if gone and all(gone) else ""


def held_off(simulation: Mapping[str, Any], ask: Mapping[str, Any], whom: Reading | None = None) -> bool:
    """Whether an ask is that its person join the hero, and they take the hero for somebody else: no coin, check or gift
    meets it meanwhile, and it stays open."""
    from app.apps.rpg.rules.intrigue.gate import joins

    return takes_for_another(simulation, _s(ask.get("npc_id")), whom) and joins(simulation, _s(ask.get("subject")))


def taken_in(simulation: Mapping[str, Any], npc_id: str) -> dict[str, str]:
    """How the hero took up a quest with its giver, kept on it: nobody's guess once they are gone (section 7, "A quest's
    end"). ``hero`` where the giver knows them; {} when the giver isn't here."""
    if not npc_id or not S.part_of(simulation) or not there(simulation, npc_id):
        return {}
    return {"look": B.HERO} if knows_whom(simulation, npc_id) else went(simulation, npc_id) or {"look": B.HERO}


def spoken_to_as(simulation: Mapping[str, Any], applied: Sequence[StateChange], passes: str, npc_id: str,
                 whom: Reading | None = None) -> bool:
    """Whether ``npc_id`` was spoken to this turn while they took the hero for one of ``passes`` (a group or a trade): a
    quest's ``guise``. Somebody who knows whose the coat is, said or not, was spoken to by the hero."""
    if not passes or not any(isinstance(change, DialogueExchanged) and change.npc_id == npc_id for change in applied):
        return False
    taken = whom_of(simulation, npc_id) if whom is None else whom.of(simulation, npc_id)
    return not taken.openly and not taken.knew and passes in map(_s, _l(S.guise(simulation, taken.look).get("passes_for")))


def killed_by_the_hero(simulation: Mapping[str, Any], people: set[str], seen: Sequence[StateChange]) -> bool:
    """Whether one of ``people`` was killed and it is known for the hero's doing (section 7): at once with a bare face,
    as ever; in a look, only once a law puts the killing to the hero, or once one of the others who remembers it knows
    who was under that look."""
    from app.apps.rpg.foundation.state import law_book

    npcs = _d(_d(_sections.world_model_of(simulation)).get("npcs"))
    law = _d(_sections.law_of(simulation))
    dead: set[str] = set()
    asked = False
    for change in seen:
        kind = getattr(change, "type", "")
        if kind == "person_finished":
            dead.add(_s(change.npc_id))
        elif kind == "act_committed" and _d(npcs.get(_s(change.victim_id))).get("dead") is True:
            dead.add(_s(change.victim_id))
        elif kind == "offence_identified":
            case = law_book.case(law, _s(change.law_id), _s(change.incident_id))
            if case.get("guise") and _s(case.get("kind")) == "killing" and _s(case.get("victim_id")) in people:
                return True
        elif kind == "guise_tied" or (kind == "guise_looked" and (change.seen == B.KNOWS or change.told)):
            asked = True
    dead &= people
    if dead and not S.worn(simulation):
        return True
    return bool(dead or asked) and _remembered(simulation, people, dead)


def _remembered(simulation: Mapping[str, Any], people: set[str], dead: set[str]) -> bool:
    from app.apps.rpg.rules.crime.law import law_of_guard, world_of
    from app.apps.rpg.rules.intrigue.reading import in_look
    from app.apps.rpg.rules.people_memory import SAW_KILLING, memories_kept
    from app.apps.rpg.rules.word.reputation import person_settlement

    for npc in sorted(people):
        for row in memories_kept(simulation, npc):
            if _s(row.get("event")) != SAW_KILLING or _s(row.get("subject")) not in people:
                continue
            guise = _d(row.get("guise"))
            look = _s(guise.get("look"))
            if not look:
                if _s(row.get("subject")) in dead:
                    return True
                continue
            tied = _d(S.guise(simulation, look).get("tied")) if look != B.FACE else {}
            if in_look(simulation, npc, look, _s(guise.get("name"))).openly or (tied and (
                    law_of_guard(world_of(simulation), npc) in tied or person_settlement(simulation, npc) in tied)):
                return True
    return False


__all__ = ["held_off", "killed_by_the_hero", "spoken_to_as", "stays", "taken_in", "takes_for_another", "there",
           "too_late", "won_t_come"]
