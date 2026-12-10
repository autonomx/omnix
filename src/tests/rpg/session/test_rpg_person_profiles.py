"""People's profiles written once for the world, kept outside the campaign document (real-people.md, 1; roadmap §7
Q-131, migration 0221)."""

from __future__ import annotations

import os
import uuid

import pytest

requires_postgres = pytest.mark.skipif(
    not os.environ.get("OMNIX_TEST_DATABASE_URL"),
    reason="OMNIX_TEST_DATABASE_URL is required for PostgreSQL integration tests",
)

PROFILE = {"bio": "Came up from the Sumps after the flood.",
           "temperament": {"warmth": 4, "caution": 4, "greed": 4, "candour": 3, "temper": 2}}


@pytest.fixture
def profiles_store():
    from app.apps.rpg.session.persistence.feature_repositories import RPG_REPOSITORY_SPECS
    from app.persistence.config import DatabaseSettings
    from app.persistence.database import PostgresDatabase
    from app.persistence.identity_service import ensure_local_identity
    from app.persistence.repository_registry import register_repository_specs
    from app.persistence.unit_of_work import unit_of_work
    from app.runtime.tenant_context import pop_tenant, push_tenant

    register_repository_specs(RPG_REPOSITORY_SPECS)
    database = PostgresDatabase(DatabaseSettings(url=os.environ["OMNIX_TEST_DATABASE_URL"], pool_min=1, pool_max=2))
    context = ensure_local_identity(database)
    token = push_tenant(context)
    world_id = f"world:people-test:{uuid.uuid4().hex[:8]}"
    with unit_of_work(database) as work:
        work.connection.execute("INSERT INTO omnix_rpg_worlds (workspace_id, id, title) VALUES (%s, %s, %s)",
                                (context.workspace_id, world_id, "People test"))
        work.commit()
    try:
        yield database, context, world_id
    finally:
        with unit_of_work(database) as work:
            work.connection.execute("DELETE FROM omnix_rpg_worlds WHERE workspace_id = %s AND id = %s",
                                    (context.workspace_id, world_id))
            work.commit()
        pop_tenant(token)
        database.close()


def _do(database, action):
    from app.persistence.unit_of_work import unit_of_work

    with unit_of_work(database) as work:
        result = action(work.rpg_person_profiles)
        work.commit()
    return result


def _age(database, context, world_id, column):
    """Move the world's rows' claim or last change an hour back, as if that long had passed."""
    from app.persistence.unit_of_work import unit_of_work

    with unit_of_work(database) as work:
        work.connection.execute(f"UPDATE omnix_rpg_world_person_profiles SET {column} = {column} - interval '1 hour'"
                                " WHERE workspace_id = %s AND world_id = %s", (context.workspace_id, world_id))
        work.commit()


@pytest.mark.postgres
@requires_postgres
def test_a_person_is_claimed_once_written_and_never_replaced(profiles_store):
    database, context, world_id = profiles_store

    def claim(npc="npc:pell"):
        return _do(database, lambda store: store.claim(context, world_id, npc))

    assert _do(database, lambda store: store.ready(context, world_id, ["npc:pell"])) == {}
    held = claim()
    assert held is not None
    assert claim() is None  # held by the first claim
    assert _do(database, lambda store: store.ready(context, world_id, ["npc:pell"])) == {}  # pending is not ready
    assert _do(database, lambda store: store.finish(context, world_id, "npc:pell", claim=held, profile=PROFILE,
                                                    model="default")) is True
    assert _do(database, lambda store: store.ready(context, world_id, ["npc:pell", "npc:tamsin"])) == {
        "npc:pell": PROFILE}
    assert claim() is None  # ready: never asked for again
    _age(database, context, world_id, "updated_at")
    _age(database, context, world_id, "claimed_at")
    assert claim() is None  # however long it has been


@pytest.mark.postgres
@requires_postgres
def test_a_failure_is_tried_again_when_due_and_one_with_no_model_gives_its_try_back(profiles_store):
    database, context, world_id = profiles_store

    def claim():
        return _do(database, lambda store: store.claim(context, world_id, "npc:oren"))

    def fail(held, counted=True):
        return _do(database, lambda store: store.finish(context, world_id, "npc:oren", claim=held, profile=None,
                                                        error="Timeout", counted=counted))

    held = claim()
    assert fail(held, counted=False) is True
    assert claim() is None  # a failure waits before its next try
    _age(database, context, world_id, "updated_at")
    for _ in range(3):  # the uncounted failure gave its try back: three more
        held = claim()
        assert held is not None
        assert fail(held) is True
        _age(database, context, world_id, "updated_at")
    assert claim() is None  # out of tries


@pytest.mark.postgres
@requires_postgres
def test_a_stale_claim_is_taken_again_and_the_old_one_finishes_nothing(profiles_store):
    database, context, world_id = profiles_store
    first = _do(database, lambda store: store.claim(context, world_id, "npc:tamsin"))
    _age(database, context, world_id, "claimed_at")
    second = _do(database, lambda store: store.claim(context, world_id, "npc:tamsin"))
    assert second is not None and second != first
    assert _do(database, lambda store: store.finish(context, world_id, "npc:tamsin", claim=first,
                                                    profile=PROFILE)) is False
    assert _do(database, lambda store: store.finish(context, world_id, "npc:tamsin", claim=second,
                                                    profile=PROFILE)) is True


@pytest.mark.postgres
@requires_postgres
def test_a_refused_profile_is_asked_again_once_with_its_reason(profiles_store, monkeypatch):
    from app.apps.rpg.genesis.worlds import person_profile_authoring as authoring

    database, context, world_id = profiles_store
    simulation = {"present_npc_state": {"present_npc_ids": ["npc:pell", "npc:oren"]},
                  "world_model": {"npcs": {"npc:pell": {"name": "Pell Okafor", "secrets": ["Pell sold the file."]},
                                           "npc:oren": {"name": "Oren Pike"}}}}
    document = {"manifest": {"world_id": world_id}, "simulation_state": simulation}
    asked: list[dict] = []
    given: list[dict] = []

    def writer(digest):
        asked.append(dict(digest))
        name = digest["person"]["name"]
        if name == "Oren Pike":  # wrong both times: it fails, and is tried again later
            return {**PROFILE, "temperament": {**PROFILE["temperament"], "temper": 9}}
        return PROFILE if "refused_because" in digest else {**PROFILE, "bio": "Pell sold the file."}

    monkeypatch.setattr(authoring, "give", lambda session_id, revision, profiles: given.append(dict(profiles)) or 0)
    report = authoring.profiles_for_present("s", document, 3, writer=writer, database=database)
    pell = [row for row in asked if row["person"]["name"] == "Pell Okafor"]
    assert [row.get("refused_because") for row in pell] == [None, "it names a secret"]
    oren = [row for row in asked if row["person"]["name"] == "Oren Pike"]
    assert [row.get("refused_because") for row in oren] == [None, "trait temper is not 1 to 5"]
    assert report["written"] == 1 and given == [{"npc:pell": PROFILE}]
    assert report["failed"] == ["npc:oren:trait temper is not 1 to 5"]


@pytest.mark.postgres
@requires_postgres
def test_a_kept_profile_this_campaign_would_refuse_is_not_offered_again(profiles_store, monkeypatch):
    from app.apps.rpg.genesis.worlds import person_profile_authoring as authoring

    database, context, world_id = profiles_store
    naming = {**PROFILE, "bio": "Everyone knows Oren sold the file."}  # this campaign's secret
    for npc, profile in (("npc:pell", PROFILE), ("npc:oren", naming)):
        held = _do(database, lambda store, npc=npc: store.claim(context, world_id, npc))
        assert _do(database, lambda store, npc=npc, held=held, profile=profile: store.finish(
            context, world_id, npc, claim=held, profile=profile)) is True
    simulation = {"present_npc_state": {"present_npc_ids": ["npc:pell", "npc:oren"]},
                  "world_model": {"npcs": {"npc:pell": {"name": "Pell Okafor"},
                                           "npc:oren": {"name": "Oren Pike", "secrets": ["Oren sold the file."]}}}}
    given: list[dict] = []
    monkeypatch.setattr(authoring, "give", lambda session_id, revision, profiles: given.append(dict(profiles)) or 0)
    authoring.profiles_for_present("s", {"manifest": {"world_id": world_id}, "simulation_state": simulation}, 3,
                                   database=database, write=False)
    assert given == [{"npc:pell": PROFILE}]


@pytest.mark.postgres
@requires_postgres
def test_a_profile_without_leanings_is_extended_once_for_the_world(profiles_store, monkeypatch):
    """party.md, State: ``profile_extension``, kept beside the profile (migration 0224): the leanings, and whether
    they're open to a romance and would want to be the only one (party.md, 10)."""
    from app.apps.rpg.genesis.worlds import person_profile_authoring as authoring
    from app.persistence.unit_of_work import unit_of_work

    database, context, world_id = profiles_store
    simulation = {"present_npc_state": {"present_npc_ids": ["npc:pell", "npc:oren"]},
                  "npc_profiles": {"npc:pell": PROFILE},  # written before leanings
                  "world_model": {"npcs": {"npc:pell": {"name": "Pell Okafor", "secrets": ["Pell sold the file."]},
                                           "npc:oren": {"name": "Oren Pike"}}}}  # no profile: nothing to extend
    document = {"manifest": {"world_id": world_id}, "simulation_state": simulation}
    asked: list[dict] = []
    given: list[dict] = []

    def writer(digest):
        asked.append(dict(digest))
        if "refused_because" in digest:
            return {"leanings": {"loyalty": "for"}, "romance": "taken", "exclusive": "very"}
        return {"leanings": "loyal", "romance": "taken"}

    monkeypatch.setattr(authoring, "give_extensions",
                        lambda session_id, revision, extensions: given.append(dict(extensions)) or 0)
    report = authoring.extensions_for_present("s", document, 3, writer=writer, database=database)
    assert [row["person"]["name"] for row in asked] == ["Pell Okafor", "Pell Okafor"]
    assert asked[1]["refused_because"] == "no leanings" and "Pell sold the file." not in str(asked[0])
    assert asked[0]["wanted"] == ["leanings", "romance", "exclusive"]
    kept = {"leanings": {"loyalty": "for"}, "romance": "taken"}  # exclusive not a plain true or false: left out
    assert report["written"] == 1 and given == [{"npc:pell": kept}]
    # Ready for the world: the next campaign takes it as it is, with no model asked.
    asked.clear()
    authoring.extensions_for_present("t", document, 3, writer=writer, database=database)
    assert asked == [] and given[-1] == {"npc:pell": kept}
    with unit_of_work(database) as work:
        assert work.rpg_person_profiles.ready(context, world_id, ["npc:pell"]) == {}  # the profile store is apart
