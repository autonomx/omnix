"""Consequences: facts the world remembers, and what they change (evolution roadmap EV-1). Pure.

A decision leaves facts behind. A quest way's ``sets`` (``[{"fact": id, "value": v}]``, beside its ``told``) is
written when the way is taken, and a quest's own ``sets`` when it is completed (an ending): ``FactSet``, known to the
hero, who saw it happen. Each fact may carry the author's line for it ("The engine is the guilds' now"), which the
journal's "What has changed" shows while the fact holds and the hero knows it.

The world's ``fact_effects`` play section says what a fact changes. Each entry is a condition on facts (``when``:
``{fact id: value}``, all of which must hold; empty, it always holds) and one effect, read by the rule that owns that
mechanic:

- ``price``: ``{"provider" | "region": id, "percent": n}``, a seller's or a region's prices moved
  (``rules/economy/trade.py``, ``price_factor``);
- ``waive``: ``{"provider": id, "offer": key, "days": n}``, an offer given free once (a new arrival's first night),
  while the condition holds, or with ``days`` each time for that many days after it came to hold (``waived``);
- ``closes``: ``{"provider": id}``, a seller who no longer trades (``trade.sellers_here``);
- ``place``: ``{"location": id, "line": text}``, a line added to a place's description (``place_lines``);
- ``whereabouts``: ``{"npc": id, "location": id, "activity": text}``, a person's day replaced: they keep to one place,
  or, with no place, they are gone (``rules/routines.py``, ``moved_people``);
- ``standing``: ``{"group": id, "delta": n}``, a group's standing with the hero moved, once, when the condition comes
  to hold (``StandingChanged``; a change of band is told);
- ``quest``: ``{"opens" | "closes": id}``, a quest offered to the hero or closed to them, once, when the condition comes
  to hold; a quest's own ``requires`` and ``forbids`` facts gate its offer too (``quest_open``). A story thread's act
  is closed only while held or offered, and its thread writes a replacement (main-story.md, Q-120); what an act or a
  force's move closes, only while the hero has not taken it up;
- ``pressure``: ``{"id": pressure id, "delta": n}``, a pressure moved, once, when the condition comes to hold
  (``rules/pressures.py``, ``fact_pulls``), carrying the package's source in its cause;
- ``character``: ``{"npc": id, "trait": name, "delta": 1 or -1}`` or ``{"npc": id, "leaning": name, "stance": "for" or
  "against"}``, who someone is moved one step, each time the condition comes to hold (``rules/character/author.py``).

Group standing is shown in words, by band (``standing_band``); a group's members (``group_members``, the play
section, or ``members`` on the group) answer for it in conversation.
"""
from __future__ import annotations

from collections.abc import Callable, Iterable, Mapping, Sequence
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_int as _int, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections, facts_book
from app.apps.rpg.foundation.state.changes import (
    EndingShut,
    LayerSettled,
    MarketGoodsMoved,
    QuestionLetLie,
    QuestOffered,
    QuestStatusChanged,
    QuestStepCompleted,
    ServiceReserved,
    STANDING_BANDS,
    StandingChanged,
    StateChange,
    standing_band,
    StockTaken,
    TradeRemembered,
)
from app.apps.rpg.foundation.state.proposals import Folded
from app.apps.rpg.rules import later
from app.apps.rpg.rules.deeds import deed_facts
from app.apps.rpg.foundation.state.place_condition import any_hurt
from app.apps.rpg.rules.direction import allows, counted
from app.apps.rpg.rules.quest import layers, promises
from app.apps.rpg.rules.quest.layers import endings_of, layer_named
from app.apps.rpg.rules.secrets import names_a_secret


BANDS = STANDING_BANDS
EPILOGUE_MADE = 6  # how many of the outcomes a campaign made up its ending tells: the latest
# How a group is said to look on the hero, by band.
REGARD = {"trusted": "with trust", "respected": "with respect", "neutral": "with neither trust nor suspicion",
          "wary": "warily", "hostile": "with hostility"}
QUEST_STANDING = 5  # what a quest done for one of a group's people is worth with the group (quests.md)


def world_facts(simulation: Mapping[str, Any]) -> dict[str, dict[str, Any]]:
    return {str(fact): _d(row) for fact, row in _d(_sections.world_facts_of(simulation)).items()}


def fact_value(simulation: Mapping[str, Any], fact_id: str) -> Any:
    return world_facts(simulation).get(fact_id, {}).get("value")


def holds(when: Mapping[str, Any], facts: Mapping[str, Mapping[str, Any]]) -> bool:
    """Whether every fact of ``when`` stands in ``facts`` with its value."""
    return all(fact in facts and facts[fact].get("value") == value for fact, value in when.items())


def fact_effects(simulation: Mapping[str, Any]) -> list[dict[str, Any]]:
    """The world's ``fact_effects`` (its play section, kept in the world model)."""
    return [_d(row) for row in _l(_d(_sections.world_model_of(simulation)).get("fact_effects")) if isinstance(row, Mapping)]


def holding(simulation: Mapping[str, Any], effect: str) -> list[dict[str, Any]]:
    """The ``effect`` of every entry whose condition holds now."""
    return [_d(row.get(effect)) for row in _rows_holding(simulation, effect)]


def _rows_holding(simulation: Mapping[str, Any], effect: str) -> list[dict[str, Any]]:
    facts = world_facts(simulation)
    return [row for row in fact_effects(simulation)
            if isinstance(row.get(effect), Mapping) and holds(_d(row.get("when")), facts)]


# -- read by the rules that own each mechanic ------------------------------------------------------------------

def price_factor(simulation: Mapping[str, Any], provider_id: str, location_id: str) -> tuple[float, list[str]]:
    """How the world's facts move a seller's prices: the factor and why (trade's price)."""
    region = _s(_d(_d(_d(_sections.world_model_of(simulation)).get("locations")).get(location_id)).get("region_id"))
    factor, why = 1.0, []
    for row in _rows_holding(simulation, "price"):
        effect = _d(row.get("price"))
        if provider_id and _s(effect.get("provider")) == provider_id or region and _s(effect.get("region")) == region:
            percent = int(effect.get("percent") or 0)
            factor *= max(0.0, 1 + percent / 100)
            if _s(effect.get("why")) and later.known_all(simulation, _d(row.get("when"))):
                why.append(_s(effect.get("why")))  # a reason the hero has not heard is not told with the price
    return factor, why


def _waiver_fact(provider_id: str, offer_key: str) -> str:
    return f"waived:{provider_id}:{offer_key}"


def _waiver_since(provider_id: str, offer_key: str) -> str:
    return f"waived-since:{provider_id}:{offer_key}"


def waived(simulation: Mapping[str, Any], provider_id: str, offer_key: str) -> str:
    """Why the offer is free ("" when it is not): a waiver that holds and has not been used; one with ``days`` is
    free each time for that many days after its condition came to hold (main-story.md, State section)."""
    from app.apps.rpg.rules.routines import clock

    for row in _rows_holding(simulation, "waive"):
        effect = _d(row.get("waive"))
        if _s(effect.get("provider")) != provider_id or _s(effect.get("offer")) != offer_key:
            continue
        why = _s(effect.get("why")) if later.known_all(simulation, _d(row.get("when"))) else ""
        why = why or "it is on the house"  # an empty reason would mean "not free"
        days = effect.get("days")
        if isinstance(days, int) and days > 0:
            since = fact_value(simulation, _waiver_since(provider_id, offer_key))
            if isinstance(since, int) and clock(simulation) < since + days * 24 * 60:
                return why
            continue
        if fact_value(simulation, _waiver_fact(provider_id, offer_key)) is not True:
            return why
    return ""


def _lasting_waiver(simulation: Mapping[str, Any], provider_id: str, offer_key: str) -> bool:
    return any(_s(effect.get("provider")) == provider_id and _s(effect.get("offer")) == offer_key
               and isinstance(effect.get("days"), int) and effect["days"] > 0 for effect in holding(simulation, "waive"))


def closed_providers(simulation: Mapping[str, Any]) -> set[str]:
    """Who sells and serves nothing now: closed by a fact, or at a place that can't be used
    (building-and-places.md, 3.1)."""
    from app.apps.rpg.rules import whose_place

    return ({_s(effect.get("provider")) for effect in holding(simulation, "closes") if _s(effect.get("provider"))}
            | whose_place.closed_providers(simulation))


def moved_people(simulation: Mapping[str, Any], minute: int | None = None) -> dict[str, tuple[str, str]]:
    """The people whose day the world's facts replaced: where they keep to now, and doing what ("" place: gone). At a
    ``minute`` outside the hours an effect names, nobody finds them."""
    return {_s(effect.get("npc")): (_s(effect.get("location")), _s(effect.get("activity")))
            if minute is None or _within(effect, minute) else ("", "")
            for effect in holding(simulation, "whereabouts") if _s(effect.get("npc"))}


def _within(effect: Mapping[str, Any], minute: int) -> bool:
    start, end = effect.get("from_hour"), effect.get("to_hour")
    if not isinstance(start, int) or not isinstance(end, int):
        return True
    hour = minute // 60 % 24
    return start <= hour < end if start < end else hour >= start or hour < end


def place_lines(simulation: Mapping[str, Any], location_id: str) -> list[str]:
    """What the world's facts, and the place's condition, add to its description."""
    from app.apps.rpg.rules.places import condition

    hurt = condition.line_of(simulation, location_id) if any_hurt(simulation) else ""
    return [*([hurt] if hurt else []),
            *(_s(effect.get("line")) for effect in holding(simulation, "place")
              if _s(effect.get("location")) == location_id and _s(effect.get("line")))]


def quest_open(simulation: Mapping[str, Any], quest: Mapping[str, Any]) -> bool:
    """Whether a quest may be offered: its ``requires`` facts hold, its ``forbids`` do not, no effect closed it, and it
    doesn't wait for an old story to open it (finds-and-old-stories.md, 8)."""
    from app.apps.rpg.rules.finds import quests_waiting

    if quest_shut(simulation, quest) or _s(quest.get("quest_id") or quest.get("id")) in quests_waiting(simulation):
        return False
    return holds(_d(quest.get("requires")), world_facts(simulation)) and _askable(simulation, quest)


def quest_shut(simulation: Mapping[str, Any], quest: Mapping[str, Any]) -> bool:
    """Whether what happened rules a quest out, rather than holding it back: an effect closed it, or its ``forbids``
    hold."""
    forbids = _d(quest.get("forbids"))
    return (_s(quest.get("quest_id") or quest.get("id")) in {_s(effect.get("closes")) for effect in holding(simulation, "quest")}
            or bool(forbids) and holds(forbids, world_facts(simulation)))


def _askable(simulation: Mapping[str, Any], quest: Mapping[str, Any]) -> bool:
    """Whether a deep quest's first question can still be answered: nobody sends the hero after one that can't
    (deep-quests.md, 2). Every other quest can be asked."""
    rows = layers.layers_of(quest)
    return not rows or bool(rows[0].get("state")) or layers.answerable(simulation, quest, rows[0])


def group_members(simulation: Mapping[str, Any]) -> dict[str, str]:
    """Each person who answers for a group, by their id: the play section's, else a group's own ``members``, else the
    group a person's own lore names (``group_id``)."""
    world = _d(_sections.world_model_of(simulation))
    own = {str(npc_id): _s(_d(row).get("group_id")) for npc_id, row in _d(world.get("npcs")).items()
           if _s(_d(row).get("group_id"))}
    members: dict[str, str] = {}
    for group_id, row in _d(world.get("groups")).items():
        for npc_id in _l(_d(row).get("members")):
            members.setdefault(_s(npc_id), str(group_id))
    members = {**own, **members}  # a group's own members over a person's lore
    for row in _l(world.get("group_members")):
        for npc_id in _l(_d(row).get("members")):
            members[_s(npc_id)] = _s(_d(row).get("group_id"))
    return members


def standing_with(simulation: Mapping[str, Any], npc_id: str) -> tuple[str, int] | None:
    """The group a person answers for and its standing with the hero; None when they answer for none."""
    group = group_members(simulation).get(npc_id)
    if not group:
        return None
    return group, int(_d(_sections.group_standing_of(simulation)).get(group) or 0)


# -- what a turn led to ----------------------------------------------------------------------------------------

def _logged(simulation: Mapping[str, Any]) -> dict[str, dict[str, Any]]:
    return {_s(_d(row).get("quest_id") or _d(row).get("id")): _d(row)
            for row in _l(_d(_sections.quest_state_of(simulation)).get("quests"))}


def _quest_rows(simulation: Mapping[str, Any]) -> dict[str, dict[str, Any]]:
    """The world's quests, as the log holds them where it does."""
    world = {str(quest_id): _d(row) for quest_id, row in _d(_d(_sections.world_model_of(simulation)).get("quests")).items()}
    return {**world, **_logged(simulation)}


def _sets_of_way(quest: Mapping[str, Any], step_id: str, branch: int | None) -> list[dict[str, Any]]:
    step = next((_d(row) for row in _l(quest.get("steps")) if _s(_d(row).get("id")) == step_id), {})
    ways = _l(step.get("any_of"))
    way = _d(ways[branch]) if ways and branch is not None and branch < len(ways) else step
    return [_d(row) for row in _l(way.get("sets")) if _s(_d(row).get("fact"))]


def _layer_sets(quest: Mapping[str, Any], change: LayerSettled | EndingShut | QuestionLetLie) -> tuple[list[dict[str, Any]], str]:
    """What a deep quest's ending writes, one whose check failed by its failure's outcome, or a question let lie; the
    world's own closing of one writes nothing. Their lines were told where they happened (deep-quests.md, 8)."""
    layer = layer_named(quest, change.layer_id)
    if isinstance(change, QuestionLetLie):
        fact = "" if change.by_world else _s(_d(layer.get("let_lie")).get("fact"))
        told = _s(_d(layer.get("let_lie")).get("line"))
        return [{"fact": fact, "told": told}] if fact else [], f"{change.quest_id}:{change.layer_id}:let_lie"
    ending = next((row for row in endings_of(layer) if _s(row.get("id")) == change.ending_id), {})
    failed = isinstance(change, EndingShut) or change.failed
    rows = _l((_d(ending.get("failure")) if failed else ending).get("sets"))
    return [_d(row) for row in rows if _s(_d(row).get("fact"))], f"{change.quest_id}:{change.layer_id}:{change.ending_id}"


def turn_facts(simulation: Mapping[str, Any], applied: Sequence[StateChange]) -> tuple[list[StateChange], list[str]]:
    """The facts the turn's quest steps and endings write, claim or leave for their day (delayed-consequences.md, 3),
    then those the world's author hung on its other deeds (``deed_facts``, 5), then the waivers it used up; and what
    the hero is told of it. Once, at the turn's end."""
    quests = _quest_rows(simulation)
    changes: list[StateChange] = []
    lines: list[str] = []
    so_far = dict(_d(_sections.world_facts_of(simulation)))
    for change in applied:
        if isinstance(change, QuestStepCompleted):
            rows = _sets_of_way(quests.get(change.quest_id, {}), change.step_id, change.branch)
            source = f"{change.quest_id}:{change.step_id}"
        elif isinstance(change, QuestStatusChanged) and change.status == "completed":
            rows = [_d(row) for row in _l(quests.get(change.quest_id, {}).get("sets")) if _s(_d(row).get("fact"))]
            source = change.quest_id
        elif isinstance(change, (LayerSettled, EndingShut, QuestionLetLie)):
            rows, source = _layer_sets(quests.get(change.quest_id, {}), change)
        else:
            continue
        made, said = later.sort_rows(simulation, rows, source=source, known=True, facts=so_far)
        changes += made
        # a deep quest's ending was told where it happened, in a line of its own (deep-quests.md, 8)
        lines += said if isinstance(change, (QuestStepCompleted, QuestStatusChanged)) else later.claims_told(made, said)
        if isinstance(change, QuestStatusChanged):
            thanks, said = _groups_thanks(simulation, quests.get(change.quest_id, {}))
            changes += thanks
            lines += said
    for source, rows, counted_once in deed_facts(simulation, applied):
        made, said = later.sort_rows(simulation, rows, source=source, known=True, facts=so_far)
        changes += [counted_once, *made]
        lines += said
    return [*changes, *_used_waivers(simulation, applied)], lines


def _groups_thanks(simulation: Mapping[str, Any], quest: Mapping[str, Any]) -> tuple[list[StateChange], list[str]]:
    """What the group its giver answers for makes of a quest done for them (quests.md): ``QUEST_STANDING``. Not of a
    broker's job, which has its own (``rules/brokers/outcomes.py``), nor where the world's author wrote what the quest's
    own facts do to that group. The playtest: four bounties for the Wardens' captain left the Wardens as they were."""
    giver = _s(quest.get("giver_id") or quest.get("offered_by"))
    stands = standing_with(simulation, giver) if giver and not quest.get("broker") else None
    if stands is None or promises.names(quest, group=stands[0]):  # what the quest pays says itself what they make of it
        return [], []
    group, was = stands
    written = {_s(_d(row).get("fact")) for row in _l(quest.get("sets"))} | {
        _s(_d(row).get("fact")) for step in _l(quest.get("steps")) for way in [_d(step), *_l(_d(step).get("any_of"))]
        for row in _l(_d(way).get("sets"))}
    if any(_s(_d(row.get("standing")).get("group")) == group and written & set(_d(row.get("when")))
           for row in fact_effects(simulation)):
        return [], []
    band = standing_band(min(100, was + QUEST_STANDING))
    name = _s(_d(_d(_d(_sections.world_model_of(simulation)).get("groups")).get(group)).get("name"))
    said = [f"{name} now regards you {REGARD[band]}."] if name and band != standing_band(was) else []
    return [StandingChanged(group_id=group, delta=QUEST_STANDING, source=_s(quest.get("quest_id") or quest.get("id")))], said


def _used_waivers(simulation: Mapping[str, Any], applied: Sequence[StateChange]) -> list[StateChange]:
    """A waiver taken up this turn is used: its fact is written, so it is not given again."""
    offers = {_s(_d(offer).get("offer_id")): (str(provider), _d(offer))
              for provider, rows in _d(_d(_sections.world_model_of(simulation)).get("offers")).items()
              for offer in _l(rows)}
    taken: list[tuple[str, dict[str, Any]]] = []
    for change in applied:
        if isinstance(change, (ServiceReserved, StockTaken)) and change.offer_id in offers:
            provider, offer = offers[change.offer_id]
            taken.append((provider, {**offer, "offer_key": _s(offer.get("offer_key"))
                                     or change.offer_id.rsplit(":", 1)[-1]}))
    # a market good given free (world-economy.md, section 9): a holder's goods moved to the hero for nothing
    given = {change.provider_id for change in applied
             if isinstance(change, TradeRemembered) and change.deal == "bought" and change.copper == 0}
    for change in applied:
        for move in change.moves if isinstance(change, MarketGoodsMoved) else []:
            move = _d(move)
            holder, definition = _s(move.get("holder")), _s(move.get("definition"))
            if holder in given and int(move.get("delta") or 0) < 0:
                taken += [(holder, _d(offer)) for offer in _l(_d(_d(_sections.world_model_of(simulation))
                                                                 .get("offers")).get(holder))
                          if _s(_d(offer).get("market_good")) == definition]
    used: dict[str, StateChange] = {}
    for provider, offer in taken:
        key = _s(offer.get("offer_key"))
        if key and waived(simulation, provider, key) and not _lasting_waiver(simulation, provider, key) \
                and _waiver_fact(provider, key) not in used:
            used[_waiver_fact(provider, key)] = later.write(simulation, _waiver_fact(provider, key), True,
                                                            source="waiver")[0][0]
    return list(used.values())


def effects_come(simulation: Mapping[str, Any], before: Mapping[str, Mapping[str, Any]],
                 *, after: Mapping[str, Mapping[str, Any]], known: Callable[[Iterable[str]], bool],
                 groups: Mapping[str, Any] | None = None) -> tuple[list[StateChange], list[str]]:
    """The one-time effects of the conditions that came to hold between ``before`` and ``after`` (the facts as one
    moment of a pass found and left them, ``rules/later.py`` ``FactPass``), and how to say it: an effect's line and a
    change of band only to a hero who knew the facts behind it as they were (``known``); a quest opened or closed
    always, since the log shows it."""
    changes: list[StateChange] = []
    lines: list[str] = []
    standing = {str(group): int(value) for group, value in _d(_sections.group_standing_of(simulation)).items()}
    names = {str(group): _s(_d(row).get("name")) or str(group)
             for group, row in _d(groups if groups is not None else _d(_sections.world_model_of(simulation)).get("groups")).items()}
    quests, logged = _quest_rows(simulation), _logged(simulation)
    for row in fact_effects(simulation):
        when = _d(row.get("when"))
        if not when or holds(when, before) or not holds(when, after):
            continue  # one-time effects fire when their condition comes to hold
        heard = known(when)
        if isinstance(row.get("standing"), Mapping):
            effect = _d(row["standing"])
            group, delta = _s(effect.get("group")), int(effect.get("delta") or 0)
            if group and delta:
                was = standing.get(group, 0)
                standing[group] = max(-100, min(100, was + delta))
                changes.append(StandingChanged(group_id=group, delta=delta, source=",".join(sorted(when))))
                if heard and standing_band(standing[group]) != standing_band(was):
                    lines.append(f"{names.get(group, group)} now regards you {REGARD[standing_band(standing[group])]}.")
        if isinstance(row.get("quest"), Mapping):
            effect = _d(row["quest"])
            opens, closes = _s(effect.get("opens")), _s(effect.get("closes"))
            if opens in quests and _s(quests[opens].get("status") or "available") == "available":
                quest = quests[opens]
                giver = _s(quest.get("giver_id") or quest.get("offered_by")) or "world"
                changes.append(QuestOffered(quest_id=opens, npc_id=giver, quest={**quest, "status": "available"}))
                lines.append(f"A new quest is open to you: {_s(quest.get('title')) or opens}.")
            # One the log holds is failed; one it does not is never offered (``quest_open``).
            closing = _s(logged.get(closes, {}).get("status"))
            act = isinstance(logged.get(closes, {}).get("arc"), Mapping)
            # What an act or a force's move wrote names its source; the world author's own effects name none.
            if (act or row.get("source")) and closing in {"active", "inactive", "awaiting_chapter"}:
                pass  # one the hero has taken up is theirs: no effect closes it (main-story.md, 3; Q-120)
            elif _l(logged.get(closes, {}).get("layers")) and closing in {"active", "inactive", "completed"}:
                from app.apps.rpg.rules.quest.settling import closed_by_world

                # One that never finished fails; one that has keeps what it settled (deep-quests.md, 8).
                ended = closed_by_world(logged[closes])
                changes += ended
                if any(isinstance(change, QuestStatusChanged) for change in ended):
                    lines.append(f"{_s(logged[closes].get('title')) or closes} is closed to you now.")
            elif act and closing in {"held", "available"}:  # closed: its thread writes a replacement (Q-120)
                changes.append(QuestStatusChanged(quest_id=closes, status="expired"))
            elif closes in logged and closing in {"available", "active", "inactive", "awaiting_chapter"}:
                changes.append(QuestStatusChanged(quest_id=closes, status="failed"))
                lines.append(f"{_s(logged[closes].get('title')) or closes} is closed to you now.")
            elif closes in logged and closing == "held":  # never offered: it lapses unseen
                changes.append(QuestStatusChanged(quest_id=closes, status="expired"))
        if isinstance(row.get("waive"), Mapping) and isinstance(_d(row["waive"]).get("days"), int):
            # A lasting waiver counts its days from when its condition came to hold.
            from app.apps.rpg.rules.routines import clock

            effect = _d(row["waive"])
            changes += later.write(simulation, _waiver_since(_s(effect.get("provider")), _s(effect.get("offer"))),
                                   clock(simulation), source="waiver")[0]
        if isinstance(row.get("captive"), Mapping):  # somebody taken (stealth-and-intrigue.md, 15)
            from app.apps.rpg.rules.intrigue.captives_taken import by_fact

            taken = by_fact(simulation, _d(row["captive"]))
            if not taken:
                continue  # whoever holds them already keeps them, and nothing is told
            changes += taken
        if heard and _s(row.get("told")):
            lines.append(_s(row.get("told")))
    from app.apps.rpg.rules.places.outcomes import places_come

    return [*changes, *places_come(simulation, before, after)], lines


def _fact_keys(value: Any) -> Iterable[str]:
    """Every fact a quest's, a goal's or an effect's structure names: a ``fact`` written, the keys of a
    ``requires``/``forbids``/``when``/``unless`` condition."""
    if isinstance(value, Mapping):
        if isinstance(value.get("fact"), str):
            yield value["fact"]
        for key in ("requires", "forbids", "when", "unless"):
            if isinstance(value.get(key), Mapping):
                yield from (str(fact) for fact in value[key])
        for item in value.values():
            yield from _fact_keys(item)
    elif isinstance(value, (list, tuple)):
        for item in value:
            yield from _fact_keys(item)


def authored_outcome(simulation: Mapping[str, Any], fact_id: str) -> bool:
    """Whether ``fact_id`` is one the world's author ties to the hero's deeds: written by a quest's way or ending,
    a deed's entry (``deed_facts``) or a beat of a person's goal, or read by a quest's offer, a beat, a later fact's
    ``unless`` or a fact effect, or one of a game master's story's own facts (its ways, endings and failure read them:
    dynamic-quests.md, 2). The game master never sets one (EV-0's bounds)."""
    world = _d(_sections.world_model_of(simulation))
    stories = {_s(_d(row).get("quest_id")) for row in _l(_d(_sections.quest_state_of(simulation)).get("quests"))
               if _d(row).get("story") is True and _s(_d(row).get("quest_id"))}
    if any(fact_id.startswith(f"quest:{quest_id}:") for quest_id in stories):
        return True
    goals = [_d(routine).get("goals") for routine in _l(world.get("routines"))]
    return fact_id in set(_fact_keys([_d(world.get("quests")), goals, _l(world.get("fact_effects")), _l(world.get("deed_facts")),
                                      _l(_d(world.get("place_works")).get("place_outcomes"))]))


def fold_fact(document: Mapping[str, Any], payload: Mapping[str, Any]) -> "Folded":
    """A fact the game master proposes (EV-0), or a consequence brought forward: folded in when its id is a fact's,
    it contradicts no fact that holds (by id and value), it is no fact or line proposed before, and its line names no
    secret; within the day's limit. One with ``after_days`` waits for its day (delayed-consequences.md, section 6)."""
    from app.apps.rpg.foundation.state.proposals import refused
    from app.apps.rpg.rules import later_game_master

    simulation = _d(_sections.simulation_state_of(document))
    fact_id, told = _s(payload.get("fact")), _s(payload.get("told"))
    value = payload.get("value", True)
    if not fact_id or not isinstance(value, (str, int, bool)) or ":" in fact_id and fact_id.startswith("waived:"):
        return refused("no fact named")
    held = world_facts(simulation).get(fact_id)
    if held is not None and not facts_book.holds_already(held, value):
        return refused(f"it contradicts {fact_id} = {held.get('value')!r}, which holds")
    if held is not None:
        return refused(f"{fact_id} already holds")
    if authored_outcome(simulation, fact_id):
        return refused(f"{fact_id} is an outcome the world's author left to the hero")
    if names_a_secret_here(simulation, told):
        return refused("its line names a secret")
    waits = later_game_master.is_later(payload)
    wrong = later_game_master.told_before(simulation, fact_id, told) or (
        later_game_master.wrong(simulation, payload) if waits else "")
    if wrong:
        return refused(wrong)
    answering = _s(payload.get("direction"))  # a standing direction it answers (Q-49)
    limit = allows(simulation, "fact", answering=answering)
    if limit:
        return refused(limit)
    if waits:
        return Folded([later_game_master.left_for_its_day(simulation, payload),
                       counted(simulation, "fact", answering=answering)])
    made, said = later.write(simulation, fact_id, value, source="game_master", known=payload.get("known") is not False,
                             told=told)
    return Folded([*made, counted(simulation, "fact", answering=answering)], told=said)


def fold_complication(document: Mapping[str, Any], payload: Mapping[str, Any]) -> "Folded":
    """A complication in the current scene (EV-0): a fact with its line, one a scene, within the day's limit."""
    from app.apps.rpg.foundation.state.proposals import refused
    from app.apps.rpg.rules.routines import hero_location

    simulation = _d(_sections.simulation_state_of(document))
    scene = hero_location(simulation)
    told = _s(payload.get("told"))
    if not told or names_a_secret_here(simulation, told):
        return refused("a complication needs a line, and names no secret")
    answering = _s(payload.get("direction"))  # a standing direction it answers (Q-49)
    limit = allows(simulation, "complication", scene=scene, answering=answering,
                   turn=_sections.played_turns_of(document) + 1)
    if limit:
        return refused(limit)
    fact_id = f"complication:{_s(payload.get('id')) or len(world_facts(simulation)) + 1}"
    made, said = later.write(simulation, fact_id, True, source="game_master", told=told)
    return Folded([*made, counted(simulation, "complication", scene=scene, answering=answering)], told=said)


def names_a_secret_here(simulation: Mapping[str, Any], text: str, *, except_secret: str = "") -> bool:
    """Whether ``text`` tells a secret one of the world's people keeps (but ``except_secret``: an author's story
    about that secret, Q-39)."""
    from app.apps.rpg.rules.contracts import secrets_held

    held = [secret for secret in secrets_held(_d(_sections.world_model_of(simulation)).get("npcs"))
            if not except_secret or secret != except_secret]
    return bool(text) and names_a_secret(text, held)


def what_has_changed(simulation: Mapping[str, Any]) -> list[str]:
    """The journal's "What has changed": the line, and then the cause, of each fact as the hero knows it."""
    return facts_book.journal_lines(world_facts(simulation))


def epilogue(simulation: Mapping[str, Any], applied: Iterable[StateChange]) -> list[str]:
    """An ending's epilogue: when the turn completes a finale, the line of each known fact that outlasts it, in fact
    order (the narrator phrases them; the claim checker holds the phrasing to them). The world's own facts are all told.
    Of what this campaign made up only the last ``EPILOGUE_MADE`` are (a quest's outcome before the game master's own),
    and never a passing scene or what a quest found out: a long campaign's ending read out ninety-seven lines, of carts
    and bells the hero had long since passed."""
    quests = _quest_rows(simulation)
    ended = any(isinstance(change, QuestStatusChanged) and change.status == "completed"
                and _s(quests.get(change.quest_id, {}).get("tier")) == "finale" for change in applied)
    if not ended:
        return []
    held = world_facts(simulation)
    facts = {fact_id: row for fact_id, row in facts_book.facts_as_known(held).items() if row["told"]
             and not fact_id.startswith("complication:") and not fact_id.endswith(":revealed")}
    in_order = sorted(facts, key=lambda fact_id: _int(held[fact_id].get("value_order")))
    made = [fact_id for fact_id in in_order
            if _s(held[fact_id].get("source")) == "game_master" or _s(held[fact_id].get("source")).startswith("gm:")]
    made.sort(key=lambda fact_id: _s(held[fact_id].get("source")) != "game_master")  # what the hero settled comes first
    passed = set(made[:-EPILOGUE_MADE])
    return [_s(facts[fact_id]["told"]) if fact_id in made else facts_book.line_and_cause(facts[fact_id])
            for fact_id in in_order if fact_id not in passed]


__all__ = ["BANDS", "closed_providers", "effects_come", "epilogue", "fact_effects", "fact_value", "turn_facts",
           "names_a_secret_here", "authored_outcome",
           "fold_complication", "fold_fact",
           "group_members", "holding", "moved_people", "place_lines", "price_factor", "quest_open", "quest_shut", "standing_band",
           "standing_with", "waived", "what_has_changed", "world_facts"]
