"""A companion's turn in a fight on the map (docs/rpg/design/fight-tactics.md, 4, 5, 8 and 11): out of what is about to
break over them, then where they go, by the hero's order or else by their role, the power they use on the way, and their
blows.

Whom a role strikes is ``tactics``', the ways are the ground's (``world/tactical_members.py``), a power is
``companion_powers``'. In a text fight nobody stands anywhere, and ``others`` plays their turn as it always has."""
from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_str as _s
from app.apps.rpg.rules.combat import afflictions, companion_powers, distance, ground_turns, shooting, walking
from app.apps.rpg.rules import action_points as points
from app.apps.rpg.rules.combat.fighters import blow_price
from app.apps.rpg.rules.fight_core import living_enemy_ids, participant
from app.apps.rpg.rules.combat.tactics import front_targets, guard_of, last_striker, member_target

# Strikes with the points left: whom, the points, whether from afar; the points left then, and how the fight ended.
Strikes = Callable[[str, int, bool], tuple[int, str]]


@dataclass
class _Turn:
    """One companion's turn, as far as it has come."""

    simulation: Mapping[str, Any]
    combat: dict[str, Any]
    conditions: dict[str, list[dict[str, Any]]]
    ground: Any
    actor_id: str
    role: str
    blows: list[dict[str, Any]]
    after: Callable[[], str]
    strikes: Strikes
    left: int
    price: int
    full: int  # what the turn began with
    used: bool = False  # a power of theirs has been used
    ended: str = ""

    @property
    def row(self) -> dict[str, Any]:
        return participant(self.combat, self.actor_id)

    @property
    def over(self) -> bool:
        return bool(self.ended) or not distance.in_the_fight(self.row)

    @property
    def pinned(self) -> bool:
        return afflictions.has(self.row, "pinned")

    @property
    def reached(self) -> list[str]:
        """Whom their hand gets to from where they stand."""
        return distance.in_hand(self.combat, self.actor_id)

    @property
    def shoots(self) -> bool:
        return self.role == "ranged"

    @property
    def seen(self) -> list[str]:
        """Whom they see from where they stand."""
        return shooting.seen(self.combat, self.ground, self.actor_id)

    def gets_at(self, foe: str) -> bool:
        """Whether their shot or their hand gets to a foe from where they stand (section 10)."""
        return foe in self.seen if self.shoots else distance.gets_to(self.combat, self.actor_id, foe)

    def goes(self, way: Any, *, toward: str = "", how: str = "", most: int | None = None) -> bool:
        """They walk, as far as ``most`` pays for (else a run: a way their points don't pay for takes the whole turn,
        and once some of them are spent they go only as far as the rest pay for), and whoever's reach they leave strikes.
        ``how``: what the walk is for, as it is told. Whether they came all the way."""
        if way is None or len(way.path) < 2:
            return way is not None
        part, cost = way.path, way.cost
        if cost > self.left:
            furthest = points.run(self.left) if self.left >= self.full else self.left
            part, cost = self.ground.part(self.combat, self.actor_id, way, furthest if most is None else most)
        if len(part) < 2:
            return False
        path = walking.goes(self.simulation, self.combat, self.conditions, self.ground, self.actor_id, part,
                            self.blows)
        self.left = max(0, self.left - cost)
        if len(path) > 1:
            if toward and distance.is_foe(self.combat, toward) and not how:
                came = distance.gets_to(self.combat, self.actor_id, toward)
                self.blows.append(distance.engage(self.combat, self.actor_id, toward, path=path) if came
                                  else distance.comes_nearer(self.combat, self.actor_id, path, toward=toward))
            else:
                self.blows.append(distance.walked(self.combat, path, actor=self.actor_id, toward=toward, how=how))
        self.ended = self.after()
        return len(path) == len(way.path) and not self.over

    def sets_out(self, way: Any, foe: str, *, how: str = "") -> None:
        """They walk at a foe: with a blow left to strike when they get there, or it takes the whole of the turn."""
        pays = way.cost + self.price <= self.left
        self.goes(way, toward=foe, how=how)
        self.left = self.left if pays else 0

    def says(self, kind: str, **more: Any) -> None:
        entry = {"kind": kind, "round": int(self.combat.get("round") or 1), "actor_id": self.actor_id, **more}
        self.combat.setdefault("combat_log", []).append(entry)
        self.blows.append(entry)

    def uses(self, target_id: str, *, told: bool = False) -> None:
        """A power of theirs, from the square they stand on; one a turn."""
        if self.used or self.over:
            return
        self.left, self.used, self.ended = companion_powers.act(
            self.simulation, self.combat, self.conditions, self.actor_id, self.role, target_id, self.left, self.blows,
            self.after, ground=self.ground, told=told)

    def hits(self, target_id: str) -> None:
        """Their blows, at that one while it stands and they get to it."""
        if self.over or not target_id or self.left <= 0:
            return
        if self.gets_at(target_id):
            self.left, self.ended = self.strikes(target_id, self.left, self.shoots)


def turn(simulation: Mapping[str, Any], combat: dict[str, Any], conditions: dict[str, list[dict[str, Any]]], ground: Any,
         actor_id: str, role: str, blows: list[dict[str, Any]], after: Callable[[], str], strikes: Strikes) -> str:
    """A companion's turn on the map. How the fight ended, or ""."""
    row = participant(combat, actor_id)
    if row.pop("walked_back", None):  # they fell back with the hero, and that was this turn
        return ""
    price = blow_price(simulation, actor_id)
    most = points.foes(row, least=price)
    play = _Turn(simulation, combat, conditions, ground, actor_id, role, blows, after, strikes, most, price, most)
    _played(play)
    if play.over:
        return play.ended
    unspent = points.unspent(play.left, most)
    if unspent:
        row["unspent"] = unspent
    return ""


def _played(play: _Turn) -> None:
    if not play.pinned:  # out of what is about to break over them, before anything else (section 11)
        play.goes(play.ground.out_of_locked(play.combat, play.actor_id, play.left), how="out")
        if not play.over:  # and out of what burns under them (section 12)
            play.goes(ground_turns.way_out(play.combat, play.ground, play.actor_id, play.left, target=_aimed(play),
                                           shoots=play.shoots), how="out_of_it")
    if play.over:
        return
    row, sent = play.row, _s(play.row.get("strike_at"))
    order = _d(row.get("power_order"))
    asked = companion_powers.ordered(play.simulation, play.combat, play.actor_id) if order else None
    mends = asked is not None and asked.mends
    if asked and mends:
        if _mends_as_told(play, asked):
            return
    elif order:
        play.uses(_aimed(play), told=True)
        if not play.used:
            _lapses(play)
    if play.over:
        return
    if row.pop("stays_by", None) and not (row.get("holds_back") and not _beside(play, "player")) and not (sent or row.get("post") or row.get("ordered_guard") or row.get("goes_round")
                                          or row.get("power_order") or play.pinned):
        _stays_by(play)
        return
    if row.get("comes_back") and not sent and not play.pinned:
        _comes_back(play)
        return
    if row.get("post") and not play.pinned:
        _keeps_post(play)
        return
    if row.get("ordered_guard") and not sent:
        _guards(play, leaving=True)
        return
    if not mends and not sent and not play.used and not row.get("holds_back") and _mends_afar(play):
        return
    if not play.over:
        _by_role(play, sent)


def _aimed(play: _Turn) -> str:
    """Whom they would go for, were nobody in their way: by their role, after their orders. One who shoots chooses among
    those they see, while they see anyone."""
    if play.role == "front" and not _s(play.row.get("strike_at")):
        return next(iter(front_targets(play.combat)), "")
    return member_target(play.combat, play.actor_id, play.role, among=play.seen or None if play.shoots else None)


# -- the hero's orders -------------------------------------------------------------------------------------------------
def _lapses(play: _Turn) -> None:
    """A power they were told to use, and can't: the order is gone, and the turn says so."""
    order = _d(play.row.pop("power_order", None))
    if order and not play.over:
        play.says("order_lapsed", ability=companion_powers.name_of(play.simulation, play.actor_id, _s(order.get("power"))))


def _stays_by(play: _Turn) -> None:
    """The hero stood guard over them: this turn they stay beside the hero, and strike whom they reach from there
    (section 7). One told to hang back goes at nobody for it."""
    way = None
    if not _beside(play, "player"):
        way = play.ground.to_side(play.combat, play.actor_id, "player")
    elif not play.shoots and not play.reached and not play.row.get("holds_back"):
        way = play.ground.to_strike_beside(play.combat, play.actor_id, "player", living_enemy_ids(play.combat),
                                           play.left - play.price)
    play.goes(way, toward="player", how="beside")
    _strikes_who_is_there(play)


def _comes_back(play: _Turn) -> None:
    """Called back: they come beside the hero, once, and strike whoever they reach from there."""
    row = play.row
    way = play.ground.to_side(play.combat, play.actor_id, "player")
    if way is None and not _beside(play, "player"):
        way = _toward(play, "player")
    came = play.goes(way, toward="player", how="beside") or way is None
    if play.over:
        return
    if came and (way is None or _beside(play, "player")):
        row["came"] = row.pop("comes_back")
    _strikes_who_is_there(play)


def _keeps_post(play: _Turn) -> None:
    """The square they were told to hold: they go to it, or as near as they come, and strike from there. A post is
    walked to with the turn's points, and what is left of them strikes."""
    cell = tuple(map(int, play.row["post"]))
    way = play.ground.to_square(play.combat, play.actor_id, cell, play.left)
    if way is not None:
        play.goes(way, how="post", most=play.left)
    _strikes_who_is_there(play)


def _guards(play: _Turn, *, leaving: bool) -> None:
    """Beside the one they guard: with nobody in reach, where they get to a foe from, if there is such a square; else on
    the side of the nearest foe where they can choose. By an order they walk away from whoever stands before them; by
    their role past one foe, whose blow they take, and with two or more they stay. One ordered to it who can't get there
    says so, once, for the hero counts on a guard (improvements-after-vesper-9.md, 6)."""
    ward, no_way = _s(play.row.get("guards")), False
    if ward and not play.pinned:
        way = None
        if not play.reached and not play.shoots and play.role != "keeps_back":
            way = play.ground.to_strike_beside(play.combat, play.actor_id, ward, living_enemy_ids(play.combat),
                                               play.left - play.price)
        if way is None and not _beside(play, ward) and (leaving or len(play.reached) < 2):
            way = play.ground.to_side(play.combat, play.actor_id, ward, before=True)
            no_way = way is None
            way = way if way is not None else _toward(play, ward)
        play.goes(way, toward=ward, how="beside")
    if play.over:
        return
    if not ward or _beside(play, ward):
        play.row.pop("no_guard", None)
    elif leaving and (no_way or play.pinned) and distance.in_the_fight(participant(play.combat, ward)) and (
            _s(play.row.get("no_guard")) != ward):
        play.row["no_guard"] = ward
        play.says("no_guard", target_id=ward, guarded=bool(guard_of(play.combat, ward)))
    going = last_striker(play.combat, at={ward}, side="enemy") if ward else ""
    _strikes_who_is_there(play, first=going)


def _mends_as_told(play: _Turn, use: companion_powers.Use) -> bool:
    """Told to mend somebody: they walk to where the power reaches, out of a foe's reach too, and use it once they are
    there and can pay; until then the order stands. Whether that was their turn."""
    order = play.row["power_order"]
    whom = companion_powers.on_whom(play.combat, play.actor_id, use, _s(order.get("target")), "")
    if not whom:
        _lapses(play)
        return False
    play.row["power_order"] = {**order, "target": whom}  # who it is for doesn't change on the way
    if companion_powers.out_of_range(play.combat, play.actor_id, whom, use, play.ground):
        if not companion_powers.needs_it(play.combat, whom, use) or not play.ground.joined(play.combat, play.actor_id, whom):
            _lapses(play)
            return False
        if play.pinned:
            return False
        way = play.ground.to_reach(play.combat, play.actor_id, whom, use.squares, unstruck=False)
        way = way if way is not None else _toward(play, whom)
        if way is None:
            return False
        if way.cost + use.price > play.left:
            before = play.row.get("cell")
            play.goes(way, toward=whom, how="to_mend")
            if play.row.get("cell") == before and not play.over:
                return False
            play.left = 0
            return True
        play.goes(way, toward=whom, how="to_mend")
        if play.over:
            return True
    play.uses("", told=True)
    return play.over


# -- by themselves -----------------------------------------------------------------------------------------------------
def _mends_afar(play: _Turn) -> bool:
    """Somebody is hurt badly and out of the range of a power that mends: they walk to where it reaches, if they leave
    nobody's reach and can pay for both; with nobody before them, else as far that way as they come. Whether that was
    their turn."""
    if play.pinned:
        return False
    uses = companion_powers.unhesitating(play.simulation, play.combat, companion_powers.left_to_them(
        play.simulation, play.combat, play.actor_id, points=play.left))
    needs = list(companion_powers.mending(play.combat, uses))
    if not needs or any(not companion_powers.out_of_range(play.combat, play.actor_id, whom, use, play.ground)
                        for use, whom in needs):
        return False
    ways = [(play.ground.to_reach(play.combat, play.actor_id, whom, use.squares, unstruck=True), use, whom)
            for use, whom in needs]
    best = min(((way.cost + use.price, number) for number, (way, use, _) in enumerate(ways) if way is not None),
               default=None)
    if best is None:
        return False
    way, use, whom = ways[best[1]]
    if best[0] <= play.left:
        play.goes(way, toward=whom, how="to_mend")
        play.uses("")
        return play.over
    if play.reached:
        return False
    play.goes(way, toward=whom, how="to_mend")
    play.left = 0 if not play.over and way.cost > play.left else play.left
    _strikes_who_is_there(play)
    return True


def _by_role(play: _Turn, sent: str) -> None:
    if sent:
        play.uses(sent)
        _goes_for(play, [sent], leaving=True)
    elif play.shoots:
        play.uses(_aimed(play))
        _goes_for(play, [_aimed(play)], leaving=False)
    elif play.row.get("goes_round"):
        _goes_round(play)
    elif play.role == "protector":
        play.uses(_aimed(play))  # and that says whom they guard
        if not play.over:
            _guards(play, leaving=False)
    elif play.role == "keeps_back":
        _keeps_back(play)
    else:
        play.uses(_aimed(play))
        _goes_for(play, front_targets(play.combat), leaving=False)


def _keeps_back(play: _Turn) -> None:
    """They strike only who came for them, and else go where the nearest foe is farthest, out of nobody's reach."""
    came = _aimed(play)
    play.uses(came)
    if play.over:
        return
    came = _aimed(play)
    if came in play.reached:
        play.hits(came)
    elif not play.pinned:
        play.goes(play.ground.far_from_foes(play.combat, play.actor_id, play.left, unstruck=True), how="back")


def _goes_for(play: _Turn, named: list[str], *, leaving: bool) -> None:
    """The first of ``named`` they can strike this turn without leaving anyone's reach; else whoever they reach; and
    with nobody there, on the way to the first of them there is a way to. ``leaving``: sent at that one, they go, and
    take the blows it costs."""
    if play.over:
        return
    named = [foe for foe in named if distance.in_the_fight(participant(play.combat, foe))]
    if play.shoots:
        _shoots_at(play, next(iter(named), ""), leaving=leaving)
        return
    if not play.pinned:
        for foe in named:
            way = play.ground.to_strike(play.combat, play.actor_id, foe, most=play.left - play.price)
            if way is not None:
                play.goes(_opposite(play, foe, way), toward=foe)
                _then(play, foe)
                return
        if leaving or not play.reached:
            for foe in named:
                way = play.ground.to_strike(play.combat, play.actor_id, foe)
                if way is None:
                    walk = play.ground.walk(play.combat, play.actor_id, foe, play.left, least=play.price)
                    way = walk and play.ground.ways_of(play.combat, play.actor_id).way(walk.cell)
                if way is not None:
                    play.sets_out(way, foe)
                    _then(play, foe)
                    return
    _strikes_who_is_there(play)


def _shoots_at(play: _Turn, foe: str, *, leaving: bool) -> None:
    """At one they see they shoot; else they go where they see it, by the cheapest way that leaves nobody's reach, or as
    near that as they come (section 10). One foe beside them they leave first, and take its blow; with nobody beside
    them they go behind cover where that leaves them a shot (section 8)."""
    if not (leaving or play.pinned) and _keeps_away(play, foe):
        return
    if foe and not play.pinned and not play.gets_at(foe):
        ground, combat, me = play.ground, play.combat, play.actor_id
        way = ground.to_reach(combat, me, foe, companion_powers.WHOLE_FIELD, unstruck=not leaving)
        if way is None:
            walk = ground.walk(combat, me, foe, play.left, least=play.price, shoots=True)
            way = walk and ground.ways_of(combat, me).way(walk.cell)
        if way is not None:
            play.sets_out(way, foe, how="to_see")
    if foe and play.gets_at(foe):
        _then(play, foe)
    else:
        _strikes_who_is_there(play)


def _keeps_away(play: _Turn, foe: str) -> bool:
    """A shooter's own step before their shot, as one that keeps away takes it (section 6); whether they took it."""
    ground, combat, me, pays = play.ground, play.combat, play.actor_id, play.left - play.price
    beside, aimed = distance.engaged_with(combat, me), foe if foe in play.seen else _aimed(play)
    if not aimed or pays <= 0 or play.row.get("post") or play.row.get("guards"):
        return False
    if len(beside) == 1 and not play.row.get("stepped_away"):
        way, how = ground.steps_away(combat, me, aimed, pays), "away"
    elif not beside and foe in play.seen:
        way, how = ground.to_cover(combat, me, foe, pays), "to_cover"
    else:
        return False
    if way is None:
        return False
    if how == "away":
        play.row["stepped_away"] = 2
    play.goes(way, toward=aimed, how=how)
    if not play.over:
        _then(play, aimed)
    return True


def _opposite(play: _Turn, foe: str, way: Any) -> Any:
    """Of the ways to strike a foe, one to the side across from another of the party, unless it costs them a blow."""
    behind = play.ground.round(play.combat, play.actor_id, foe, play.left - play.price)
    if behind is None or (play.left - behind.cost) // play.price < (play.left - way.cost) // play.price:
        return way
    return behind


def _goes_round(play: _Turn) -> None:
    """Told to flank: to the side of their foe across from one of the party; where there is no such square, beside it as
    ever, and the turn says so. A foe the order named is the one, and they leave whoever stands before them for it;
    while no way at all leads to that one, they fight whoever else there is."""
    told = play.row.get("goes_round")
    told = told if isinstance(told, str) and not distance.waiting(play.combat, told) else ""
    named = list(dict.fromkeys([*([told] if told else []), *front_targets(play.combat)]))
    play.uses(next(iter(named), ""))
    named = [foe for foe in named if distance.in_the_fight(participant(play.combat, foe))]
    if play.over or not named:
        return
    told = told if told in named else ""
    foe = told or next((one for one in named if one in play.reached), named[0])
    way = None
    if not play.pinned:  # nobody gets a blow at them for it, but where the one named is had no other way
        most = points.run(play.left)
        way = play.ground.round(play.combat, play.actor_id, foe, most, unstruck=True)
        if way is None and (not play.reached or (told and foe not in play.reached)):
            way = play.ground.round(play.combat, play.actor_id, foe, most, unstruck=False)
    if way is not None:
        play.sets_out(way, foe)
        play.row.pop("no_way_round", None)
        _then(play, foe)
        return
    others = [one for one in named if one != foe]
    cut_off = bool(told) and foe not in play.reached and play.ground.cut_off(play.combat, play.actor_id, foe)
    before = play.left
    _goes_for(play, [*others, foe] if cut_off else [foe] if told else [foe, *others], leaving=bool(told) and not cut_off)
    if told and play.left == before:  # got nowhere; one who keeps back strikes too, for they were sent to fight
        play.hits(next(iter(play.reached), ""))
    if not play.over and (cut_off or foe in play.reached) and _s(play.row.get("no_way_round")) != foe:
        play.row["no_way_round"] = foe  # said once of each
        play.says("no_way_round", target_id=foe)


def _then(play: _Turn, foe: str) -> None:
    """After the walk: a power that reaches from here, if none was used, and the blows."""
    play.uses(foe)
    play.hits(foe) if distance.in_the_fight(participant(play.combat, foe)) else _strikes_who_is_there(play)


def _strikes_who_is_there(play: _Turn, first: str = "") -> None:
    """From where they stand: a power, if none was used, and their blows at ``first`` or whoever else they reach. One
    who shoots strikes whom they would, and one who keeps back only who came for them."""
    if play.over:
        return
    aimed = _aimed(play)
    play.uses(first or aimed)
    if play.over:
        return
    if play.shoots:
        play.hits(_aimed(play))
        return
    reached = play.reached
    aimed = next((one for one in (first, aimed) if one in reached), "")
    play.hits(aimed or ("" if play.role == "keeps_back" else next(iter(reached), "")))


def _beside(play: _Turn, ward: str) -> bool:
    ground, combat = play.ground, play.combat
    return ground.beside(ground.body(combat, play.actor_id), ground.body(combat, ward))


def _toward(play: _Turn, whom: str) -> Any:
    """As near one of their own as they come when no way leads beside them now."""
    walk = play.ground.walk(play.combat, play.actor_id, whom, play.left, least=play.left + 1)
    return play.ground.ways_of(play.combat, play.actor_id).way(walk.cell) if walk else None


__all__ = ["turn"]
