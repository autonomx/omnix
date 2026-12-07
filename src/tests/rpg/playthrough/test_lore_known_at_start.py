"""Playthrough: a bundled world's Lore tab opens with what anyone in it knows (Vesper-9's known-at-start.json)."""
from __future__ import annotations

from tests.rpg.playthrough.campaigns import POSTGRES

pytestmark = POSTGRES


def _lore(session_id: str):
    from app.apps.rpg.edge.api.feature_routes.rpg_world_library_routes import SESSION_CAMPAIGN_SESSIONS
    from app.apps.rpg.genesis.forge.campaign_lore_store import load_campaign_lore
    from app.apps.rpg.session.service import load_session

    session, _ = load_campaign_lore(session_id, load_session(session_id), ensure_current_location=True,
                                    sessions=SESSION_CAMPAIGN_SESSIONS)
    return session


def test_vesper_lore_opens_with_what_the_city_knows(launch) -> None:
    from app.apps.rpg.genesis.forge.campaign_lore_api import campaign_lore_document_payload, campaign_lore_payload

    play = launch("vesper")
    session = _lore(play.session_id)
    lore = campaign_lore_payload(session)

    # Common knowledge is readable from the first turn; people, quests and the crises still wait for play.
    titles = {document["title"]: document for document in lore["documents"]}
    assert "History and Timeline" in titles and "Roles, Archetypes, Skills and Talents" in titles
    assert not {"Quests, Jobs and Contracts", "Current Conflicts and Pressures", "Opening Threads"} & set(titles)
    # A profile's topics are filed under their counterparts, not all under World Lore.
    categories = {row["label"] for row in lore["categories"]}
    assert {"Classes", "Monsters", "Factions", "History & Calendar", "Regions", "Items"} <= categories
    assert "Helix Meridian" in {row["name"] for row in lore["dossiers"]["factions"]}

    # Every page opens, and none shows a hidden truth.
    groups = campaign_lore_document_payload(session, titles["Corporations, Gangs, Governments and Institutions"]
                                            ["document_id"])["document"]
    assert groups["full_text"].startswith("Power is distributed among corporations")
    assert groups["category"] == "Factions"
    helix = next(row for row in lore["dossiers"]["factions"] if row["name"] == "Helix Meridian")
    assert "A board struggle divides" not in str(helix)
