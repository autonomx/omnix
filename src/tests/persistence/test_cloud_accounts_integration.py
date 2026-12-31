"""Accounts on a hosted server (cloud profile): password resets, the operator role, deleting an account, and two
accounts kept apart through the gateway (CH-9, CH-10, plan step 5)."""
from __future__ import annotations

import base64
import dataclasses
import os
import uuid
from contextlib import contextmanager

import pytest
from fastapi.testclient import TestClient

from app.persistence.config import DatabaseSettings
from app.persistence.database import PostgresDatabase
from app.persistence.identity_service import ensure_local_identity
from app.runtime.tenant_context import pop_tenant, push_tenant
from app.security.auth import AuthService, resolve_auth_settings
from app.security.auth.service import AccountError

pytestmark = [
    pytest.mark.postgres,
    pytest.mark.xdist_group("auth-install-credential"),
    pytest.mark.skipif(
        not os.environ.get("OMNIX_TEST_DATABASE_URL"),
        reason="OMNIX_TEST_DATABASE_URL is required for PostgreSQL integration tests",
    ),
]

PASSWORD = "correct horse battery staple"


@pytest.fixture
def database():
    db = PostgresDatabase(DatabaseSettings(url=os.environ["OMNIX_TEST_DATABASE_URL"], pool_min=1, pool_max=4,
                                           application_name="omnix-cloud-account-tests"))
    ensure_local_identity(db)
    try:
        yield db
    finally:
        db.close()


@pytest.fixture
def owner_database(database):
    """The migration role, which deletes accounts: the runtime role may not remove audit events (0107)."""
    url = os.environ.get("OMNIX_MIGRATION_DATABASE_URL")
    if not url:
        yield database
        return
    db = PostgresDatabase(DatabaseSettings(url=url, pool_min=0, pool_max=2, application_name="omnix-cloud-owner-tests"))
    try:
        yield db
    finally:
        db.close()


def _service(database, **policy) -> AuthService:
    settings = resolve_auth_settings({"OMNIX_AUTH_MODE": "local"})
    accounts = dataclasses.replace(settings.accounts, **policy)
    return AuthService(dataclasses.replace(settings, accounts=accounts), database=database)


@contextmanager
def _as(context):
    """One account's request: row-level security shows the runtime role that workspace only."""
    token = push_tenant(context)
    try:
        yield
    finally:
        pop_tenant(token)


def _email() -> str:
    return f"cloud-{uuid.uuid4().hex[:12]}@example.com"


def _register(service: AuthService, email: str):
    return service.register(email=email, password=PASSWORD, display_name=None, invite=None, remember=False,
                            user_agent=None)


def _count(database, query: str, *params) -> int:
    with database.transaction() as connection:
        connection.execute("SELECT set_config('omnix.system', 'on', true)")
        return int(connection.execute(query, params).fetchone()[0])


def test_a_reset_link_sets_a_new_password_once_and_signs_out_every_device(database) -> None:
    service = _service(database)
    email = _email()
    first = _register(service, email)
    stale = service.issue_password_reset(email)
    issued = service.issue_password_reset(email.upper())

    # A second link retires the first.
    with pytest.raises(AccountError, match="reset_invalid"):
        service.reset_password(stale.token, new_password="a brand new passphrase")
    with pytest.raises(AccountError, match="password_too_short"):
        service.reset_password(issued.token, new_password="short")
    assert service.reset_password(issued.token, new_password="a brand new passphrase") == 1
    assert service.authenticate_session(first.token) is None
    assert service.login_with_password(email=email, password=PASSWORD, remember=False, user_agent=None) is None
    assert service.login_with_password(email=email, password="a brand new passphrase", remember=False,
                                       user_agent=None) is not None
    # Used once.
    with pytest.raises(AccountError, match="reset_invalid"):
        service.reset_password(issued.token, new_password="another new passphrase")
    with pytest.raises(AccountError, match="account_not_found"):
        service.issue_password_reset(_email())
    assert _count(database, "SELECT count(*) FROM omnix_audit_events WHERE action = 'auth.password.reset' "
                            "AND aggregate_id = %s", first.principal.user_id) == 1


def test_a_reset_link_works_through_the_gateway(database) -> None:
    from app.composition.gateway.main import create_gateway_app
    from app.composition.operator_cli import reset_link

    service = _service(database)
    email = _email()
    _register(service, email)
    link = reset_link(email, site="https://omnix.example/", service=service)["link"]
    assert link.startswith("https://omnix.example/login?reset=")
    token = link.split("reset=", 1)[1]
    client = TestClient(create_gateway_app(auth_service=service), base_url="http://127.0.0.1",
                        headers={"X-Omnix-Client": "test"}, follow_redirects=False, client=("192.0.2.41", 50000))
    response = client.post("/api/auth/password/reset", json={"token": token, "new_password": "a brand new passphrase"})
    assert response.status_code == 200, response.text
    again = client.post("/api/auth/password/reset", json={"token": token, "new_password": "a brand new passphrase"})
    assert again.status_code == 403 and again.json()["detail"] == "reset_invalid"


def test_the_operator_role_is_granted_and_revoked_by_the_cli(database) -> None:
    from app.composition.operator_cli import OperatorError, set_operator

    service = _service(database)
    email = _email()
    principal = _register(service, email).principal
    assert "operator" not in principal.context.roles
    granted = set_operator(email, granted=True, database=database)
    assert "operator" in granted["roles"] and granted["workspace_id"] == principal.context.workspace_id
    signed_in = service.login_with_password(email=email, password=PASSWORD, remember=False, user_agent=None)
    assert signed_in is not None and "operator" in signed_in.principal.context.roles
    revoked = set_operator(email, granted=False, database=database)
    assert "operator" not in revoked["roles"] and {"owner", "admin", "member"} <= set(revoked["roles"])
    with pytest.raises(OperatorError, match="account_not_found"):
        set_operator(_email(), granted=True, database=database)


class _Blobs:
    def __init__(self) -> None:
        self.deleted: list[str] = []

    def delete(self, key: str) -> bool:
        self.deleted.append(key)
        return True


def _checksum(label: str) -> str:
    return ("1" if label == "gone" else "2") * 64


def _seed_workspace(database, workspace_id: str, label: str) -> None:
    with database.transaction() as connection:
        connection.execute("SELECT set_config('omnix.system', 'on', true)")
        connection.execute(
            "INSERT INTO omnix_settings (workspace_id, setting_scope, setting_key, value) VALUES (%s, 'test', %s, '1')",
            (workspace_id, f"{label}-setting"),
        )
        connection.execute(
            """INSERT INTO omnix_assets (id, workspace_id, module, asset_type, mime_type, byte_size, checksum_sha256,
                                        storage_provider, storage_key)
               VALUES (%s, %s, 'voice-cloning', 'voice_profile', 'audio/wav', 4, %s, 'local', %s)""",
            (f"voice-cloning:{label}-{uuid.uuid4().hex[:6]}", workspace_id, _checksum(label), f"assets/{label}/sample.wav"),
        )
        connection.execute(
            """INSERT INTO omnix_workspace_secrets (workspace_id, name, key_id, nonce, ciphertext)
               VALUES (%s, 'provider:openrouter', 'k', %s, %s)""",
            (workspace_id, b"n" * 12, b"sealed"),
        )


def test_deleting_an_account_removes_its_workspace_rows_blobs_and_voices(
    database, owner_database, tmp_path, monkeypatch,
) -> None:
    from app.composition.operator_cli import OperatorError, remove_account
    from app.platform.voice import jobs

    from app.runtime import paths

    monkeypatch.setattr(jobs, "resources_data_root", lambda: tmp_path)
    monkeypatch.setattr(paths, "resources_data_root", lambda: tmp_path)
    cached = {}
    for label in ("gone", "kept"):
        cached[label] = tmp_path / "cache" / "blobs" / _checksum(label)[:2] / f"{_checksum(label)}.wav"
        cached[label].parent.mkdir(parents=True, exist_ok=True)
        cached[label].write_bytes(b"RIFF")
    service = _service(database)
    gone_email, kept_email = _email(), _email()
    gone = _register(service, gone_email).principal
    kept = _register(service, kept_email).principal
    gone_ws, kept_ws = gone.context.workspace_id, kept.context.workspace_id
    _seed_workspace(database, gone_ws, "gone")
    _seed_workspace(database, kept_ws, "kept")
    voices = jobs.workspace_voice_folders(gone_ws)
    for folder in voices:
        folder.mkdir(parents=True)
        (folder / "voice.wav").write_bytes(b"RIFF")
    kept_voices = jobs.workspace_voice_folders(kept_ws)[0]
    kept_voices.mkdir(parents=True)

    with pytest.raises(OperatorError, match="confirmation_does_not_match"):
        remove_account(gone_email, confirm=kept_email, database=owner_database, blob_store=_Blobs())
    blobs = _Blobs()
    if _count(database, "SELECT has_table_privilege('omnix_audit_events', 'DELETE')::int") == 0:
        with pytest.raises(OperatorError, match="migration_role_required"):
            remove_account(gone_email, confirm=gone_email, database=database, blob_store=blobs)
        assert blobs.deleted == [] and _count(
            database, "SELECT count(*) FROM omnix_users WHERE id = %s", gone.user_id) == 1
    report = remove_account(gone_email, confirm=gone_email.upper(), database=owner_database, blob_store=blobs)

    assert report["deleted_workspaces"] == [gone_ws] and report["left_workspaces"] == []
    assert blobs.deleted == ["assets/gone/sample.wav"]
    assert report["voice_folders"] == 2 and not any(folder.exists() for folder in voices)
    assert kept_voices.is_dir()
    assert report["cached_copies"] == 1 and not cached["gone"].exists() and cached["kept"].exists()
    for table in ("omnix_settings", "omnix_assets", "omnix_workspace_secrets", "omnix_workspace_memberships",
                  "omnix_audit_events"):
        assert _count(database, f"SELECT count(*) FROM {table} WHERE workspace_id = %s", gone_ws) == 0, table
    assert _count(database, "SELECT count(*) FROM omnix_workspaces WHERE id = %s", gone_ws) == 0
    assert _count(database, "SELECT count(*) FROM omnix_users WHERE id = %s", gone.user_id) == 0
    assert _count(database, "SELECT count(*) FROM omnix_settings WHERE workspace_id = %s", kept_ws) == 1
    assert _count(database, "SELECT count(*) FROM omnix_assets WHERE workspace_id = %s", kept_ws) == 1
    assert _count(database, "SELECT count(*) FROM omnix_workspace_secrets WHERE workspace_id = %s", kept_ws) == 1
    assert service.login_with_password(email=gone_email, password=PASSWORD, remember=False, user_agent=None) is None
    assert service.login_with_password(email=kept_email, password=PASSWORD, remember=False, user_agent=None)
    with pytest.raises(OperatorError, match="account_not_found"):
        remove_account(gone_email, confirm=gone_email, database=owner_database, blob_store=_Blobs())


def test_the_installation_account_is_never_deleted(database) -> None:
    from app.persistence.account_deletion import AccountDeletionRefused, delete_account

    with database.transaction() as connection:
        connection.execute("SELECT set_config('omnix.system', 'on', true)")
        user_id = connection.execute(
            "SELECT user_id FROM omnix_workspace_memberships WHERE workspace_id = 'workspace:local' LIMIT 1"
        ).fetchone()[0]
        with pytest.raises(AccountDeletionRefused, match="installation_account"):
            delete_account(connection, user_id=user_id)


def test_two_accounts_on_the_cloud_profile_never_meet(database, monkeypatch) -> None:
    """Each account sees its own key only, and never another's: no server key stands in (CH-1)."""
    from app.composition.gateway.main import create_gateway_app
    from app.providers import openrouter_api
    from app.security.workspace_secrets import (
        SecretKeyring,
        WorkspaceSecretStore,
        install_workspace_secret_store,
    )

    from app.config.cloud import CLOSED_FEATURES

    monkeypatch.setenv("OMNIX_PROFILE", "cloud")
    monkeypatch.setenv("OMNIX_FEATURES_DISABLED", ",".join(sorted(CLOSED_FEATURES)))
    monkeypatch.setenv("OPENROUTER_API_KEY", "sk-or-server-key-never-used")
    keyring = SecretKeyring.from_environment({"OMNIX_SECRET_KEY": base64.b64encode(os.urandom(32)).decode()})
    install_workspace_secret_store(WorkspaceSecretStore(database, keyring))
    checked: list[str] = []
    monkeypatch.setattr(openrouter_api, "key_status", lambda _http, key, **_: checked.append(key) or {"label": "x"})
    try:
        service = _service(database)
        app = create_gateway_app(auth_service=service)

        def account(address: str) -> TestClient:
            client = TestClient(app, base_url="http://127.0.0.1", headers={"X-Omnix-Client": "test"},
                                follow_redirects=False, client=(address, 50000))
            created = client.post("/api/auth/register", json={"email": _email(), "password": PASSWORD})
            assert created.status_code == 201, created.text
            return client

        alice, bob = account("192.0.2.51"), account("192.0.2.52")
        saved = alice.post("/api/settings/profile", json={"openrouter": {"api_key": "sk-or-alice-0001"}},
                           headers={"X-Omnix-CSRF": alice.cookies.get("omnix_csrf")})
        assert saved.status_code == 200, saved.text

        alice_key = alice.get("/api/settings/openrouter-key").json()
        bob_key = bob.get("/api/settings/openrouter-key").json()
        assert alice_key["configured"] is True and alice_key["masked"] == "***0001"
        assert bob_key["configured"] is False
        assert checked == ["sk-or-alice-0001"]
        # Neither the server's key nor Alice's reaches Bob's settings.
        bob_settings = bob.get("/api/settings/profile").text
        assert "0001" not in bob_settings and "server-key" not in bob_settings
    finally:
        install_workspace_secret_store(None)


def test_two_accounts_on_the_cloud_profile_see_none_of_each_others_things(database, monkeypatch) -> None:
    """Alice fills the apps; Bob lists each and asks for each of her ids directly, and finds nothing (section 6)."""
    from app.composition.gateway.main import create_gateway_app
    from app.config.cloud import CLOSED_FEATURES

    monkeypatch.setenv("OMNIX_PROFILE", "cloud")
    monkeypatch.setenv("OMNIX_FEATURES_DISABLED", ",".join(sorted(CLOSED_FEATURES)))
    app = create_gateway_app(auth_service=_service(database))

    def account(address: str) -> TestClient:
        client = TestClient(app, base_url="http://127.0.0.1", headers={"X-Omnix-Client": "test"},
                            follow_redirects=False, client=(address, 50000))
        created = client.post("/api/auth/register", json={"email": _email(), "password": PASSWORD})
        assert created.status_code == 201, created.text
        client.headers["X-Omnix-CSRF"] = client.cookies.get("omnix_csrf")
        return client

    def made(response) -> dict:
        assert response.status_code in (200, 201), response.text
        return response.json()

    alice, bob = account("192.0.2.61"), account("192.0.2.62")
    chat = made(alice.post("/api/chat/sessions", json={"title": "Alice's private chat"}))
    character = made(alice.post("/api/characters", json={
        "display_name": "Maya", "personality_prompt": "Be yourself.", "default_greeting": "Hey.",
    }))
    memory = made(alice.post(f"/api/memory-owners/{character['id']}/records",
                             json={"category": "fact", "content": "Alice lives in Toronto"}))
    story = made(alice.post("/api/story/projects", json={"title": "Alice's novel", "premise": "A secret premise"}))
    job = made(alice.post("/api/jobs", json={"module": "platform", "type": "platform.probe", "resource_class": "cpu",
                                             "input_payload": {"duration_ms": 1, "label": "alice"}}))

    # Bob's lists hold nothing of Alice's.
    for path in ("/api/chat/sessions", "/api/characters", "/api/story/projects", "/api/jobs", "/api/assets"):
        listed = bob.get(path)
        assert listed.status_code == 200, (path, listed.text)
        for secret in (chat["id"], character["id"], story["id"], str(job["id"]), "Alice", "Toronto"):
            assert secret not in listed.text, (path, secret)
    # Each of Alice's ids, asked for directly, is not found.
    for path in (f"/api/chat/sessions/{chat['id']}", f"/api/characters/{character['id']}",
                 f"/api/memory-owners/{character['id']}", f"/api/story/projects/{story['id']}",
                 f"/api/jobs/{job['id']}"):
        assert bob.get(path).status_code == 404, path
    assert bob.post(f"/api/memory-owners/{character['id']}/records",
                    json={"category": "fact", "content": "planted"}).status_code == 404
    assert bob.delete(f"/api/memory-owners/{character['id']}/records/{memory['id']}",
                      params={"expected_revision": memory["revision"]}).status_code == 404
    # Character ids never tell one account another's: every id is made unique, whoever chose it, so an id another
    # account holds and an id nobody holds come back alike (review r3: a suffix only when taken was itself the tell).
    def create(client, **fields):
        return client.post("/api/characters", json={"personality_prompt": "Be yourself.", "default_greeting": "Hi.",
                                                    **fields})

    bobs_maya = made(create(bob, display_name="Maya"))
    taken = made(create(bob, id=character["id"], display_name="Other"))
    free = made(create(bob, id=f"nobody-{uuid.uuid4().hex[:6]}", display_name="Free"))
    assert len({character["id"], bobs_maya["id"], taken["id"]}) == 3
    for made_id, asked in ((character["id"], "maya"), (bobs_maya["id"], "maya"), (taken["id"], character["id"]),
                           (free["id"], None)):
        stem, _, suffix = made_id.rpartition("-")
        assert len(suffix) == 8 and stem and (asked is None or stem == asked), made_id
    # Alice still has exactly her own, and asking again for her own id, in any case, is her own conflict.
    assert made(alice.get(f"/api/characters/{character['id']}"))["display_name"] == "Maya"
    assert create(alice, id=character["id"], display_name="Again").status_code == 409
    assert create(alice, id=character["id"].upper(), display_name="Again").status_code == 409


def test_the_operator_invites_the_first_account_with_nobody_signed_in(database) -> None:
    from app.composition.operator_cli import invite_link

    service = _service(database, registration="invite")
    link = invite_link(note="first", site="https://omnix.example", service=service)["link"]
    assert link.startswith("https://omnix.example/login?invite=")
    invite = link.split("invite=", 1)[1]
    with pytest.raises(AccountError, match="invite_required"):
        _register(service, _email())
    issued = service.register(email=_email(), password=PASSWORD, display_name=None, invite=invite, remember=False,
                              user_agent=None)
    assert issued.principal.context.workspace_id != "workspace:local"
    with pytest.raises(AccountError):
        service.register(email=_email(), password=PASSWORD, display_name=None, invite=invite, remember=False,
                         user_agent=None)


def test_resealing_moves_every_key_to_the_new_server_key(database) -> None:
    """After a rotation the operator reseals; the retired key can then be dropped (review r1)."""
    from app.composition.operator_cli import reseal_keys
    from app.security.workspace_secrets import SecretKeyring, WorkspaceSecretStore

    old, new = os.urandom(32), os.urandom(32)
    service = _service(database)
    contexts = [_register(service, _email()).principal.context for _ in range(2)]
    for index, context in enumerate(contexts):
        with _as(context):
            WorkspaceSecretStore(database, SecretKeyring(old)).write(context, {"provider:openrouter": f"sk-or-{index}"})

    first = reseal_keys(database=database, keyring=SecretKeyring(new, (old,)))
    # Rows other tests sealed with keys gone since are counted, not touched (ok is then False).
    assert first["resealed"] >= 2 and first["ok"] is (first["unreadable"] == 0)
    only_new = WorkspaceSecretStore(database, SecretKeyring(new))
    for index, context in enumerate(contexts):
        with _as(context):
            assert only_new.read(context, ["provider:openrouter"]) == {"provider:openrouter": f"sk-or-{index}"}
    again = reseal_keys(database=database, keyring=SecretKeyring(new, (old,)))
    assert again["resealed"] == 0 and again["unreadable"] == first["unreadable"]
