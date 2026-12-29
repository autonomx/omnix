"""A turn's exchange of blows, stated plainly for the narration (the runtime decides; the narrator tells)."""
from __future__ import annotations

from typing import Any

from app.apps.rpg.rules.combat.alike import told_apart
from app.apps.rpg.rules.fight_core import participant, safe_dict, safe_int, safe_list, safe_str
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.rules import currency


def fighter_name(combat_state: dict[str, Any], actor_id: str, *, subject: bool) -> str:
    if actor_id == "player":
        return "You" if subject else "you"
    row = participant(combat_state, actor_id)
    name = told_apart(combat_state, actor_id) or "your foe"
    # A creature is one of its kind ("the Echo Wolf"); a companion, a person or a champion goes by its own name.
    beast = row.get("summoned_by") or row.get("animal") and not row.get("own_name")
    if ((safe_str(row.get("side")) == "enemy" or beast) and safe_str(row.get("kind")) != "person"
            and safe_str(row.get("rank")) != "champion" and not name.casefold().startswith(("the ", "your "))):
        name = f"the {name}"
    return name[:1].upper() + name[1:] if subject else name


def _squares(entry: dict[str, Any]) -> str:
    walked = max(0, len(safe_list(entry.get("path"))) - 1)
    return f"{walked} square{'' if walked == 1 else 's'}"


def _perks(attack: dict[str, Any]) -> str:
    """Every perk of the hero's that acted in a blow, by its name and with what came of it (perks-and-styles.md, 8)."""
    return "".join(f" {safe_str(perk.get('name'))}: {safe_str(perk.get('did'))}."
                   for perk in map(safe_dict, safe_list(attack.get("perks"))))


def _inside(line: str) -> str:
    """``line`` put inside a sentence: "The wolf" and "You" lose their capital there, a name never does."""
    return f"{line[:1].lower()}{line[1:]}" if line.split(" ", 1)[0] in {"The", "You", "Your", "As"} else line


def _between(combat_state: dict[str, Any], attack: dict[str, Any], line: str) -> str:
    """The line of an attack the hero took for a companion."""
    ward = safe_str(attack.get("stepped_between"))
    if not ward:
        return line
    return f"You step in front of {fighter_name(combat_state, ward, subject=False)}, and {_inside(line)}"


def _blow(combat_state: dict[str, Any], attack: dict[str, Any]) -> str:
    """A blow and the perks that acted in it."""
    return _blow_and_flank(combat_state, attack) + _perks(attack)


def _blow_and_flank(combat_state: dict[str, Any], attack: dict[str, Any]) -> str:
    """A blow, and that whoever it was aimed at has a foe on either side of them, told as it begins
    (fight-tactics.md, 15)."""
    line = _between(combat_state, attack, _blow_alone(combat_state, attack))
    if not safe_str(attack.get("flanked_with")) or attack.get("defeated"):
        return line
    target, one = fighter_name(combat_state, safe_str(attack.get("target_id")), subject=True), safe_str(attack.get("actor_id"))
    pair = [fighter_name(combat_state, who, subject=False) for who in (one, safe_str(attack.get("flanked_with")))]
    pair = ["you" if name == "You" else name for name in sorted(pair, key=lambda name: name != "You")]
    return f"{line} {target} {'are' if target == 'You' else 'is'} flanked by {pair[0]} and {pair[1]}."


def _blow_alone(combat_state: dict[str, Any], attack: dict[str, Any]) -> str:
    actor_id = safe_str(attack.get("actor_id"))
    target_id = safe_str(attack.get("target_id"))
    if safe_str(attack.get("power")) and safe_str(attack.get("carried_by")) != "weapon":
        return _power(combat_state, attack)
    actor = fighter_name(combat_state, actor_id, subject=True)
    target = fighter_name(combat_state, target_id, subject=False)
    verb = "hit" if actor_id == "player" else "hits"
    if attack.get("reaction"):
        actor = f"As {target} goes, {_inside(actor)}"
        target = "them" if safe_str(participant(combat_state, target_id).get("kind")) == "person" else "it"
    elif attack.get("answer"):
        actor = "You strike back and"
    elif attack.get("early") and not attack.get("stepped_between"):  # it was the companion who went, not the hero
        goes = "you go" if target_id == "player" else f"{target} goes"
        actor = f"As {goes}, {_inside(actor)}"
        target = target if target_id == "player" else "them"
    if attack.get("shot"):
        actor, actor_id, verb = "Your shot", "", "hits"
    if attack.get("cover"):  # what stood before them helped (fight-tactics.md, 10)
        target += " behind cover"
    if not attack.get("hit"):
        return f"{actor} {'miss' if actor_id == 'player' else 'misses'} {target}."
    left = safe_int(attack.get("target_hp_after"), 0)
    most = safe_int(participant(combat_state, target_id).get("max_hp"), 0)
    if attack.get("defeated"):
        # A person beaten gives up the fight; a creature falls; one of the hero's party falls unconscious
        # (party.md, 4).
        struck = participant(combat_state, target_id)
        end = ("fall" if target_id == "player" else "falls unconscious" if safe_str(struck.get("side")) == "party"
               else "yields" if safe_str(struck.get("kind")) == "person" else "falls")
        fallen = target.removesuffix(" behind cover")
        return f"{actor} {verb} {target} for {safe_int(attack.get('damage_applied'), 0)}, and {fallen} {end}."
    return f"{actor} {verb} {target} for {safe_int(attack.get('damage_applied'), 0)} ({left} of {most} left).{_left(combat_state, attack)}"


# A condition on whoever carries it, as it lands: of a foe, then of the hero ("{who}" and "{is_}").
_LANDS = {
    "burning": "{who} {is_} burning.", "bleeding": "{who} {is_} bleeding.", "poisoned": "{who} {is_} poisoned.",
    "slowed": "{who} {is_} slowed.", "dimmed": "{who} {is_} dimmed, and strikes less true.", "off_guard": "{who} {is_} off guard.",
    "pinned": "{who} {is_} pinned, and can't move for a turn.", "silenced": "{who} {is_} silenced: no power for a turn.",
    "stunned": "{who} {is_} stunned."}
_WHY_NOT = {"immune": "{who} can't be {kind}.", "recovering": "{who} {is_} still shaking off the last of it, and {is_} not {kind} again.",
            "untouched": "{who} can't be {kind}.", "already": "{who} {is_} {kind} already."}


def _conditions(combat_state: dict[str, Any], blow: dict[str, Any]) -> str:
    """What each condition in a power came to (powers.md, 5), as sentences after its line."""
    target_id, said = safe_str(blow.get("target_id")), []
    who = fighter_name(combat_state, target_id, subject=True)
    is_ = "are" if target_id == "player" else "is"
    for row in map(safe_dict, safe_list(blow.get("conditions"))):
        kind, result = safe_str(row.get("kind")), safe_str(row.get("result"))
        if row.get("cleared") or not result:
            continue
        line = _LANDS.get(kind, "") if result == "landed" else "{who} {is_} {kind} still, and for longer." if result == "renewed" else _WHY_NOT.get(result, "")
        line = line.replace("dimmed, and strikes", "dimmed, and strike") if target_id == "player" else line
        said.append(line.format(who=who, is_=is_, kind=kind.replace("_", " ")))
    if blow.get("hindered"):
        said.append(f"{who} {is_} hindered.")
    return "".join(f" {line}" for line in said if line)


# Why what a foe was preparing never came (rules/combat/foe_powers.broke).
_STOPPED = {"shock": "is broken by the shock, and scatters", "silenced": "breaks off in silence, and scatters",
            "stunned": "scatters as it is stunned", "reeling": "scatters as it reels", "nerve": "scatters with its nerve",
            "hurt": "is broken by its wounds, and scatters", "grid": "comes to nothing"}
_MARKS = {"jolted": "{who} is jolted out of {their} guard.", "corroded": "It eats into {whose} armour."}


def _power(combat_state: dict[str, Any], blow: dict[str, Any]) -> str:
    """A power's blow with no weapon in it (powers.md, 4): what it is called, what it did, and what it left."""
    target_id = safe_str(blow.get("target_id"))
    target, struck = fighter_name(combat_state, target_id, subject=False), participant(combat_state, target_id)
    whose = "Your" if safe_str(blow.get("actor_id")) == "player" else f"{fighter_name(combat_state, safe_str(blow.get('actor_id')), subject=True)}'s"
    power = f"{whose} {safe_str(blow.get('power_name')) or 'power'}"
    if not blow.get("hit"):
        return f"{power} misses {target}."
    if not blow.get("carried_by"):  # nothing carries harm: only what is written on it lands
        return f"{power} takes hold of {target}.{_conditions(combat_state, blow)}"
    dealt = safe_int(blow.get("damage_applied"), 0)
    line = f"{power} {'catches' if blow.get('aside') else 'hits'} {target} for {dealt}"
    if blow.get("defeated"):
        end = ("fall" if target_id == "player" else "falls unconscious" if safe_str(struck.get("side")) == "party"
               else "yields" if safe_str(struck.get("kind")) == "person" else "falls")
        return f"{line}, and {target} {end}."
    line += f" ({safe_int(blow.get('target_hp_after'), 0)} of {safe_int(struck.get('max_hp'), 0)} left)"
    who = "you" if target_id == "player" else "it" if _their(combat_state, target_id) == "its" else "they"
    half = f"; {who} resisted, and took only half" if blow.get("harm_resisted") else ""
    return f"{line}{half}.{_left(combat_state, blow)}"


def _their(combat_state: dict[str, Any], actor_id: str) -> str:
    """"their" for one of the party or any other person; "its" for a creature."""
    row = participant(combat_state, actor_id)
    return "their" if safe_str(row.get("side")) == "party" or safe_str(row.get("kind")) == "person" else "its"


def _left(combat_state: dict[str, Any], blow: dict[str, Any]) -> str:
    """The mark a strong hit left, as a sentence after its line; "" for none."""
    target_id = safe_str(blow.get("target_id"))
    told, landed = _MARKS.get(safe_str(blow.get("mark")), ""), _conditions(combat_state, blow)
    if not told:
        return landed
    whose = "your" if target_id == "player" else f"{fighter_name(combat_state, target_id, subject=False)}'s"
    who = fighter_name(combat_state, target_id, subject=True)
    return " " + ("You are jolted out of your guard." if target_id == "player" and blow.get("mark") == "jolted"
                  else told.format(who=who, whose=whose, their=_their(combat_state, target_id))) + landed


def _act(combat_state: dict[str, Any], entry: dict[str, Any]) -> str:
    """A turn in the exchange: a blow, or a creature acting as its kind does (encounters.md)."""
    kind = safe_str(entry.get("kind"))
    who = fighter_name(combat_state, safe_str(entry.get("actor_id")), subject=True)
    if kind == "foe_flee":
        if entry.get("escaped"):
            return f"{who} breaks away and flees."
        return f"{who} tries to flee, but cannot get clear{', and turns at bay' if entry.get('cornered') else ''}."
    if kind == "nerve":  # a nerve test, as the log has it (combat.md, part 2): never the narrator's own
        person = safe_str(participant(combat_state, safe_str(entry.get("actor_id"))).get("kind")) == "person"
        if entry.get("held"):
            return f"{who} holds {'firm' if person else 'its ground'}."
        return f"{who} throws down their weapon and yields." if person else f"{who} loses its nerve."
    if kind == "engage":  # one closes on another (combat.md, part 3)
        target = fighter_name(combat_state, safe_str(entry.get("target_id")), subject=False)
        if entry.get("charge"):
            return f"{who} {'charge' if who == 'You' else 'charges'} {target}."
        if entry.get("after"):  # it makes up for the turn it lost (action-points.md, 6)
            return f"{who} comes after {target}{', ' + _squares(entry) if entry.get('path') else ''}, and closes."
        if entry.get("path"):  # over the map (fight-tactics.md, 4)
            return f"{who} {'goes round to the far side of' if entry.get('opposite') else 'closes on'} {target}, {_squares(entry)}."
        return f"{who} {'close' if who == 'You' else 'closes'} on {target}."
    if kind == "approach":
        target = fighter_name(combat_state, safe_str(entry.get("target_id")) or "player", subject=False)
        return f"{who} runs at {target}, {_squares(entry)} nearer."
    if kind == "step" and who != "You":  # a companion over the map (fight-tactics.md, 8), or whoever shoots (section 10)
        whom = fighter_name(combat_state, safe_str(entry.get("target_id")), subject=False) if entry.get("target_id") else ""
        return who + {"beside": f" goes to stand by {whom}", "to_mend": f" makes for {whom}", "post": " makes for the place they hold",
                      "back": " draws back", "out": " gets clear of what is coming", "to_see": f" moves to get {whom} in sight", "to_place": " goes back to the place it holds",
                      "away": f" steps away from {whom}", "to_cover": " goes behind cover",
                      "out_of_it": " gets out of what burns there", "to_barrier": " goes for what bars the way"}.get(safe_str(entry.get("how")), " moves") + f", {_squares(entry)}."
    if kind == "leaves_place":  # one that held gives it up (fight-tactics.md, 6)
        return f"{who} leaves the place it held, and comes on."
    if kind == "stoops":
        return f"{who} is too big for the way there, and stoops to go on."
    if kind == "no_way_round":
        return f"{who} finds no way round {fighter_name(combat_state, safe_str(entry.get('target_id')), subject=False)}."
    if kind == "no_guard":
        ward = fighter_name(combat_state, safe_str(entry.get("target_id")), subject=False)
        alone = "" if entry.get("guarded") else f" Nobody is guarding {'you' if ward == 'you' else 'them'}."
        return f"{who} can't get to {ward}.{alone}"
    if kind == "order_lapsed":
        power = safe_str(entry.get("ability")) or "a power"
        return f"{who} was told to use {power}, and can't now."
    if kind == "step":  # the hero over the map
        if entry.get("clear"):
            return f"You step clear of them, {_squares(entry)}, out of reach."
        toward = fighter_name(combat_state, safe_str(entry.get("target_id")), subject=False) if entry.get("target_id") else ""
        if entry.get("charge"):
            return f"You charge {toward}."
        far = safe_int(entry.get("squares_left"), 0)
        return (f"You move {_squares(entry)}" + (f" toward {toward}" if toward else "")
                + (f": {far} more to go." if far else "."))
    if kind == "condition_harm":  # what burns, bleeds or is poisoned takes as a turn begins (powers.md, 5)
        by = " and ".join(_TAKES.get(safe_str(name), safe_str(name)) for name in safe_list(entry.get("conditions")))
        dealt = safe_int(entry.get("damage_applied"), 0)
        line = f"The {by or 'harm'} takes {dealt} more from {fighter_name(combat_state, safe_str(entry.get('actor_id')), subject=False)}"
        return line + _comes_to(combat_state, entry)
    if kind in _GROUND:
        return _ground(combat_state, entry, who)
    if kind == "lost_turn" and entry.get("cause") == "pinned":
        return f"{who} {'are' if who == 'You' else 'is'} pinned with no one in reach, and {'lose your' if who == 'You' else 'loses the'} turn."
    if kind == "lost_turn":  # edge-reactions-and-sustain.md, 2.2: a turn lost, and why
        if who == "You":
            return "You are stunned, and lose your turn."
        return (f"{who} {'reels' if entry.get('cause') == 'reeling' else 'is stunned'}, and loses "
                f"{_their(combat_state, safe_str(entry.get('actor_id')))} turn.")
    if kind == "ability":  # a companion's power that mends somebody (powers.md, 8)
        whom = safe_str(entry.get("target_id"))
        own = whom == safe_str(entry.get("actor_id"))
        named = fighter_name(combat_state, whom, subject=False)
        healed, cleared = safe_int(entry.get("healed"), 0), [safe_str(one).replace("_", " ") for one in safe_list(entry.get("cleared"))]
        line = f"{who} uses {safe_str(entry.get('ability')) or 'a power'}{'' if own else f' on {named}'}"
        line += f", and {healed} health comes back to {'them' if own else named}." if healed else "."
        be = "You are" if whom == "player" else f"{named} is"
        return line + (f" {be} {' and '.join(cleared)} no more." if cleared else "")
    if kind == "power_scattered":  # what a foe was preparing, stopped (powers.md, 7)
        power = f"{who}'s {safe_str(entry.get('power_name')) or 'power'}"
        return f"{power} {_STOPPED.get(safe_str(entry.get('why')), 'comes to nothing')}."
    if kind == "backlash":  # a power turned on whoever used it (powers.md, 9)
        power, you = safe_str(entry.get("power_name")) or "power", who == "You"
        if entry.get("drained"):
            return f"{'Your' if you else who + chr(39) + 's'} {power} turns back, and takes its price {'of you ' if you else ''}once more."
        return (f"{'Your' if you else who + chr(39) + 's'} {power} turns on {'you' if you else 'its user'} for "
                f"{safe_int(entry.get('damage_applied'), 0)} ({safe_int(entry.get('target_hp_after'), 0)} left).")
    if kind == "power_spent":
        return f"{who}'s {safe_str(entry.get('power_name')) or 'power'} comes, and catches no one."
    if kind == "carried_off":  # the hero down, and neither side able to end it
        return "Your companions carry you out of the fight."
    if kind == "fall_back":
        return "You fall back together, out of reach."
    if kind == "target":  # a foe's tactics turn it on someone new (combat.md, part 1)
        return f"{who} turns on {fighter_name(combat_state, safe_str(entry.get('target_id')), subject=False)}."
    if kind == "summoned":  # a power calls a creature (fight-tactics.md, 12)
        came = fighter_name(combat_state, safe_str(entry.get("summoned_id")), subject=False)
        power = safe_str(entry.get("ability")) or "a power"
        return f"{who} {'use' if who == 'You' else 'uses'} {power}, and {came} comes to fight for {'you' if who == 'You' else 'them'}."
    if kind == "summon_gone":
        return f"{who} is gone, as {fighter_name(combat_state, safe_str(entry.get('maker_id')), subject=False)} can keep it here no longer."
    if kind == "foe_call":
        if safe_str(entry.get("ally_id")):
            return f"{who} calls for help, and {fighter_name(combat_state, safe_str(entry.get('ally_id')), subject=False)} joins the fight."
        return f"{who} calls for help, but none comes."
    return _blow(combat_state, entry)


_GROUND = frozenset({"ground_laid", "ground_gone", "ground_harm", "barrier_struck", "pushed"})


def _ground(combat_state: dict[str, Any], entry: dict[str, Any], who: str) -> str:
    """What lies on the ground, and who is pushed over it (fight-tactics.md, 12)."""
    kind, name = safe_str(entry.get("kind")), safe_str(entry.get("name")) or "What lies there"
    whose = "Your" if who == "You" else f"{who}'s"
    squares = safe_int(entry.get("squares"), 1)
    over = f"{squares} square{'' if squares == 1 else 's'}"
    if kind == "ground_laid":
        return f"{whose} {name} {'stands across' if entry.get('lies') == 'barrier' else 'lies on'} {over}."
    if kind == "ground_gone":
        return f"{whose} {name} is gone from the ground."
    if kind == "barrier_struck":
        line = f"{who} strikes at {name} for {safe_int(entry.get('damage_applied'), 0)}"
        return f"{line}, and it gives way." if entry.get("gone") else f"{line}. It still stands."
    if kind == "pushed":
        target = fighter_name(combat_state, safe_str(entry.get("target_id")), subject=False)
        return f"{who} {'drive' if who == 'You' else 'drives'} {target} back, {over}."
    return (f"{name} takes {safe_int(entry.get('damage_applied'), 0)} from "
            f"{fighter_name(combat_state, safe_str(entry.get('actor_id')), subject=False)}{_comes_to(combat_state, entry)}")


def _comes_to(combat_state: dict[str, Any], entry: dict[str, Any]) -> str:
    """The end of a line about harm no blow made: what health it left, or how they went down."""
    if not entry.get("defeated"):
        return f" ({safe_int(entry.get('target_hp_after'), 0)} left)."
    row = participant(combat_state, safe_str(entry.get("actor_id")))
    fell = ("you fall" if safe_str(entry.get("actor_id")) == "player" else "they fall unconscious" if safe_str(row.get("side")) == "party"
            else "they yield" if safe_str(row.get("kind")) == "person" else "it falls")
    return f", and {fell}."


def _defeat_lines(combat_state: dict[str, Any], foes: str, world_model: Any = None) -> list[str]:
    """What a lost fight cost, as facts the narrator may not soften (RQ-5.1)."""
    defeat = safe_dict(combat_state.get("defeat"))
    called = {safe_str(safe_dict(row).get("name")): fighter_name(combat_state, actor_id, subject=False)
              for actor_id, row in safe_dict(combat_state.get("participants")).items()}  # not "the Hesk Orrin"
    by = " and ".join(called.get(name) or (name if name.casefold().startswith(("the ", "your ")) else f"the {name}")
                      for name in map(safe_str, safe_list(defeat.get("defeated_by"))) if name) or foes or "your foe"
    if defeat.get("ended"):
        return [f"You fall to {by}, and do not rise again. Your story ends here."]
    lines = [
        f"You fall to {by}, and the fight is lost. You wake at {safe_str(defeat.get('woke_at_name')) or 'the last place you rested'} "
        f"{safe_int(defeat.get('hours'), 8)} hours later, battered "
        f"({safe_int(defeat.get('hp'), 1)} of {safe_int(defeat.get('max_hp'), 1)} left)."
    ]
    if safe_int(defeat.get("coin_lost_copper"), 0) > 0:
        lines.append(f"Your purse is lighter by {currency.say(world_model, safe_int(defeat.get('coin_lost_copper'), 0))}.")
    if safe_dict(defeat.get("item_lost")):
        lines.append(f"Your {safe_str(safe_dict(defeat.get('item_lost')).get('name'))} is gone.")
    return lines


_TAKES = {"burning": "fire", "bleeding": "bleeding", "poisoned": "poison"}
_DOING = {"hunting": "hunting", "defending": "guarding its ground", "protecting_young": "guarding its young",
          "scavenging": "scavenging", "passing": "passing by"}


def _struck(combat_state: dict[str, Any], blow: dict[str, Any]) -> dict[str, Any]:
    """A blow of the hero's, with what the count of several needs (``summed``)."""
    target = safe_str(blow.get("target_id"))
    acted = _perks(blow)
    return {"blow": _blow_and_flank(combat_state, blow), **({"perks": acted} if acted else {}), "on": target, "foe": fighter_name(combat_state, target, subject=False),
            "hit": bool(blow.get("hit")), "shot": bool(blow.get("shot")), "damage": safe_int(blow.get("damage_applied"), 0),
            "left": safe_int(blow.get("target_hp_after"), 0), "down": bool(blow.get("defeated")),
            "most": safe_int(participant(combat_state, target).get("max_hp"), 0)}


def each(entries: list[Any]) -> list[str]:
    """Every entry of an exchange as its own line."""
    return [_whole(entry) if isinstance(entry, dict) else safe_str(entry) for entry in entries]


def _whole(entry: dict[str, Any]) -> str:
    return safe_str(entry.get("blow")) + safe_str(entry.get("perks"))


def summed(entries: list[Any]) -> list[str]:
    """An exchange for the narrator (action-points.md, 8): blows of the hero's at one foe that follow one another are one
    line, with their count and total, so a turn of five shots doesn't become five sentences."""
    lines: list[str] = []
    run: list[dict[str, Any]] = []

    def flush() -> None:
        if len(run) < 2:
            lines.extend(map(_whole, run))
        else:
            landed, last = sum(1 for blow in run if blow.get("hit")), run[-1]
            dealt = sum(safe_int(blow.get("damage"), 0) for blow in run)
            hit = {1: "once", 2: "twice"}.get(landed, f"{landed} times")
            foe, tries = safe_str(last.get("foe")), "twice" if len(run) == 2 else f"{len(run)} times"
            at = "shoot at" if all(blow.get("shot") for blow in run) else "strike at"
            if not landed:
                lines.append(f"You {at} {foe} {tries} and miss each time.")
            elif last.get("down"):
                end = safe_str(last.get("blow")).rsplit(", and ", 1)[-1]
                lines.append(f"You {at} {foe} {tries} and hit {hit}, for {dealt} in all, and {end}")
            else:
                lines.append(f"You {at} {foe} {tries} and hit {hit}, for {dealt} in all "
                             f"({safe_int(last.get('left'), 0)} of {safe_int(last.get('most'), 0)} left).")
            lines[-1] += "".join(safe_str(blow.get("perks")) for blow in run)
        run.clear()

    for entry in entries:
        if isinstance(entry, dict):
            if run and safe_str(run[-1].get("on")) != safe_str(entry.get("on")):
                flush()
            run.append(entry)
        else:
            flush()
            lines.append(safe_str(entry))
    flush()
    return lines


def describe_combat_exchange(combat_result: dict[str, Any], world_model: Any = None) -> list[str]:
    """The exchange, a line for each blow."""
    return each(exchange(combat_result, world_model))


def exchange(combat_result: dict[str, Any], world_model: Any = None) -> list[Any]:
    """The blows struck this turn, in the order they fell, and how the fight stands after them: lines, and the hero's
    own blows as entries that can be counted together (``each``, ``summed``)."""
    combat_result = safe_dict(combat_result)
    combat_state = safe_dict(_sections.combat_state_of(combat_result))
    if not combat_state:
        return []
    lines: list[Any] = []
    if safe_str(combat_result.get("reason")) == "combat_confronted":
        rows = [(safe_str(actor_id), safe_dict(row)) for actor_id, row in safe_dict(combat_state.get("participants")).items()
                if safe_str(safe_dict(row).get("side")) == "enemy"]
        foes = [fighter_name(combat_state, actor_id, subject=False) for actor_id, _ in rows]
        named = f"{' and '.join(foes)[:1].upper()}{' and '.join(foes)[1:]}"
        if rows and all(safe_str(row.get("context")) == "passing" for _, row in rows):
            # Only passing by (enemies.md, 3): nothing bars the way; the hero may let it go or start a fight.
            lines.append(f"{named} {'crosses' if len(foes) == 1 else 'cross'} your path: let "
                         f"{'it' if len(foes) == 1 else 'them'} pass, or fight.")
        elif safe_str(combat_state.get("law")) and not combat_state.get("hunters"):  # an arrest (crime-and-law.md, 9)
            offered = [*(["pay"] if combat_state.get("payable") else []), "go quietly",
                       *(["talk it down"] if combat_state.get("talkable") and not combat_state.get("warned") else []),
                       "break away"]
            lines.append(f"{named} {'bars' if len(foes) == 1 else 'bar'} your way: {', '.join(offered)}, or fight.")
        else:
            from app.apps.rpg.rules.combat.ways_out import blooded

            # Only one who speaks is offered words: an animal or a machine "will not be talked to" (encounters.md). One
            # who struck first leaves neither: "slip past" was offered, and refused as blows had been traded.
            struck = blooded(combat_state)
            speaks = all(safe_str(row.get("kind")) == "person" or row.get("speaks") is True for _, row in rows)
            way = f"{named} {'bars' if len(foes) == 1 else 'bar'} your way"
            lines.append(f"{way} and {'strikes' if len(foes) == 1 else 'strike'} first: fight, or break away." if struck
                         else f"{way}: fight, break away, " + ("slip past, or talk it down." if speaks else "or slip past."))
    elif safe_str(combat_result.get("reason")) == "combat_started" or combat_result.get("opening"):
        foes = [fighter_name(combat_state, safe_str(actor_id), subject=False)
                for actor_id, row in safe_dict(combat_state.get("participants")).items()
                if safe_str(safe_dict(row).get("side")) == "enemy"]
        lines.append(f"The fight begins: you against {' and '.join(foes) or 'your foe'}.")
    if safe_str(combat_result.get("reason")) in {"combat_confronted", "combat_started"} or combat_result.get("opening"):
        # What each creature met is doing (enemies.md, 3): the narrator is told it, and adds none.
        for actor_id, row in safe_dict(combat_state.get("participants")).items():
            if safe_str(safe_dict(row).get("entrance")) and safe_str(safe_dict(row).get("side")) == "enemy":
                lines.append(safe_str(safe_dict(row)["entrance"]))  # a boss's entrance (enemies.md, 10)
            doing = _DOING.get(safe_str(safe_dict(row).get("context")), "")
            if doing and safe_str(safe_dict(row).get("side")) == "enemy":
                lines.append(f"{fighter_name(combat_state, safe_str(actor_id), subject=True)} is {doing}.")
            # Its rank's and affixes' marks (enemies.md, 8): a champion, and what makes it more than its kind.
            if safe_str(safe_dict(row).get("side")) == "enemy" and safe_str(safe_dict(row).get("rank")) == "champion":
                lines.append(f"{fighter_name(combat_state, safe_str(actor_id), subject=True)} is a champion of its kind.")
            affixes = [safe_str(affix) for affix in safe_list(safe_dict(row).get("affixes")) if safe_str(affix)]
            if affixes and safe_str(safe_dict(row).get("side")) == "enemy":
                lines.append(f"{fighter_name(combat_state, safe_str(actor_id), subject=True)} is "
                             f"{', '.join(affixes[:-1]) + ' and ' if len(affixes) > 1 else ''}{affixes[-1]}.")
    reason = safe_str(combat_result.get("reason"))
    foe_names = " and ".join(fighter_name(combat_state, safe_str(foe), subject=False) for foe in safe_list(combat_result.get("foe_ids")))
    fell_fleeing = reason == "combat_fled" and safe_str(combat_state.get("ended_reason")) == "party_side_defeated"
    # In the order it happened: the blows before the hero's turn, the hero's turn, then everyone else's.
    lines.extend(_act(combat_state, safe_dict(attack)) for attack in safe_list(combat_result.get("earlier_turns")))
    if reason == "combat_fled":
        blows = safe_list(combat_result.get("parting_blows"))
        lines.append(f"You break away from {foe_names or 'the fight'}; "
                     f"{'a parting blow follows' if len(blows) == 1 else 'parting blows follow'} you."
                     if blows else f"You break away from {foe_names or 'the fight'} and escape; the fight is over.")
        lines.extend(_blow(combat_state, safe_dict(blow)) for blow in safe_list(combat_result.get("parting_blows")))
        if not fell_fleeing and combat_result.get("parting_blows"):
            lines.append("You escape; the fight is over, and it yields you nothing.")
    elif reason == "combat_flee_failed":
        lines.append(f"You try to break away, but {foe_names or 'your foe'} cuts you off.")
    elif reason == "combat_defended":
        lines.append("You raise your guard.")
    elif reason == "combat_held_back":
        lines.append("You hold the rest of your turn, ready.")
    elif reason == "combat_guard_too_late":  # what the player did is told, though it gives them nothing
        lines.append("You draw back to guard yourself, but too little of your turn is left for it to help.")
    did = [safe_dict(entry) for entry in safe_list(combat_result.get("hero_did"))]
    by_a_power = any(safe_str(entry.get("power")) for entry in did)  # what one leaves is told after it has hit
    hindered = [f"{fighter_name(combat_state, safe_str(foe), subject=True)} is hindered." for foe in
                safe_list(combat_result.get("hindered_ids")) or [combat_result.get("hindered_id")] if safe_str(foe)]
    if reason == "combat_ability":
        lines.append(f"You use {safe_str(combat_result.get('ability')) or 'an ability'}.")
        mended = safe_str(combat_result.get("mended_id"))
        whom = fighter_name(combat_state, mended, subject=True) if mended else "You"
        if safe_int(combat_result.get("healed"), 0) > 0:
            lines.append(f"{whom} {'recovers' if mended else 'recover'} {safe_int(combat_result.get('healed'), 0)} health.")
        for kind in safe_list(combat_result.get("cleared")):
            lines.append(f"{whom} {'is' if mended else 'are'} {safe_str(kind).replace('_', ' ')} no more.")
        lines.extend(() if by_a_power else hindered)
    lines.extend(_struck(combat_state, entry)
                 if safe_str(entry.get("actor_id")) == "player" and "hit" in entry and not safe_str(entry.get("power"))
                 else _act(combat_state, entry) for entry in did)  # a power is told by its name, and never summed
    if by_a_power:
        lines.extend(hindered)
    if not did and combat_result.get("hit") is not None:
        lines.append(_struck(combat_state, combat_result))
    lines.extend(_act(combat_state, safe_dict(attack)) for attack in safe_list(combat_result.get("other_turns")))
    attacks = [
        *safe_list(combat_result.get("earlier_turns")),
        *(did or ([combat_result] if combat_result.get("hit") is not None else [])),
        *safe_list(combat_result.get("other_turns")),
    ]
    wounded = [safe_dict(attack) for attack in [*attacks, *(safe_list(combat_result.get("parting_blows")) if reason == "combat_fled" else [])]
               if safe_dict(attack).get("wounded")]
    for attack in wounded:
        who = fighter_name(combat_state, safe_str(attack.get("target_id")), subject=True)
        lines.append(f"{who} {'are' if who == 'You' else 'is'} wounded: the blow will not heal quickly.")
    ended = safe_str(combat_state.get("ended_reason"))
    if combat_state.get("active") is not True and ended == "enemy_side_defeated":
        lines.append("The fight is over.")
    elif combat_state.get("active") is not True and ended == "enemy_fled":
        lines.append("The fight is over; it yields you nothing.")
    elif combat_state.get("active") is not True and ended in {"evaded", "talked_down"}:
        lines.append("You go on your way; no blow was struck.")
    elif combat_state.get("active") is not True and ended == "handled":
        lines.append("No blow was struck.")
    elif combat_state.get("active") is not True and ended == "let_pass":
        lines.append(f"You let {foe_names or 'it'} pass and go on your way; no blow was struck.")
    elif combat_state.get("active") is not True and ended == "party_side_defeated":
        lines.extend(_defeat_lines(combat_state, foe_names, world_model))
    return lines


__all__ = ["describe_combat_exchange", "each", "exchange", "fighter_name", "summed"]
