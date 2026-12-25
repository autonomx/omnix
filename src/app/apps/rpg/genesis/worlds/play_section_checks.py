"""The play sections' reference checks that read the world beyond one section (guilds-and-fixers.md, 16; real-people.md,
1 and 3; gear-and-items.md, 5), split from ``world_play_sections`` (which calls them): a broker's group, people,
places and jobs; the real people's marks, profiles and wanted rows; gear properties and unique wares; and the
memberships a draft from before brokers keeps for the canon's brokers.
"""
from __future__ import annotations

from collections.abc import Iterable
from typing import Any, Mapping

from app.apps.rpg.foundation.state.pronouns import CHOICES as PRONOUNS
from app.apps.rpg.rules.quest.marks import way_marks

from .lore_sections import lore_rows
from .world_play_sections import (
    NAMES_PRICES,
    PlaySectionsDraft,
    WorldPlaySections,
    _mapping,
    _rows,
    _wanted_by_ok,
    parse_play_sections,
)


def gear_findings(canon: Mapping[str, Any], sections: WorldPlaySections) -> list[str]:
    """An item's authored property its kind may not carry, and a unique one a shop offers (gear-and-items.md
    section 5), and, in a world that says its things name their prices, a weapon or a thing to use without one: each
    keeps the world from publishing."""
    from app.apps.rpg.rules.interactions import ammunition
    from app.apps.rpg.rules.interactions.gear_items import derived, price_problem
    from app.apps.rpg.rules.interactions.gear_uses import known

    world = {"gear_words": _mapping(canon.get("gear_words"))}
    owed = canon.get(NAMES_PRICES) is True  # its things name their prices in points (action-points.md, 3)
    found: list[str] = [f"play_section_bad_ammunition:{_mapping(row).get('id') or 'unnamed'}"  # its own types (ammunition.md, 2)
                        for row in _rows(world["gear_words"].get("ammunition")) if ammunition.problem(row)]
    shots = {*ammunition.types_of(world), ammunition.NONE}
    unique: set[str] = set()
    for item in lore_rows(canon, "items"):
        item_id = str(_mapping(item).get("id") or "").strip()
        if not item_id:
            continue
        gear = derived(world, _mapping(item))
        found += [f"item_property_refused:{item_id}:{prop}" for prop in gear.get("dropped") or ()]
        # Something installed in a person is no weapon for its name, and what is refilled is never used up.
        installed = str(item.get("type") or "").casefold() == "augmentation" and not item.get("kind")
        if price_problem({**item, "gear": gear}, owed=owed and not installed and item.get("refillable") is not True):
            found.append(f"play_section_{'no' if item.get('points') is None else 'bad'}_price:items:{item_id}")
        effect = str(_mapping(item.get("use")).get("effect") or "").strip().casefold()
        if effect and not known(effect):  # what using it does, in words no rule reads
            found.append(f"play_section_unknown_use:items:{item_id}")
        named = str(_mapping(item).get("ammunition") or "").strip().casefold()
        if named and named not in shots:
            found.append(f"play_section_unknown_ammunition:items:{item_id}")
        found += [f"play_section_bad_{key}:items:{item_id}" for key in ammunition.loading_problems(item)]
        if gear.get("unique"):
            unique.add(item_id)
    for provider in sections.providers:
        found += [f"play_section_unique_offered:economy:{offer.item_id}" for offer in provider.sells
                  if offer.item_id in unique]
    found += [f"play_section_unknown_ammunition:bestiary:{creature.id}" for creature in sections.bestiary
              if creature.ammunition and creature.ammunition.casefold() not in shots - {ammunition.NONE}]
    defined = {str(_mapping(item).get("id") or "").strip() for item in lore_rows(canon, "items")}
    for quest in lore_rows(canon, "quests"):  # a reward given as an id is one of the world's things (ammunition.md, 5)
        rewards = _mapping(quest).get("rewards")
        found += [f"play_section_unknown_reward:quests:{_mapping(quest).get('id') or ''}"
                  for reward in (rewards if isinstance(rewards, (list, tuple)) else ())
                  if str(reward).strip().startswith("item:") and str(reward).strip() not in defined]
    return found


AMMUNITION_NOTES = ("play_section_shoots_by_name", "play_section_no_one_sells_a_shooter")  # they refuse nothing


def ammunition_notes(canon: Mapping[str, Any], sections: WorldPlaySections, abilities: Any) -> list[str]:
    """What an author should know of the world's weapons without being refused (ammunition.md, 2 and 5): one that shoots
    only by its name or a tag, so it uses no ammunition; and an ability that needs a shooting weapon where no one sells
    one, so the stalls sell a plain bow."""
    from app.apps.rpg.rules.ability_use import needs_a_shooter
    from app.apps.rpg.rules.combat.distance import ranged_item
    from app.apps.rpg.rules.interactions import ammunition
    from app.apps.rpg.rules.interactions.gear import KINDS, WEAPON
    from app.apps.rpg.rules.interactions.gear_items import derived

    world = {"gear_words": _mapping(canon.get("gear_words"))}
    found: list[str] = []
    shooters: set[str] = set()
    for item in map(_mapping, lore_rows(canon, "items")):
        kind = str(derived(world, item).get("kind") or "")
        if kind in ammunition.SHOOTING:
            shooters.add(str(item.get("id") or ""))
        elif kind in KINDS and KINDS[kind].family == WEAPON and kind != "thrown" and ranged_item(item):
            found.append(f"play_section_shoots_by_name:items:{item.get('id') or ''}")
    if not any(offer.item_id in shooters for provider in sections.providers for offer in provider.sells):
        found += [f"play_section_no_one_sells_a_shooter:progression:{_mapping(row).get('name') or ''}"
                  for row in abilities if needs_a_shooter(_mapping(row))]
    return found


POWER_NOTES = ("play_section_unknown_source", "play_section_unknown_harm")  # they refuse nothing


def power_notes(sections: WorldPlaySections, tree: Mapping[str, Any]) -> list[str]:
    """A creature's power of a source, or a kind of harm, that the world's ability tree doesn't name (powers.md, 7): it
    plays, under the engine's own word for it; a mark alone gives it nothing."""
    from app.apps.rpg.rules.powers import contract

    sources, kinds = contract.sources(tree), contract.harm_names(tree)
    found: list[str] = []
    for creature in sections.bestiary:
        named = {power.power for power in creature.powers} | ({creature.power_user} if creature.power_user else set())
        found += [f"play_section_unknown_source:bestiary:{creature.id}"] if named - set(sources) else []
        harms = {power.harm for power in creature.powers if power.harm}
        found += [f"play_section_unknown_harm:bestiary:{creature.id}"] if harms - set(kinds) else []
    return found


def called_by(creature: Mapping[str, Any]) -> list[str]:
    """The creatures one's powers call to fight beside it (fight-tactics.md, 12)."""
    from app.apps.rpg.rules.powers import leavings

    leaves = [leavings.leaves_of(power) for power in map(_mapping, _rows(creature.get("powers")))]
    return [left.creature for left in leaves if left is not None and left.summons]


def creature_findings(canon: Mapping[str, Any], sections: WorldPlaySections) -> list[str]:
    """A creature whose attacks, in its worst whole turn, do more than its level's band holds (action-points.md, 6):
    worked out with the fight's own rule, at each level it can be met at, before what its build, rank or phase adds
    once a turn. A rank its author gives it, or being a boss, raises the band by that rank's own. One that names no
    attacks isn't checked for that. A power prepared in the open does three times that top at most, and twice at least
    when its damage is all that has it prepared (powers.md, 7). One that is to keep away, always or in a phase, has a
    shot (fight-tactics.md, 13): its name and its traits count, which stand in its lore. None of its powers leaves a
    barrier: no creature puts one up (Q-961). One it calls to fight beside it is a creature of the world, and calls
    none of its own (12)."""
    from types import SimpleNamespace

    from app.apps.rpg.rules.budgets import budget
    from app.apps.rpg.rules.combat import foe_powers
    from app.apps.rpg.rules.combat.points import worst_turn
    from app.apps.rpg.rules.creature_kinds import levels_of, numbers_at
    from app.apps.rpg.rules.powers import leavings
    from app.apps.rpg.rules.ranks import RANK_TABLE, rank_of

    from .fight_checks import keeps_away_without_a_shot, names_moves
    from .published_world_setup import bestiary_mechanics

    named = {row.id for row in sections.bestiary if row.attacks or row.powers or names_moves(row)}
    if not named:
        return []
    world = {"world_model": {"budgets": [row.model_dump(mode="json") for row in sections.budgets]}}
    found: list[str] = []
    creatures = bestiary_mechanics(SimpleNamespace(canon=canon, revision=1)).get("creatures", {})
    for creature_id, row in creatures.items():
        if creature_id not in named:
            continue
        extra = max(0, int(RANK_TABLE[rank_of(row)]["damage"]))
        low, high = levels_of(row)
        wrong = {"creature_keeps_away_without_a_shot"} if keeps_away_without_a_shot(row) else set()
        if any((left := leavings.leaves_of(power)) and left.barrier for power in map(_mapping, _rows(row.get("powers")))):
            wrong.add("creature_power_leaves_a_barrier")
        for called in called_by(row):
            wrong |= {"summon_unknown_creature"} if called not in creatures else (
                {"summon_summons"} if called_by(creatures[called]) else set())
        for level in range(low, high + 1):
            met = {**row, **numbers_at(row, level)}
            top = budget(world, level).creature.damage_max.high + extra
            if row.get("attacks") and worst_turn(met) > top:
                wrong.add("turn_over_band")
            for power in foe_powers.powers_of(met):
                prepared, for_its_damage = foe_powers.in_the_open(power, met, top)
                does = int(power.get("damage_max") or 0)
                if prepared and does > foe_powers.AT_MOST * top:
                    wrong.add("power_too_strong")
                if for_its_damage and does < foe_powers.AT_LEAST * top:
                    wrong.add("power_too_weak_to_prepare")
        found += [f"play_section_{what}:bestiary:{creature_id}" for what in sorted(wrong)]
    return found


def broker_findings(sections: WorldPlaySections, *, known: Mapping[str, Any], npc_ids: set[str], group_ids: set[str],
                     place: Any) -> list[str]:
    """A broker's references (guilds-and-fixers.md, 16): a known group; keepers and workers who are its members in
    ``group_members`` (never assumed from text), no worker on two brokers; known places; rivals that exist; authored
    jobs' conditions; hireable goals' conditions and pay."""
    unknown: list[str] = []
    members = {npc: row.group_id for row in sections.group_members for npc in row.members}
    broker_ids = {broker.id for broker in sections.brokers}
    if len(broker_ids) != len(sections.brokers):
        unknown.append("play_section_broker_named_twice")
    working: dict[str, str] = {}
    for broker in sections.brokers:
        if broker.group_id not in group_ids:
            unknown.append(f"play_section_unknown_group:brokers:{broker.group_id}")
        for npc in (*broker.keeper_ids, *broker.worker_ids):
            if npc not in npc_ids:
                unknown.append(f"play_section_unknown_person:brokers:{npc}")
            elif members.get(npc) != broker.group_id:
                unknown.append(f"play_section_broker_not_member:{broker.id}:{npc}")
        for npc in broker.worker_ids:
            if working.setdefault(npc, broker.id) != broker.id:
                unknown.append(f"play_section_broker_worker_twice:{npc}")
        for location_id in broker.location_ids:
            place("brokers", location_id)
        for perk in broker.perks:
            for location_id in perk.location_ids:
                place("brokers", location_id)
            if perk.kind == "discount" and perk.shop_id not in npc_ids:
                unknown.append(f"play_section_unknown_person:brokers:{perk.shop_id}")
        unknown += [f"play_section_unknown_broker:brokers:{rival}" for rival in broker.rivals if rival not in broker_ids]
        for job in broker.jobs:
            if job.payer and job.payer not in npc_ids and not job.payer.startswith("treasury:"):
                unknown.append(f"play_section_unknown_payer:brokers:{job.payer}")
            for condition in job.conditions:
                ids, what = known.get(condition.kind, (None, ""))
                if ids is not None and condition.subject not in ids:
                    unknown.append(f"play_section_unknown_{what}:brokers:{condition.subject}")
    for routine in sections.routines:
        for goal in routine.goals:
            unknown += aspiration_findings(sections, routine.npc_id, goal, npc_ids)
            if goal.hire is None:
                continue
            ids, what = known.get(goal.hire.done_when.kind, (None, ""))
            if ids is not None and goal.hire.done_when.subject not in ids:
                unknown.append(f"play_section_unknown_{what}:routines:{goal.hire.done_when.subject}")
            if goal.hire.pay > 2 * hire_pay_bound(goal.hire.level or 1):
                unknown.append(f"play_section_hire_pay_too_high:{routine.npc_id}:{goal.goal_id}")
    return unknown


def hire_pay_bound(level: int) -> int:
    """The pay formula, in meals, at the grade a level reads as on a typical ladder (a grade each three levels):
    ``30 * 16**i // 10**i`` (guilds-and-fixers.md, 7)."""
    index = max(0, min(9, (max(1, level) - 1) // 3))
    return 30 * 16 ** index // 10 ** index


def _s_id(row: Any) -> str:
    return str(_mapping(row).get("id") or "").strip()


def people_findings(canon: Mapping[str, Any], sections: WorldPlaySections, *, npc_ids: set[str], item_ids: set[str],
                     group_ids: set[str], location_ids: set[str]) -> list[str]:
    """What is wrong with the real people's marks (real-people.md, 1 and 3): a way's marks by the rule a package's
    fold also uses (``rules/quest/marks.marks_problem``); a quest's item that is also someone's ware; a fact's or way's
    ``concerns`` naming nothing of the world; and an authored profile that cannot stand."""
    from app.apps.rpg.rules.conduct import ways as conduct_ways
    from app.apps.rpg.rules.dialogue.profiles import checked_profile
    from app.apps.rpg.rules.quest.marks import marks_problem, people_named

    found: list[str] = []
    wares = {offer.item_id for provider in sections.providers for offer in provider.sells if offer.item_id}
    concerned = npc_ids | group_ids | location_ids
    for quest in _rows(_mapping(canon).get("quests")):
        quest = _mapping(quest)
        earlier: set[str] = set()  # who an earlier step's ways name: whom ``sent_by`` may name
        for step_index, step in enumerate(_rows(quest.get("steps"))):
            step = _mapping(step)
            ways = _rows(step.get("any_of")) or [step.get("all_of") or step.get("conditions")]
            named: set[str] = set()
            for index, way in enumerate(ways):
                conditions = [_mapping(row) for row in _rows(_mapping(way).get("all_of") if isinstance(way, Mapping)
                                                             and "all_of" in way else way if isinstance(way, list)
                                                             else [way])]
                problem = marks_problem(step, index if _rows(step.get("any_of")) else 0, conditions, people=npc_ids,
                                        items=item_ids, earlier=set(earlier))
                named |= people_named(conditions)
                if problem:
                    found.append(f"play_section_bad_marks:quests:{quest.get('id')}:{step_index}:{index}:{problem}")
                marks = way_marks(step, index if _rows(step.get("any_of")) else 0)
                found += [f"play_section_quest_item_sold:quests:{item}" for item in _rows(marks.get("gives"))
                          if marks.get("needs") == "item" and item in wares]
                found += [f"play_section_unknown_concern:quests:{row}" for row in _rows(marks.get("concerns"))
                          if row not in concerned]
            found += [f"play_section_bad_marks:quests:{quest.get('id')}:{step_index}:{index}:{problem}"
                      for index, problem in conduct_ways.problems(step)]
            earlier |= named
    for knowledge in sections.knowledge:
        for fact in knowledge.facts:
            found += [f"play_section_unknown_concern:knowledge:{row}" for row in fact.concerns if row not in concerned]
    world = {"npcs": dict.fromkeys(npc_ids, {}), "groups": dict.fromkeys(group_ids, {}),
             "locations": dict.fromkeys(location_ids, {}), "items": [{"id": item} for item in item_ids]}
    characters = lore_rows(canon, "characters")
    # A profile names no secret of the world's, anyone's (as the fold checks a written one), not only its own person's.
    world_secrets = [secret for character in characters for secret in _rows(character.get("secrets"))
                     if isinstance(secret, str)]
    quest_ids = {_s_id(row) for row in lore_rows(canon, "quests")} - {""}  # its lore's, where it lists none
    found += kin_findings(characters, npc_ids)
    found += tie_findings(characters, npc_ids) + trade_findings(characters) + debt_findings(characters, npc_ids)
    for character in characters:
        recruitable, own = str(character.get("recruitable") or "").strip(), str(character.get("personal_story") or "").strip()
        if recruitable and recruitable not in ("never", "story"):  # party.md, 1
            found.append(f"play_section_bad_recruitable:characters:{character.get('id')}:{recruitable}")
        if own and own not in quest_ids:  # party.md, 7: one of the world's quests
            found.append(f"play_section_unknown_quest:characters:{character.get('id')}:{own}")
        if not isinstance(character.get("roams", False), bool):  # encounters.md: whether they live nowhere
            found.append(f"play_section_bad_roams:characters:{character.get('id')}")
        if character.get("heals") is not None and not isinstance(character.get("heals"), bool):
            found.append(f"play_section_bad_heals:characters:{character.get('id')}")  # disease-and-medicine.md, 6
        wanted_by = character.get("wanted_by")
        if wanted_by is not None and not _wanted_by_ok(wanted_by, sections):  # crime-and-law.md, 14
            found.append(f"play_section_bad_wanted_by:characters:{character.get('id')}")
        if character.get("profile") is None:
            continue
        _, reason = checked_profile(_mapping(character.get("profile")), world, world_secrets)
        if reason:
            found.append(f"play_section_bad_profile:characters:{character.get('id')}:{reason}")
    laws = {f"faction:{row.group_id}" for row in sections.watch if row.group_id}
    for quest in _rows(_mapping(canon).get("quests")):  # a pardon quest names a law with a watch (crime-and-law.md, 11)
        pardon = _mapping(quest).get("pardon")
        if pardon is not None and pardon not in laws:
            found.append(f"play_section_bad_pardon:quests:{_s_id(quest)}")
    return found


def layer_findings(canon: Mapping[str, Any], locations: Iterable[Mapping[str, Any]], *, npc_ids: set[str],
                   location_ids: set[str]) -> list[str]:
    """What is wrong with the places' spots and the quests' layers (deep-quests.md, sections 2 and 5)."""
    from app.apps.rpg.rules.quest.layer_checks import Known, layer_problems, spot_problems, spots_and_things

    rows = [_mapping(row) for row in locations]
    spots, things = spots_and_things(rows)
    known = Known(people=frozenset(npc_ids), places=frozenset(location_ids), spots=spots, things=things)
    found = [f"play_section_bad_spot:places:{problem}" for row in rows if row.get("spots")
             for problem in spot_problems(_s_id(row), row["spots"], known)]
    ids = [str(_mapping(spot).get("id") or "") for row in rows for spot in _rows(row.get("spots"))]
    found += [f"play_section_bad_spot:places:{spot_id}: another place has a spot of that id"
              for spot_id in sorted(set(ids)) if ids.count(spot_id) > 1]
    groups = {_s_id(row) for row in lore_rows(canon, "groups")}
    keeping = {_s_id(row) for row in lore_rows(canon, "characters") if row.get("secrets")}
    return found + [f"play_section_bad_layers:quests:{_s_id(quest)}: {problem}"
                    for quest in map(_mapping, lore_rows(canon, "quests")) if quest.get("layers")
                    for problem in [*layer_problems(quest, known),
                                    *_writing_problems(quest, {*npc_ids, *location_ids, *groups}, keeping)]]


def _writing_problems(quest: Mapping[str, Any], known: set[str], keeping: set[str]) -> list[str]:
    """What would leave a layer written in play nothing true to say. Its writer isn't told what somebody keeps, unless
    the author lets it (``may_use``), and so may not explain what is odd about them."""
    allowed = [str(entry_id) for entry_id in quest.get("may_use") or ()]
    found = [f"its writer may use {entry_id}, who is nobody" for entry_id in allowed if entry_id not in known]
    if quest.get("open") is True:
        end = _mapping(_mapping(quest["layers"][-1]).get("loose_end"))
        found += [f"it is open and its last loose end is about {who}, who keeps a secret its writer isn't told: name "
                  "them in may_use, or leave another loose end" for who in map(str, end.get("about") or ())
                  if who in keeping and who not in allowed]
    return found


def kin_findings(characters: list[Mapping[str, Any]], npc_ids: set[str]) -> list[str]:
    """What is wrong with the people's ``kin`` (family.md, sections 3 and 14): a row without an id, a word, or a
    person of the world; an id two different ties share; an unknown ``state`` or age band; and the one-partner
    invariant (one ``couple`` or ``wed`` partner each, none ``wed`` while a ``separated`` tie stands). The Forge, the
    editor and a bundle's checks refuse the same breaches."""
    from app.apps.rpg.foundation.state import kinship as K

    found: list[str] = []
    people: dict[str, dict[str, Any]] = {}
    for character in characters:
        person = _s_id(character)
        if not person:
            continue
        people[person] = {"kin": list(_rows(character.get("kin")))}
        band = character.get("age_band")
        if band is not None and band not in K.BANDS:
            found.append(f"play_section_bad_age_band:characters:{person}")
        called = character.get("pronouns")
        if called not in (None, "") and called not in PRONOUNS:
            found.append(f"play_section_bad_pronouns:characters:{person}")
        for row in _rows(character.get("kin")):
            row = _mapping(row)
            tie = K.tie_from_view(person, row, source="authored")
            if tie is None or str(row.get("with") or "") not in npc_ids:
                found.append(f"play_section_bad_kin:characters:{person}:{row.get('id') or '?'}")
            elif row.get("state") is not None and row.get("state") not in K.PARTNER_STATES:
                found.append(f"play_section_bad_kin_state:characters:{person}:{row.get('id')}")
    seen: dict[str, tuple[str, str, str]] = {}
    for person, row in sorted(people.items()):
        for raw in row["kin"]:
            tie = K.tie_from_view(person, _mapping(raw), source="authored")
            if tie is None:
                continue
            shape = (tie["kind"], tie["a"], tie["b"])
            if seen.setdefault(tie["id"], shape) != shape:
                found.append(f"play_section_kin_id_reused:characters:{tie['id']}")
    ties = K.world_ties(people)
    for person in sorted(people):
        held = [tie for tie in ties.values() if tie["kind"] == "partner" and person in (tie["a"], tie["b"])]
        if sum(tie.get("state") in K.CURRENT for tie in held) > 1:
            found.append(f"play_section_two_partners:characters:{person}")
        if any(tie.get("state") == "wed" for tie in held) and any(tie.get("state") == "separated" for tie in held):
            found.append(f"play_section_wed_while_separated:characters:{person}")
    return found


def tie_findings(characters: list[Mapping[str, Any]], npc_ids: set[str]) -> list[str]:
    """What is wrong with the people's ``ties`` (social-life.md, section 3): more than eight of a person's; one with
    nobody of the world, with themselves, or named twice; a word for how that isn't one; a warmth outside -3 to 3."""
    from app.apps.rpg.foundation.state.social_book import WARMTH_MOST
    from app.apps.rpg.rules.social.ties import AUTHORED_MOST, WORDS

    found: list[str] = []
    for character in characters:
        person, rows = _s_id(character), _rows(character.get("ties"))
        if len(rows) > AUTHORED_MOST:
            found.append(f"play_section_too_many_ties:characters:{person}")
        seen: set[str] = set()
        for raw in rows:
            row = _mapping(raw)
            other, warmth, how = str(row.get("with") or ""), row.get("warmth"), _rows(row.get("how"))
            if other not in npc_ids or other == person or other in seen or set(row) - {"with", "how", "warmth"} \
                    or any(word not in WORDS for word in how) or not (how or warmth is not None) \
                    or (warmth is not None and (type(warmth) is not int or abs(warmth) > WARMTH_MOST)):
                found.append(f"play_section_bad_tie:characters:{person}:{other or '?'}")
            seen.add(other)
    return found


def trade_findings(characters: list[Mapping[str, Any]]) -> list[str]:
    """What is wrong with the people's ``trades`` (npc-lives.md, section 4): more than three of a person's, one that
    isn't a trade or is named twice, or a level that isn't one."""
    from app.apps.rpg.foundation.state.aspirations_book import LEVELS, PERSON_TRADES_MOST, TRADE_LIST

    found: list[str] = []
    for character in characters:
        rows = [_mapping(row) for row in _rows(character.get("trades"))]
        named = [row.get("trade") for row in rows]
        if len(rows) > PERSON_TRADES_MOST or len(set(map(str, named))) != len(named) \
                or any(trade not in TRADE_LIST for trade in named) or any(set(row) - {"trade", "level"} for row in rows) \
                or any(row.get("level") is not None and row["level"] not in LEVELS for row in rows):
            found.append(f"play_section_bad_trades:characters:{_s_id(character)}")
    return found


def debt_findings(characters: list[Mapping[str, Any]], npc_ids: set[str]) -> list[str]:
    """What is wrong with the people's ``owes`` (life-stories.md, section 5): more than two debts of a person's, one to
    nobody of the world, to themselves or named twice, or one that isn't one to twenty meals."""
    from app.apps.rpg.rules.undertakings.figures import WRITTEN_DEBTS_MOST, WRITTEN_MEALS_MOST

    found: list[str] = []
    for character in characters:
        person, rows = _s_id(character), [_mapping(row) for row in _rows(character.get("owes"))]
        named = [str(row.get("to") or "") for row in rows]
        if len(rows) > WRITTEN_DEBTS_MOST or len(set(named)) != len(named) \
                or any(to not in npc_ids or to == person for to in named) \
                or any(set(row) != {"to", "meals"} or type(row["meals"]) is not int
                       or not 1 <= row["meals"] <= WRITTEN_MEALS_MOST for row in rows):
            found.append(f"play_section_bad_debt:characters:{person}")
    return found


def aspiration_findings(sections: WorldPlaySections, npc_id: str, goal: Any, npc_ids: set[str]) -> list[str]:
    """What is wrong with a goal's mark (npc-lives.md, sections 2 and 3): a trade that isn't one, somebody the world
    doesn't have (or themselves), peace with nobody, and a place of their own or better work for whoever trades from a
    place already."""
    from app.apps.rpg.foundation.state.aspirations_book import TRADE_LIST

    of = goal.of
    found = [f"play_section_unknown_person:routines:{of[role]}" for role in ("with", "from")
             if of.get(role) and (of[role] not in npc_ids or of[role] == npc_id)]
    keeps = any(row.provider_id == npc_id for row in sections.providers)
    if (of.get("trade") and of["trade"] not in TRADE_LIST) or (goal.aspires == "make_peace" and not of.get("with")) \
            or (keeps and goal.aspires in ("own_place", "better_work")):
        found.append(f"play_section_bad_aspiration:routines:{npc_id}:{goal.aspires}")
    return found


def kept_broker_members(canon: Mapping[str, Any], draft: PlaySectionsDraft) -> list[dict[str, Any]]:
    """For a draft that leaves the canon's brokers alone (``brokers`` None): the canon's memberships of their keepers
    and workers that the draft's ``group_members`` would drop, so the kept brokers stay valid."""
    if draft.brokers is not None:
        return []
    sections, _findings = parse_play_sections(canon)
    people = {(broker.group_id, npc) for broker in sections.brokers for npc in (*broker.keeper_ids, *broker.worker_ids)}
    drafted = {(row.group_id, npc) for row in draft.group_members for npc in row.members}
    kept: dict[str, list[str]] = {}
    for row in sections.group_members:
        for npc in row.members:
            if (row.group_id, npc) in people and (row.group_id, npc) not in drafted:
                kept.setdefault(row.group_id, []).append(npc)
    return [{"group_id": group, "members": members} for group, members in kept.items()]


__all__ = ["AMMUNITION_NOTES", "POWER_NOTES", "power_notes", "ammunition_notes", "aspiration_findings", "broker_findings", "creature_findings", "debt_findings", "gear_findings", "hire_pay_bound", "kept_broker_members", "kin_findings",
           "people_findings", "tie_findings", "trade_findings"]
