"""What travelling with the hero makes of a companion (docs/rpg/design/conduct-and-character.md, section 7; Q-798,
Q-806). Pure.

``company`` is a consequence step after the party's own (``party_deeds``): each member's tally of the hero's deeds
**they saw**, for and against on mercy, honesty and loyalty, by the signs of the conduct table. It is worked out from
who witnessed what and never from the hero's conduct, so it holds nothing a companion doesn't know. ``ready`` gives the
day's list (``day``) the companions whose tally is one-sided enough; ``told`` is what they have to say of it at camp.
"""
from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import TYPE_CHECKING, Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import character_book as B
from app.apps.rpg.foundation.state import conduct_book as C
from app.apps.rpg.foundation.state.changes import CompanionSaw, CompanionTally, StateChange
from app.apps.rpg.rules.character import now as N
from app.apps.rpg.rules.character import table as T

if TYPE_CHECKING:
    from app.apps.rpg.rules.character.day import Candidate

SCALES = (C.MERCY, C.HONESTY, C.LOYALTY)
# What a member saw, as the party's rule names it, for each kind of deed the conduct table weighs. What nobody but the
# hero can know of (a lie told as word, a share taken, a plan given away) isn't here.
SEEN_AS: dict[str, frozenset[str]] = {
    "attacked": frozenset({"attack"}),
    C.KILLED_YIELDED: frozenset({"finished"}),
    "let_go": frozenset({"spared"}),
    "walked_on": frozenset({"spared"}),
    "threatened": frozenset({"intimidate"}),
    "brought_in": frozenset({"delivered"}),
    "deceived": frozenset({"deceive"}),
    "bribed": frozenset({"bribe", "bribe_refused"}),
    C.STOLE: frozenset({"theft"}),
    "tried_to_steal": frozenset({"theft"}),
    "stole_from_poor": frozenset({"theft_poor"}),
    "set_fire": frozenset({"arson"}),
    C.GAVE_BACK: frozenset({"returned"}),
    "kept_promise": frozenset({"promise_kept"}),
    "broke_promise": frozenset({"promise_broken"}),
}
_TOLD_DAYS = 60  # a change is told of at camp within so many days, or not at all


def company(simulation: Mapping[str, Any], changes: Sequence[StateChange], *, before: Mapping[str, Any],
            player: bool) -> tuple[list[StateChange], list[str]]:
    """The turn's ``CompanionSaw``, or nothing: what each member saw, and the tallies of whoever is a member no more,
    or was changed already. With *People can change* Off every tally goes. It says nothing."""
    from app.apps.rpg.rules.conduct.counting import counted
    from app.apps.rpg.rules.party.deeds import witnesses
    from app.apps.rpg.rules.party.members import active_members, all_members
    from app.apps.rpg.rules.settings import people_change

    part = N.part(simulation)
    swayed = set(map(_s, _l(part.get(B.SWAYED))))
    on = people_change(simulation) != "off"
    members = {_s(row.get("npc_id")) for row in all_members(simulation)} - swayed if on else set()
    left = sorted(set(_d(part.get(B.SEEN))) - members)
    here = {_s(row.get("npc_id")) for row in active_members(simulation)} & members
    seen = {pair for pair in witnesses(changes) if pair[0] in here}
    tallies: dict[tuple[str, str], list[int]] = {}
    for deed in counted(simulation, changes, before=before, player=player) if seen else ():
        as_seen = SEEN_AS.get(deed.kind, frozenset())
        for npc_id in here:
            if not any((npc_id, kind) in seen for kind in as_seen):
                continue
            for scale, weight in C.WEIGHTS[deed.kind].items():
                if scale in SCALES:
                    tallies.setdefault((npc_id, scale), [0, 0])[0 if weight > 0 else 1] += 1
    if not (tallies or left):
        return [], []
    return [CompanionSaw(left=left, tallies=[CompanionTally(npc_id=npc_id, scale=scale, good=good, bad=bad)
                                             for (npc_id, scale), (good, bad) in sorted(tallies.items())])], []


def ready(simulation: Mapping[str, Any], day: int) -> list[Candidate]:
    """The companions whose tally says something today: with the hero long enough, a friend, never changed by it, and
    eight deeds seen on one scale, three in four the same way. On a scale where they lean as the hero acts already
    there is nothing to change."""
    from app.apps.rpg.foundation.state.bond import FRIEND, at_least
    from app.apps.rpg.rules.character.day import Candidate
    from app.apps.rpg.rules.party.members import active_members, bond
    from app.apps.rpg.rules.routines import MINUTES_PER_DAY

    part = N.part(simulation)
    seen, swayed = _d(part.get(B.SEEN)), set(map(_s, _l(part.get(B.SWAYED))))
    found: list[Candidate] = []
    for row in active_members(simulation):
        npc_id, joined = _s(row.get("npc_id")), int(row.get("joined_at") or 0) // MINUTES_PER_DAY
        if (npc_id in swayed or npc_id not in seen or day - joined < T.EXAMPLE_DAYS
                or not at_least(bond(simulation, npc_id), FRIEND) or not N.may_change(simulation, npc_id)):
            continue
        moves = N.offered(N.person(simulation, npc_id), _towards(_d(seen[npc_id])))
        if moves:
            found.append(Candidate(T.EXAMPLE, npc_id, joined, (moves[0],), because={"event": T.EXAMPLE}))
    return found


def _towards(tally: Mapping[str, Any]) -> list[N.Move]:
    """The steps their tally points to, the scale they saw most on first."""
    found: list[tuple[int, int, N.Move]] = []
    for order, scale in enumerate(SCALES):
        row = _d(tally.get(scale))
        good, bad = int(row.get("for") or 0), int(row.get("against") or 0)
        if good + bad >= T.EXAMPLE_DEEDS and 4 * max(good, bad) >= 3 * (good + bad):
            found.append((-(good + bad), order, N.Move(scale, stance="for" if good > bad else "against")))
    return [move for _, _, move in sorted(found, key=lambda one: one[:2])]


def told(simulation: Mapping[str, Any], npc_id: str, day: int) -> str:
    """What a member has to say at camp of how the road with the hero has changed them, or "". It is about them; how
    the hero acts isn't said."""
    from app.apps.rpg.rules.character.telling import leaning_words

    last = _d(next(iter(_l(N.row_of(simulation, npc_id).get("last"))), None))
    if _d(last.get("because")).get("event") != T.EXAMPLE or day - int(last.get("day") or 0) > _TOLD_DAYS:
        return ""
    return leaning_words(_s(last.get("what")), _s(last.get("was")), _s(last.get("now")))


__all__ = ["SCALES", "SEEN_AS", "company", "ready", "told"]
