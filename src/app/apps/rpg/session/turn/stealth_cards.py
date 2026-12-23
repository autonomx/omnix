"""The cards of what a hero can do unseen or as somebody else (stealth-and-intrigue.md, section 18, "To click"). A card
says what can be done now; none tells whether a guise would be believed. Pure."""
from __future__ import annotations

from typing import TYPE_CHECKING, Any, Mapping

from app.apps.rpg.rules.intrigue import state as S
from app.apps.rpg.rules.intrigue.moves import choices

if TYPE_CHECKING:
    from app.apps.rpg.session.turn.suggestions import Suggestion

MOST = 4  # of the looks one could put on
ROLLED = ("pick_lock", "slip_out", "persuade_turnkey", "deceive_turnkey", "pay_turnkey", "evidence:", "speak:", "question:", "speak_for:")  # the law's choices that need a roll
STRIKES = 3  # of the people a hidden hero could strike first


def _said(words: str) -> str:
    return f"I {words}.".replace(" your ", " my ")


def asked_cards(simulation: Mapping[str, Any]) -> list[Suggestion]:
    """The answer to a guard who has told a hooded stranger to show their face: before anything else."""
    from app.apps.rpg.rules.intrigue.guise import OFF
    from app.apps.rpg.rules.intrigue.uncover import waiting
    from app.apps.rpg.session.turn.suggestions import card

    if not waiting(simulation):
        return []
    return [card("Show your face", "I show my face.", "stealth", OFF)]


def law_cards(simulation: Mapping[str, Any], *, held: bool) -> list[Suggestion]:
    """What the hero can do in the cells and before the court (``held``); or, free, on the day of a hearing: give
    themself up, or say what they saw; at a jail, the evidence chest."""
    from app.apps.rpg.rules.crime.cells_ways import EVIDENCE
    from app.apps.rpg.rules.crime.dealings import PREFIX, choices as law_choices
    from app.apps.rpg.rules.crime.others_court import SPEAK_AGAINST, SPEAK_FOR
    from app.apps.rpg.session.turn.suggestions import card

    def words(choice: str, name: str) -> str:
        return f"{name} (a roll)" if choice.removeprefix(PREFIX).startswith(ROLLED) else name

    now = (PREFIX + "appear", f"{PREFIX}{SPEAK_AGAINST}:", f"{PREFIX}{SPEAK_FOR}:", f"{PREFIX}{EVIDENCE}:")
    return [card(name, f"I {name[:1].lower()}{name[1:]}.".replace("yourself", "myself").replace("for you.", "for me.").replace("let you", "let me").replace("your way", "my way"), "law", choice)
            for choice, name in law_choices(simulation) if held or choice.startswith(now)]


def stealth_cards(simulation: Mapping[str, Any]) -> list[Suggestion]:
    """The look to take off and those the pack holds; hiding, and what a hidden hero can do."""
    from app.apps.rpg.rules.intrigue.guise import OFF, PREFIX
    from app.apps.rpg.rules.intrigue.uncover import waiting
    from app.apps.rpg.session.turn.suggestions import card

    offered = choices(simulation)
    cards = [card("Take off the guise", "I take off the guise.", "stealth", OFF, group="more")
             ] if S.worn(simulation) and not waiting(simulation) else []
    looks = [(choice, words) for choice, words in offered if choice.startswith(PREFIX) and choice != OFF][:MOST]
    return _hiding(simulation) + _held(simulation, offered) + cards + [card(words[:1].upper() + words[1:], _said(words), "stealth", choice, group="more")
                    for choice, words in looks]


def _held(simulation: Mapping[str, Any], offered: list[tuple[str, str]]) -> list[Suggestion]:
    """Somebody held here: to see them, where a guard would let the hero in, and every way to get them out."""
    from app.apps.rpg.rules.crime.visiting import may_ask
    from app.apps.rpg.rules.intrigue import free_ways
    from app.apps.rpg.rules.intrigue.freeing import name_of
    from app.apps.rpg.session.turn.suggestions import card

    def rolled(choice: str) -> str:
        return " (a roll)" if choice.removeprefix(free_ways.PREFIX).partition("|")[0] in free_ways.ROLLED else ""

    return [*(card(f"Ask to see {name_of(simulation, npc)} in the cells", f"I ask to see {name_of(simulation, npc)}.",
                   "talk", npc) for npc in may_ask(simulation)),
            *(card(words[:1].upper() + words[1:] + rolled(choice), _said(words), "stealth", choice, group="more")
              for choice, words in offered if choice.startswith(free_ways.PREFIX))]


def _hiding(simulation: Mapping[str, Any]) -> list[Suggestion]:
    """Out of hiding, or a blow from it; into it, where there is somebody to hide from and somewhere to do it."""
    from app.apps.rpg.rules.crime import law as L
    from app.apps.rpg.rules.crime import notice as N
    from app.apps.rpg.rules.intrigue.hiding import HIDE, OUT, concealed, may_try
    from app.apps.rpg.session.turn.suggestions import card

    awake = N.present(simulation).awake
    if concealed(simulation) is None:
        return [card("Try to hide here (a roll)", "I hide here.", "stealth", HIDE, group="more")
                ] if awake and may_try(simulation) else []
    names = [(npc_id, N.named(L.world_of(simulation), [npc_id])) for npc_id in awake[:STRIKES]]
    return [card("Come out of hiding", "I come out of hiding.", "stealth", OUT, group="more"),
            *(card(f"Strike {name} from hiding", f"I attack {name} from hiding.", "attack", npc_id, group="more")
              for npc_id, name in names)]


__all__ = ["MOST", "asked_cards", "law_cards", "stealth_cards"]
