"""Trust, standing and memories by whom a person takes the hero for (stealth-and-intrigue.md, section 7), and the list
of the code's readers of trust: each says which of the two it asks for."""
from __future__ import annotations

import re
from pathlib import Path

from app.apps.rpg.foundation.state import changes as c
from app.apps.rpg.foundation.state import intrigue_book as B
from app.apps.rpg.foundation.state.reducer import reduce
from app.apps.rpg.rules import people_memory as P
from app.apps.rpg.rules.intrigue import esteem as E

from .test_crime_reach import SQUARE, TOMAS, _at, _sim
from .test_intrigue_law import LOOK, _hooded
from app.apps.rpg.foundation.state.bond import own_trust, shown_trust

ROOT = Path(__file__).resolve().parents[4] / "src" / "app" / "apps" / "rpg"
# "as they see it" goes by ``trust_met``; "the hero's own" by what stands between them and the hero, whatever is worn.
AS_THEY_SEE_IT = {
    "rules/aspirations/turns.py", "rules/aspirations/view.py", "rules/checks.py", "rules/crime/cells_ways.py", "rules/crime/notice.py",
    "rules/dialogue/disposition.py", "rules/dialogue/plan.py", "rules/economy/wares.py", "rules/interactions/items.py", "rules/economy/credit.py",
    "rules/health/treat.py", "rules/leisure.py", "rules/undertakings/moves.py"}
THE_HERO_S_OWN = {
    "edge/api/payloads/player_view.py", "narration/lore_links.py", "narration/presentation/dialogue_quality_text.py",
    "rules/aspirations/back.py", "rules/aspirations/further.py", "rules/brokers/members.py", "rules/character/company.py", "rules/combat/member_sheet.py", "rules/crafts/teachers.py", "rules/crime/cells_ways.py", "rules/crime/court_moves.py", "rules/economy/credit.py",
    "rules/family/acts.py", "rules/family/card.py", "rules/family/help.py", "rules/family/home.py", "rules/family/news.py",
    "rules/family/outcomes.py", "rules/here_order.py", "rules/intrigue/captives_day.py", "rules/intrigue/esteem.py", "rules/intrigue/looks.py", "rules/life_stories/picture.py", "rules/callings.py",
    "rules/party/deeds.py", "rules/party/join.py", "rules/party/members.py", "rules/party/pairs.py",
    "rules/party/romance.py", "rules/party/stories.py", "rules/politics/acts.py", "rules/politics/government.py", "rules/politics/told.py",
    "rules/powers/bond.py", "rules/quest/layers.py", "rules/quest/progress.py", "rules/quest/settling.py", "rules/undertakings/confiding.py",
    "rules/undertakings/confiding_wish.py", "rules/undertakings/moves.py", "rules/undertakings/peace.py",
    "rules/undertakings/peacing.py", "rules/undertakings/wishing.py"}


def _trusting(doc: dict, npc: str, trust: int) -> dict:
    return reduce(doc, [c.RegardChanged(npc_id=npc, name="Tomas", delta=trust, reason="gift:bread")])[0]


def _masked(trust: int = 30, seen: str = B.FOOLED) -> dict:
    doc = _trusting(_at(SQUARE, 10 * 60, (TOMAS,)), TOMAS, trust)
    return _hooded(doc, seen=seen, who=(TOMAS,))


def test_a_guise_starts_from_no_trust_and_the_hero_s_own_stands() -> None:
    sim = _sim(_masked())
    assert E.trust_met(sim, TOMAS) == 0 and own_trust(sim, TOMAS) == 30
    assert E.trust_met(_sim(_masked(seen=B.KNOWS)), TOMAS) == 30


def test_what_somebody_who_knows_keeps_back_counts_and_is_never_shown() -> None:
    sim = _sim(_masked(seen=B.KNOWS))
    sim["intrigue"]["held"] = {TOMAS: -20}
    assert own_trust(sim, TOMAS) == 10 == E.trust_met(sim, TOMAS)
    assert shown_trust(sim, TOMAS) == 30


def test_a_memory_of_the_mask_is_the_mask_s_until_they_find_it_out() -> None:
    doc = _masked()
    sim = _sim(doc)
    row = {"id": "m1", "kind": "helped", "subject": LOOK, "text": "a stranger in a hood gave me bread", "day": 1,
           "guise": {"look": LOOK, "name": ""}}
    assert not E.of_the_hero(sim, TOMAS, row) and E.of_the_guise(E.seen(sim, TOMAS), row)
    known = _sim(_masked(seen=B.KNOWS))
    assert E.of_the_hero(known, TOMAS, row)
    assert E.of_the_hero(sim, TOMAS, {**row, "knew": True}) and not E.of_the_guise(E.seen(sim, TOMAS), {**row, "knew": True})
    assert E.of_the_hero(sim, TOMAS, {key: value for key, value in row.items() if key != "guise"})


def test_every_reader_of_trust_is_named_with_which_trust_it_asks_for() -> None:
    reads = re.compile(r"\btrust_met\(|\bown_trust\(|\bshown_trust\(|\btrust_of\(|relationship_state|\bbond\(")
    writes = {"foundation/", "session/", "genesis/", "narration/speaker", "rules/contracts.py"}
    found = {path.relative_to(ROOT).as_posix() for path in ROOT.rglob("*.py") if reads.search(path.read_text("utf-8"))}
    found = {name for name in found if not any(name.startswith(prefix) for prefix in writes)}
    assert found - AS_THEY_SEE_IT - THE_HERO_S_OWN == set(), "say whose trust it reads (section 7)"
    met = {name for name in found if "trust_met(" in (ROOT / name).read_text("utf-8")}
    assert met - {"rules/intrigue/esteem.py"} == AS_THEY_SEE_IT
    assert P.memories_met  # the pair of it for memories


def test_a_false_name_on_a_bare_face_is_found_out_name_by_name() -> None:
    sim = _sim(_trusting(_at(SQUARE, 10 * 60, (TOMAS,)), TOMAS, 0))
    row = {"id": "m1", "kind": "gift", "subject": B.FACE, "text": "Tam gave me bread", "day": 1,
           "guise": {"look": B.FACE, "name": "Tam"}}

    def looked(**names: str) -> dict:
        return {**sim, "intrigue": {"looks": {B.FACE: {TOMAS: {"seen": B.KNOWS, "names": names}}}}}

    assert not E.of_the_hero(looked(Tam=B.FOOLED, Jory=B.KNOWS), TOMAS, row)
    assert E.of_the_hero(looked(Tam=B.KNOWS), TOMAS, row)
