"""Crime and law, phase 5 (docs/rpg/design/crime-and-law.md, section 14): stolen goods recognized by honest sellers
where word of the theft has arrived, and by their owners offered them or seeing them worn."""
from __future__ import annotations

from app.apps.rpg.foundation.state import changes as c
from app.apps.rpg.foundation.state.reducer import reduce
from app.apps.rpg.rules.crime import goods as G, law as L, record as R
from app.apps.rpg.rules.crime.tick import law_tick
from app.apps.rpg.rules.economy.crime import theft_known
from app.apps.rpg.rules.economy.trade import sell

from .test_crime_places import ORIK, SQUARE, TOWN, _at, _of, _sim

ACT = "act:test:ring"
RING = "item:silver-ring!ring"
WATCH_POST = "location:market-road:northern-watch"


def _stolen(doc: dict, *, known: bool = False) -> dict:
    """Orik's ring, stolen at the square under the Town Council's law, in the hero's pack."""
    act = c.ActCommitted(act_id=ACT, law_id=TOWN, kind="theft", place_id=SQUARE, victim_id=ORIK, value=40,
                         taken=[{"item_id": RING, "source": "pocket", "place_id": SQUARE}], outcome="done")
    added = c.ItemAdded(item_id=RING, name="Silver Ring", fields={"stolen_from": SQUARE, "stolen_owner": ORIK,
                                                                     "act_id": ACT, "value": 40})
    doc, _ = reduce(doc, [act, added])
    if known:
        doc, _ = reduce(doc, [R.known(TOWN, R.incident_of(ACT), "theft", act_id=ACT, place_id=SQUARE,
                                      victim_id=ORIK, value=40, day=0)])
    return doc


def _ring(doc: dict) -> dict:
    from app.apps.rpg.rules.interactions.items import inventory_items

    return next(row for row in inventory_items(_sim(doc)) if row.get("item_id") == RING)


def _case(doc: dict) -> dict:
    return L.cases(_sim(doc), TOWN).get(R.incident_of(ACT), {})


def test_word_of_a_theft_is_known_where_the_law_knows_it_and_word_has_come() -> None:
    unseen = _stolen(_at())
    assert not G.known_at(_sim(unseen), _ring(unseen), SQUARE)  # nobody has told the law
    doc = _stolen(_at(), known=True)
    ring = _ring(doc)
    assert G.known_at(_sim(doc), ring, SQUARE) and theft_known(_sim(doc), ring, "any market")
    assert not G.known_at(_sim(doc), ring, WATCH_POST)  # another law's lands


def test_an_honest_seller_who_knows_refuses_it_and_reports_it() -> None:
    doc = _stolen(_at(), known=True)
    reported = G.refused_by_seller(_sim(doc), _ring(doc), SQUARE)
    assert reported is not None and "sends word to the watch" in reported[1][0]
    identified = _of(reported[0], c.OffenceIdentified)[0]
    assert identified.how == "recognized" and identified.incident_id == R.incident_of(ACT)
    doc, _ = reduce(doc, reported[0])
    assert _case(doc)["identified"]["how"] == "recognized"
    again = G.refused_by_seller(_sim(doc), _ring(doc), SQUARE)
    assert again is not None and again[0] == []  # refused still, but the record has it already


def test_the_owner_offered_their_own_ring_knows_it_and_the_sale_says_so() -> None:
    doc = _stolen(_at(present=(ORIK,)))
    outcome = sell(_sim(doc), RING, ORIK)
    assert outcome is not None and outcome.kind == "refused" and not outcome.refused
    assert "theirs" in outcome.lines[0]
    assert _of(outcome.changes, c.IncidentKnown) and _of(outcome.changes, c.OffenceIdentified)[0].how == "recognized"
    doc, _ = reduce(doc, outcome.changes)
    assert L.legal_status(_sim(doc), TOWN).warrant == "wanted"


def test_an_owner_who_sees_it_worn_knows_it_once() -> None:
    doc = _stolen(_at(hour=10, present=(ORIK,)))
    carried = G.seen_worn(_sim(doc))
    assert carried == ([], [])  # in the pack, not worn
    doc["simulation_state"]["player_state"]["inventory_state"]["equipment"]["ring"] = RING
    seen, lines = G.seen_worn(_sim(doc))
    assert _of(seen, c.OffenceIdentified)[0].how == "recognized" and "Orik sees the Silver Ring" in lines[0]
    minute = L.now(_sim(doc))
    ticked, told = law_tick(_sim(doc), before=minute, after=minute + 10)  # his own discovery the same tick
    assert len(_of(ticked, c.IncidentKnown)) == 1 and _of(ticked, c.OffenceIdentified)[0].how == "recognized"
    assert any("Orik sees" in line for line in told)
    reduce(doc, ticked)  # one case, known once and identified once
    doc, _ = reduce(doc, seen)
    assert G.seen_worn(_sim(doc)) == ([], [])
