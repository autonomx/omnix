"""The narrator's claims about what a world fact can change (docs/rpg/design/delayed-consequences.md, section 8):
scenarios 30 and 36, whose words are read, what is a claim and what only looks like one."""
from __future__ import annotations

import copy
import gzip
import json
from pathlib import Path

import pytest

from app.apps.rpg.foundation.state import changes as c, coin_book as B, facts_book
from app.apps.rpg.foundation.state.reducer import reduce
from app.apps.rpg.narration.narrative_engine import (
    AuthorityClass,
    BeatKind,
    BeatPurpose,
    EvidenceRecord,
    NarrativeBeat,
    NarrativeBlock,
    NarrativePlan,
    NarrativeValidator,
    PresentationProfile,
    TurnPresentationRequest,
    VisibilityClass,
)
from app.apps.rpg.rules import fact_claims, later
from app.apps.rpg.rules.economy import quotes
from app.apps.rpg.session.campaign_state import upcast_campaign_document
from app.apps.rpg.session.narrative_engine_bridge import _fact_claims

FIXTURE = Path(__file__).resolve().parents[2] / "rpg" / "fixtures" / "campaign_documents_v5" / "aurelia.json.gz"
GROVE, VILLAGE, CITY = ("location:aurelia:arrival-grove", "location:aurelia:starfall-village",
                        "location:aurelia:valecourt")
REGION = "region:meridian-heartland"  # Valecourt's
LIORA, RHEA = "npc:liora-fen", "npc:captain-rhea-sunward"
DEAR = "Bread in Valecourt has gone up."


def _document(at: str = GROVE) -> dict:
    document = upcast_campaign_document(json.loads(gzip.decompress(FIXTURE.read_bytes())))
    document["simulation_state"]["world_model"]["fact_effects"] = [
        {"when": {"bread": "dear"}, "price": {"region": REGION, "percent": 30}},
        {"when": {"stall": "shut"}, "closes": {"provider": LIORA}},
        {"when": {"captain": "gone"}, "whereabouts": {"npc": RHEA, "away": True}},
    ]
    return reduce(document, [c.LocationChanged(location_id=at, location_name=at.rsplit(":", 1)[-1])])[0]


def _write(document: dict, fact: str, value: str, *, known: bool) -> dict:
    return reduce(document, later.write(document["simulation_state"], fact, value, source="quest:other", known=known,
                                        told="So it is.")[0])[0]


def _claims(document: dict, text: str, *evidence: str) -> list[str]:
    return fact_claims.claimed(text, fact_claims.facts(document["simulation_state"]), evidence)


def _short_of_grain(document: dict) -> dict:
    document = copy.deepcopy(document)
    simulation = document["simulation_state"]
    book, model = simulation["world_economy"], simulation["world_model"]["economy"]
    for holder in quotes.retail_holders(model, CITY, "goods:food"):
        book[B.HOLDERS][holder][B.COUNTS].setdefault(CITY, {})["goods:food"] = 0
    return document


# -- scenario 30: what the hero couldn't know -----------------------------------------------------------------------


def test_a_price_rise_nobody_told_the_hero_of_is_refused_in_the_same_words_whatever_is_true() -> None:
    nothing = _document()
    waiting = copy.deepcopy(nothing)
    waiting["simulation_state"]["later_facts"] = {facts_book.ROWS: {"quest:barge:sell#bread": {
        "fact": "bread", "value": "dear", "source": "quest:barge:sell", "due": 90, "order": 1}}}
    landed = _write(nothing, "bread", "dear", known=False)
    dear_there = _short_of_grain(nothing)
    refused = [_claims(document, DEAR) for document in (nothing, waiting, landed, dear_there)]
    assert refused == [["Valecourt: prices up"]] * 4

    heard = _write(nothing, "bread", "dear", known=True)
    assert _claims(heard, DEAR) == []
    assert _claims(heard, "Bread in Valecourt is cheap again.") == ["Valecourt: prices down"]
    assert _claims(nothing, DEAR, "A carter says bread is dear in Valecourt.") == []  # this turn's own news
    assert _claims(nothing, DEAR, "A carter says bread is dear in Starfall Village.") == ["Valecourt: prices up"]


# -- scenario 36: what can be seen where the hero stands -----------------------------------------------------------


def test_in_the_market_what_a_good_costs_bears_the_claim_out_and_nowhere_else() -> None:
    assert _claims(_short_of_grain(_document(CITY)), "Grain in Valecourt has gone up.") == []
    assert _claims(_document(CITY), "Grain in Valecourt has gone up.") == ["Valecourt: prices up"]
    for elsewhere in (GROVE, VILLAGE):
        assert _claims(_short_of_grain(_document(elsewhere)), "Grain in Valecourt has gone up.") == ["Valecourt: prices up"]
    # The fact itself is unheard, but its effect is what the stalls ask here.
    assert _claims(_write(_document(CITY), "bread", "dear", known=False), DEAR) == []


# -- what is a claim ------------------------------------------------------------------------------------------------


@pytest.mark.parametrize("text", [
    "Bread may go up in Valecourt.",
    "Has bread in Valecourt gone up?",
    "Bread in Valecourt has not gone up.",
    "They say bread in Valecourt has gone up.",
    "She fears that prices in Valecourt have doubled.",
    "\u201cBread in Valecourt has gone up,\u201d the baker says.",
    "Smoke has gone up in Valecourt.",
    "The river in Valecourt has risen.",
    "In Valecourt the road rose steeply.",
    "Bread in Starfall Village has gone up.",  # no effect names it
    "Liora Fen shuts the lid of her chest.",
    "Liora Fen has closed her eyes.",
    "Liora Fen reopened the old mill road herself.",
    "Liora Fen has stopped selling to the gloved man.",
    "Rhea has gone back to her drink.",
    "Rhea has gone quiet.",
    "Rhea left the table.",
    "Captain Rhea Sunward would have left town.",
    "Rhea is back in her chair.",
    "Rhea is gone quiet.",
    "Rhea is gone from the table.",
    "Rhea is gone before you can answer.",
    "Rhea is no longer in her chair.",
    "Rhea is no longer smiling.",
    "By morning Rhea might be gone.",
    "The look of trust in Rhea is gone.",
    "Rhea's smile is gone.",
    "They say Captain Rhea Sunward is no longer in town.",
    "At dawn Tobb Sunward has left town.",  # another of her family
    "Captain Rhea Sunward left the village green and went inside.",
    "Captain Rhea Sunward left the town hall an hour ago.",
    "Captain Rhea Sunward has returned to the village well with two buckets.",
    "Captain Rhea Sunward has fled Valecourt's market.",
    "The rooms in Valecourt are cheap and clean.",  # so they are; nothing says they weren't
    "Prices in Valecourt are high, as the painted board shows.",
    "Wine in Valecourt was dear and sour.",
    "A room in Valecourt costs more than she has.",
])
def test_a_doubtful_sentence_passes(text: str) -> None:
    assert _claims(_document(VILLAGE), text) == []


@pytest.mark.parametrize(("text", "claim"), [
    ("The price of bread across the Meridian Heartland has doubled.", "Meridian Heartland: prices up"),
    ("Bread is dearer in Valecourt now.", "Valecourt: prices up"),
    ("Prices in Valecourt have fallen.", "Valecourt: prices down"),
    ("Bread is dear in Valecourt now.", "Valecourt: prices up"),
    ("Bread in Valecourt is suddenly very expensive.", "Valecourt: prices up"),
    ("Prices in Valecourt are low again.", "Valecourt: prices down"),
    ("Bread in Valecourt costs more than it did.", "Valecourt: prices up"),
    ("Captain Rhea Sunward left Valecourt two days ago.", "Captain Rhea Sunward: gone away"),
    ("Liora Fen has closed up shop.", "Liora Fen: closed"),
    ("Liora Fen's stall is shut for good.", "Liora Fen: closed"),
    ("Captain Rhea Sunward has left town.", "Captain Rhea Sunward: gone away"),
    ("At last Captain Rhea has left town.", "Rhea: gone away"),
    ("Captain Rhea Sunward left town under cover of dark.", "Captain Rhea Sunward: gone away"),
    ("Bread in Valecourt costs twice what it did.", "Valecourt: prices up"),
    ("Captain Rhea Sunward has fled Valecourt.", "Captain Rhea Sunward: gone away"),
    ("Captain Rhea Sunward has returned to Valecourt.", "Captain Rhea Sunward: come back"),
    ("Captain Rhea Sunward is no longer in town.", "Captain Rhea Sunward: gone away"),
    ("Captain Rhea Sunward is no longer in Valecourt.", "Captain Rhea Sunward: gone away"),
    ("Captain Rhea Sunward no longer lives in the city.", "Captain Rhea Sunward: gone away"),
    ("Captain Rhea Sunward has gone from Valecourt.", "Captain Rhea Sunward: gone away"),
    ("Captain Rhea Sunward is gone.", "Captain Rhea Sunward: gone away"),
    ("The gate stands open, and Captain Rhea Sunward is gone now.", "Captain Rhea Sunward: gone away"),
])
def test_a_plain_claim_that_nothing_bears_out_is_found(text: str, claim: str) -> None:
    document = _document(CITY)
    document["simulation_state"]["world_model"]["routines"] = []
    known = fact_claims.facts(document["simulation_state"])
    for row in known.values():
        row["may"], row["near"] = [], False
    assert claim in fact_claims.claimed(text, known)


def test_a_seller_and_a_person_are_borne_out_by_what_the_hero_knows() -> None:
    document = _document(CITY)
    gone, shut = "Captain Rhea Sunward has left town.", "Liora Fen has closed up shop."
    assert _claims(document, gone) == ["Captain Rhea Sunward: gone away"]
    assert _claims(_write(document, "captain", "gone", known=False), gone) == ["Captain Rhea Sunward: gone away"]
    assert _claims(_write(document, "captain", "gone", known=True), gone) == []
    assert _claims(_write(document, "stall", "shut", known=True), shut) == []


@pytest.mark.parametrize("text", ["Captain Rhea Sunward is no longer in town.", "Captain Rhea Sunward is gone."])
def test_gone_and_no_longer_in_town_are_refused_alike_whether_or_not_they_are_so(text: str) -> None:
    document = _document(GROVE)
    refused = ["Captain Rhea Sunward: gone away"]
    assert _claims(document, text) == refused == _claims(_write(document, "captain", "gone", known=False), text)
    assert _claims(_write(document, "captain", "gone", known=True), text) == []
    assert _claims(document, text, "Captain Rhea Sunward has left town.") == []


def test_is_gone_may_mean_the_room_where_the_person_would_be() -> None:
    document = _document(GROVE)
    usual = sorted(fact_claims._usual_places(document["simulation_state"], RHEA))[0]
    here = reduce(document, [c.LocationChanged(location_id=usual, location_name="Here")])[0]
    assert _claims(here, "Captain Rhea Sunward is gone.") == []


def test_a_world_without_effects_costs_the_check_nothing() -> None:
    document = _document()
    document["simulation_state"]["world_model"]["fact_effects"] = []
    assert fact_claims.facts(document["simulation_state"]) == {} and _fact_claims(document) == {}


# -- whose words ----------------------------------------------------------------------------------------------------


def _issues(document: dict, kind: BeatKind, *evidence: str) -> list[str]:
    speaker = "npc:bryn" if kind is BeatKind.DIALOGUE else None
    beat = NarrativeBeat(beat_id="beat:1", sequence=1, kind=kind, purpose=BeatPurpose.DIRECT_ANSWER, speaker_id=speaker)
    block = NarrativeBlock(block_id="block:1", beat_id="beat:1", sequence=1, kind=kind,
                           purpose=BeatPurpose.DIRECT_ANSWER, text=DEAR, speaker_id=speaker)
    records = tuple(EvidenceRecord(evidence_id=f"evidence:{at}", content=line, authority=AuthorityClass.OBJECTIVE_CANON,
                                   visibility=VisibilityClass.PUBLIC) for at, line in enumerate(evidence))
    request = TurnPresentationRequest(
        request_id="request:1", turn_id="turn:1", campaign_id="campaign:1", player_input="I look round.",
        actor_ids=("npc:bryn",), target_actor_id=None, authoritative_outcome={}, metadata=_fact_claims(document))
    plan = NarrativePlan(request_id="request:1", mode="dialogue", profile=PresentationProfile.IMMERSIVE,
                         word_budget=(1, 80), beats=(beat,), must_answer="", metadata={})
    report = NarrativeValidator().validate(request, plan, records, (block,))
    return [issue.message for issue in report.issues if issue.code == "unsupported_fact_claim"]


def test_the_narrators_claim_is_refused_and_a_bakers_is_not() -> None:
    refused = _issues(_document(), BeatKind.NARRATION)
    assert len(refused) == 1 and "Valecourt: prices up" in refused[0]
    assert _issues(_write(_document(), "bread", "dear", known=False), BeatKind.NARRATION) == refused
    assert _issues(_document(), BeatKind.DIALOGUE) == []
    assert _issues(_document(), BeatKind.NARRATION, "Bread is dear in Valecourt.") == []
