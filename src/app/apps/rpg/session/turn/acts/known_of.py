"""What the hero knows of one thing they wonder about ("who is the innkeeper?", "what do people say about Miri?", "what
would happen if I dropped my rations?"), told from the campaign with no time taken and nothing done: the entry of
somebody or something as the hero's own journal has it, a thing in the pack with who here would buy it, a skill, a ware on
sale with its price, or an honest word that nothing is known yet and who here could be asked
(docs/rpg/design/after-hollowmere-plan.md, 1b)."""
from __future__ import annotations

import re
from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.narration.lore_links import entry_view
from app.apps.rpg.rules.consequences import what_has_changed
from app.apps.rpg.rules.economy.trade import carried, who_buys
from app.apps.rpg.rules.player.progression import practice_words
from app.apps.rpg.rules.economy.wares import offers_told
from app.apps.rpg.rules.wording import sentence

MOST_TOLD = 3  # of what people have said of it, and of what is known of it
_SUBJECT = re.compile(r"\b(?:about|of|recall|remember)\s+(.+)", re.I | re.S)  # what a recall is of
_LEAST_LETTERS = 4  # a shorter word ("the", "any") says nothing of the subject


def known_of(document: Mapping[str, Any], entity_id: str) -> list[str]:
    """What the hero knows of ``entity_id``, in lines; an honest "nothing yet" where that is all there is."""
    simulation = _d(_sections.simulation_state_of(document))
    if item := carried(simulation).get(entity_id):
        return _thing(simulation, item)
    if entity_id.startswith("skill:"):
        return _skill(simulation, entity_id)
    return offers_told(simulation, (entity_id,)) or _entry(document, simulation, entity_id)


def facts_recalled(simulation: Mapping[str, Any], text: str) -> list[str]:
    """What the hero's journal has already of what ``text`` recalls: the lines of "What has changed" with half or more of
    the subject's words. A roll could fail to bring back what a quest had just told them (the Hollowmere month: "The
    heartbeat quickens each dawn", then "What do I know about the quickening beat?" and "Your mind comes back empty")."""
    subject = _SUBJECT.search(text)
    words = _stems(subject.group(1)) if subject else set()
    told = [line for line in what_has_changed(simulation) if words and 2 * len(words & _stems(line)) >= len(words)]
    return [f"You know: {line}" for line in told[-MOST_TOLD:]]


def _stems(text: str) -> set[str]:
    words = [word for word in re.findall(r"[^\W\d_]+", text.casefold()) if len(word) >= _LEAST_LETTERS]
    return {re.sub(r"(?<=\w{4})(?:ing|ed|es|s|e)$", "", word) for word in words}


def _entry(document: Mapping[str, Any], simulation: Mapping[str, Any], entity_id: str) -> list[str]:
    view = _d(entry_view(document, entity_id))
    learned, lore, name = _d(view.get("learned")), _d(view.get("lore")), _s(view.get("name"))
    if not view or not learned.get("known_as"):
        return [f"You know nothing of {name or 'that'} yet.{_who_to_ask(simulation, entity_id)}"]
    role, about = _s(lore.get("role")), _s(lore.get("description"))
    lines = [f"{sentence(name)}{f': {role}' if role else ''}. {about}".strip()]
    if (how := _s(lore.get("threat"))):
        lines.append(f"The threat it is: {how}.")
    lines += [f"You know: {_s(fact)}" for fact in _l(learned.get("facts"))[:MOST_TOLD]]
    lines += [f"You were told: {_s(said)}" for said in _l(learned.get("told"))[:MOST_TOLD]]
    with_you = _d(view.get("with_you"))
    if regard := _s(with_you.get("regard")):
        lines.append(f"Toward you: {regard}.")
    if bound := _s(with_you.get("family")):
        lines.append(f"They are {bound}.")
    if view.get("family") == "person" and not learned.get("told") and not learned.get("facts"):
        lines.append(f"Beyond that you have heard nothing said of them.{_who_to_ask(simulation, entity_id)}")
    return lines


def _who_to_ask(simulation: Mapping[str, Any], entity_id: str) -> str:
    """Who here could be asked instead; no one when the hero stands alone."""
    people = _d(_d(_sections.world_model_of(simulation)).get("npcs"))
    here = [_s(_d(people.get(who)).get("name")) for who in _l(_d(_sections.present_npc_state_of(simulation)).get("present_npc_ids"))
            if who != entity_id]
    names = [name for name in here if name][:MOST_TOLD]
    return f" You could ask {' or '.join([', '.join(names[:-1]), names[-1]] if len(names) > 1 else names)}." if names else ""


def _thing(simulation: Mapping[str, Any], item: Mapping[str, Any]) -> list[str]:
    name, about = _s(item.get("name")), _s(item.get("description"))
    count = int(item.get("quantity") or 1)
    buyers = who_buys(simulation, item)
    sold = f"Here {' and '.join(buyers[:MOST_TOLD])} would buy it." if buyers else "No one here buys the like."
    return [f"{sentence(name)}{f' (you carry {count})' if count > 1 else ''}. {about}".strip(),
            f"{sold} You only wondered: nothing is done with it. Put down, it would lie where you left it."]


def _skill(simulation: Mapping[str, Any], skill_id: str) -> list[str]:
    skill_id = skill_id.removeprefix("skill:")
    row = _d(_d(_d(_sections.player_state_of(simulation)).get("skills")).get(skill_id))
    name, about = _s(row.get("name")) or skill_id.replace("_", " "), _s(row.get("description"))
    if not row:
        return [f"You have no skill called {name}."]
    return [f"{sentence(name)}, rank {int(row.get('level') or 0)} ({practice_words(row)}). {about}".strip(),
            "Practice brings its next rank nearer, and a higher rank makes what you try with it likelier to come off."]


def nothing_done(document: Mapping[str, Any], topics: tuple[str, ...]) -> list[str]:
    """What is told of a line that turns something down or only remarks on it, with nobody it is said to."""
    if "declined" in topics:
        return ["You let it be, and nothing is done."]
    return ["You say it aloud, to no one in particular; nothing changes."] if "remarked" in topics else []


__all__ = ["facts_recalled", "known_of", "nothing_done"]
