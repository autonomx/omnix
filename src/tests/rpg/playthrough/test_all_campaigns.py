"""*All campaigns* and bringing a deleted one back (docs/rpg/design/opening-screen.md, 1.3, 2.2 and 2.5)."""
from __future__ import annotations

from datetime import datetime

import pytest

from tests.rpg.playthrough.campaigns import POSTGRES, new_starter_game
from tests.rpg.playthrough.test_title_screen import _change, _rows, _screen, workspace  # noqa: F401  the fixture

pytestmark = POSTGRES


def _campaigns(**asked) -> dict:
    from app.apps.rpg.session.title.service import campaigns

    return campaigns(**asked)


def _ids(answer: dict) -> list[str]:
    return [card["id"] for card in answer["cards"]]


def _delete(session_id: str) -> dict:
    from app.apps.rpg.session.new_game import delete_rpg_session

    return delete_rpg_session(session_id)


def _restore(session_id: str) -> dict:
    from app.apps.rpg.session.service import restore_session

    return restore_session(session_id)


def _played(session_id: str) -> datetime:
    return _rows("SELECT updated_at FROM omnix_rpg_campaigns WHERE id = %s", session_id)[0][0]


def _played_days_ago(days: float, session_id: str) -> None:
    _change("UPDATE omnix_rpg_campaigns SET updated_at = CURRENT_TIMESTAMP - make_interval(secs => %s) WHERE id = %s",
            days * 86_400, session_id)


@pytest.fixture
def fifty(workspace) -> list[str]:  # noqa: F811
    """Fifty campaigns of one hero, played one hour apart; the 43rd has a title, a hero and a place of its own. Copies
    of one row: what is asked here is the list's work, not the launch's."""
    first = new_starter_game()
    ids = [first, *(f"{first}:{number:02}" for number in range(2, 51))]
    _change("""INSERT INTO omnix_rpg_campaigns (id, workspace_id, owner_user_id, title, revision, state_jsonb, state_hash,
                      engine_version, schema_version, seed, status, metadata, updated_at)
               SELECT id || ':' || lpad(n::text, 2, '0'), workspace_id, owner_user_id, title, revision,
                      CASE WHEN n = 43 THEN jsonb_set(jsonb_set(jsonb_set(state_jsonb,
                               '{state,player,name}', '"Isaura Quill"'),
                               '{simulation_state,player_state,name}', '"Isaura Quill"'),
                               '{state,scene,location_name}', '"The Salt_Stair"') ELSE state_jsonb END,
                      state_hash, engine_version, schema_version, seed, status, metadata,
                      updated_at - make_interval(hours => n)
                 FROM omnix_rpg_campaigns, generate_series(2, 50) AS n WHERE id = %s""", first)
    _change("UPDATE omnix_rpg_campaigns SET title = 'A 100%% honest thief' WHERE id = %s", ids[42])
    return ids


def test_every_campaign_is_reached_twelve_at_a_time(fifty) -> None:
    seen, after = [], ""
    while True:
        answer = _campaigns(after=after)
        assert answer["total"] == 50 and len(answer["cards"]) <= 12
        seen += _ids(answer)
        after = answer["next"]
        if not after:
            break
    assert seen == fifty
    with pytest.raises(ValueError):
        _campaigns(after="yesterday|x")


@pytest.mark.parametrize("search", ["honest THIEF", "isaura", "salt_stair", "100%", " the  salt_stair "])
def test_campaign_43_of_50_is_found_by_title_hero_and_place(fifty, search) -> None:
    answer = _campaigns(search=search)
    assert _ids(answer) == [fifty[42]] and answer["next"] == "" and answer["total"] == 50


def test_a_sign_of_the_database_is_only_a_letter(fifty) -> None:
    assert _ids(_campaigns(search="sal_.stair")) == [] and _ids(_campaigns(search="%honest")) == []


@pytest.mark.parametrize("world", ["starter", "aurelia", "vesper"])
def test_a_campaign_is_found_by_the_place_and_the_hero_its_card_shows(launch, world) -> None:
    session_id = launch(world).session_id
    from app.apps.rpg.session.title.service import campaign_card

    card = campaign_card(session_id)
    _change("DELETE FROM omnix_rpg_campaign_cards WHERE campaign_id = %s", session_id)  # by the columns alone
    for words in (card["place"], card["hero"]["name"]):
        assert session_id in _ids(_campaigns(search=words)), words


def test_a_deleted_campaign_is_only_among_the_deleted(workspace) -> None:  # noqa: F811
    kept, gone = new_starter_game(seed=1), new_starter_game(seed=2)
    _delete(gone)
    assert (_ids(_campaigns()), _ids(_campaigns(deleted=True))) == ([kept], [gone])
    assert (_campaigns()["total"], _campaigns(deleted=True)["total"]) == (1, 1)
    assert _campaigns(deleted=True)["cards"][0]["days_left"] == 30 and _campaigns()["cards"][0]["days_left"] is None


def test_a_campaign_deleted_and_brought_back_plays_a_turn(launch) -> None:
    session_id = (player := launch("starter")).session_id
    player.turn("I look around.")
    played, before = _played(session_id), player.turn_count()
    _delete(session_id)
    assert _restore(session_id) == {"ok": True, "session_id": session_id}
    assert _played(session_id) == played
    revision, status, state, snapshot, named = _rows(
        """SELECT campaign.revision, campaign.status, (campaign.state_jsonb #>> '{runtime_state,state_revision}')::int,
                  EXISTS (SELECT 1 FROM omnix_rpg_snapshots AS kept
                           WHERE kept.campaign_id = campaign.id AND kept.revision = campaign.revision),
                  campaign.metadata ? 'last_played_at'
             FROM omnix_rpg_campaigns AS campaign WHERE id = %s""", session_id)[0]
    assert (status, state, snapshot, named) == ("active", revision, True, False)
    player.turn("I look around again.")
    assert player.turn_count() == before + 1


def test_deleted_in_two_tabs_it_has_the_same_days_left_and_the_same_last_play(workspace) -> None:  # noqa: F811
    session_id = new_starter_game()
    _played_days_ago(3, session_id)
    played = _played(session_id)
    assert _delete(session_id)["ok"]
    _played_days_ago(10, session_id)  # it was deleted ten days ago
    row = _rows("SELECT revision, updated_at FROM omnix_rpg_campaigns WHERE id = %s", session_id)
    assert _delete(session_id) == {"ok": True, "session_id": session_id, "archived": True}
    assert _rows("SELECT revision, updated_at FROM omnix_rpg_campaigns WHERE id = %s", session_id) == row
    card = _campaigns(deleted=True)["cards"][0]
    assert card["days_left"] == 20 and datetime.fromisoformat(card["last_played"]) == played
    _restore(session_id)
    assert _played(session_id) == played
    revision = _rows("SELECT revision FROM omnix_rpg_campaigns WHERE id = %s", session_id)
    assert _restore(session_id)["ok"] and _played(session_id) == played  # an active one stays as it is
    assert _rows("SELECT revision FROM omnix_rpg_campaigns WHERE id = %s", session_id) == revision


def test_one_deleted_before_the_time_was_kept_comes_back_to_its_last_turn(launch) -> None:
    session_id = (player := launch("starter")).session_id
    _delete(session_id)
    _change("UPDATE omnix_rpg_campaigns SET metadata = metadata - 'last_played_at' WHERE id = %s", session_id)
    _restore(session_id)
    assert _rows("SELECT updated_at = created_at FROM omnix_rpg_campaigns WHERE id = %s", session_id) == [(True,)]
    player.turn("I look around.")
    _delete(session_id)
    _change("UPDATE omnix_rpg_campaigns SET metadata = metadata - 'last_played_at' WHERE id = %s", session_id)
    _restore(session_id)
    assert _rows("SELECT updated_at = (SELECT max(created_at) FROM omnix_rpg_turns WHERE campaign_id = %s) "
                 "FROM omnix_rpg_campaigns WHERE id = %s", session_id, session_id) == [(True,)]


def test_the_day_before_the_end_it_can_be_brought_back_and_after_the_sweep_it_is_gone(workspace) -> None:  # noqa: F811
    from app.apps.rpg.declarations import _delete_archived_campaigns
    from app.persistence.database import default_database
    from app.persistence.tenant_scope import system_scope

    def sweep() -> None:
        with system_scope("operator.cli"), default_database().transaction() as connection:
            _delete_archived_campaigns(connection, 30, 1_000)

    session_id = new_starter_game()
    _delete(session_id)
    _played_days_ago(29.2, session_id)
    sweep()
    assert _screen()["cards"][0]["days_left"] == 1
    assert _restore(session_id)["ok"] and _ids(_campaigns()) == [session_id]
    _delete(session_id)
    _played_days_ago(30.1, session_id)
    sweep()
    assert _restore(session_id) == {"ok": False, "error": "session_not_found", "session_id": session_id}


def test_a_new_name_is_no_play(workspace) -> None:  # noqa: F811
    from app.apps.rpg.session.new_game import rename_rpg_session

    session_id = new_starter_game()
    _played_days_ago(5, session_id)
    played = _played(session_id)
    assert rename_rpg_session(session_id, "  The long way ")["ok"]
    assert _played(session_id) == played and _campaigns()["cards"][0]["title"] == "The long way"


def test_the_routes_answer_in_the_players_words(workspace) -> None:  # noqa: F811
    from fastapi import FastAPI
    from fastapi.testclient import TestClient

    from app.apps.rpg.edge.api.feature_routes.rpg_title_routes import register_rpg_title_routes
    from tests.support.routers import include_router_registrar

    app = FastAPI()
    include_router_registrar(app, register_rpg_title_routes)
    client = TestClient(app, base_url="http://127.0.0.1")
    session_id = new_starter_game()
    _delete(session_id)
    assert _ids(client.get("/api/rpg/title/campaigns", params={"deleted": True}).json()) == [session_id]
    answer = client.post(f"/api/rpg/sessions/{session_id}/restore").json()
    assert answer["ok"] and answer["card"]["id"] == session_id and answer["card"]["days_left"] is None
    gone = client.post("/api/rpg/sessions/session:never/restore")
    assert gone.status_code == 404 and gone.json()["detail"]["code"] == "session_not_found"
    assert client.get("/api/rpg/title/campaigns", params={"after": "nonsense"}).status_code == 422
