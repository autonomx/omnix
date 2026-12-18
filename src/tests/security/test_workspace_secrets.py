"""Each workspace's own keys on a shared server (cloud hosting plan, step 1; CH-1)."""
from __future__ import annotations

import contextlib
import logging

import pytest
from cryptography.exceptions import InvalidTag

from app.config.runtime import RuntimeConfig, deployment_profile
from app.runtime import config as runtime_config
from app.runtime.tenant_context import (
    TenantAccessDenied,
    local_tenant_context,
    pop_tenant,
    push_tenant,
    tenant_context,
)
from app.security import audit
from app.security import provider_secret_store as store
from app.security.auth.settings import AuthConfigurationError, assert_auth_startup_allowed, resolve_auth_settings
from app.security.workspace_secrets import (
    SecretKeyring,
    SecretKeyUnavailable,
    WorkspaceSecretStore,
    install_workspace_secret_store,
    key_id,
    new_secret_key,
)

KEY = bytes(range(32))
OLD_KEY = bytes(range(1, 33))


def _context(workspace_id: str, *roles: str):
    return tenant_context(
        user_id=f"user:{workspace_id}",
        workspace_id=workspace_id,
        membership_id=f"membership:{workspace_id}",
        roles=roles or ("owner", "admin", "member"),
    )


class _Result:
    def __init__(self, rows):
        self.rows = rows

    def fetchall(self):
        return self.rows


class _FakeDatabase:
    """``omnix_workspace_secrets`` in memory, answering the store's three statements."""

    def __init__(self) -> None:
        self.rows: dict[tuple[str, str], tuple[str, bytes, bytes, str | None]] = {}

    def execute(self, sql: str, params):
        statement = " ".join(sql.split())
        if statement.startswith("SELECT"):
            workspace_id, names = params
            return _Result([
                (name, *self.rows[(workspace_id, name)][:3]) for name in names if (workspace_id, name) in self.rows
            ])
        if statement.startswith("DELETE"):
            self.rows.pop(tuple(params), None)
            return _Result([])
        if statement.startswith("INSERT"):
            workspace_id, name, sealed_key_id, nonce, ciphertext, updated_by = params
            self.rows[(workspace_id, name)] = (sealed_key_id, nonce, ciphertext, updated_by)
            return _Result([])
        raise AssertionError(statement)

    @contextlib.contextmanager
    def connection(self):
        yield self

    transaction = connection


@pytest.fixture
def cloud(monkeypatch):
    """A cloud-profile process with the workspace store installed and a server key the owner set."""
    monkeypatch.setattr(runtime_config, "_process_config", None)
    monkeypatch.setenv("OMNIX_PROFILE", "cloud")
    # The installation's own keys, which no account on a shared server may use.
    monkeypatch.setenv("OPENROUTER_API_KEY", "owner-openrouter")
    monkeypatch.setenv("OMNIX_BRAVE_SEARCH_API_KEY", "owner-brave")
    monkeypatch.setenv("HF_TOKEN", "owner-hf")
    monkeypatch.setenv("OMNIX_ALPACA_API_KEY_ID", "owner-alpaca")
    monkeypatch.setattr(store, "_stored_payload_strict", lambda: pytest.fail("the OS store was read on the cloud"))
    monkeypatch.setattr(store, "_stored_payload", lambda: pytest.fail("the OS store was read on the cloud"))
    events: list[tuple[str, dict]] = []
    monkeypatch.setattr(audit, "record", lambda action, **kwargs: events.append((action, kwargs)))
    database = _FakeDatabase()
    install_workspace_secret_store(WorkspaceSecretStore(database, SecretKeyring(KEY)))
    yield database, events
    install_workspace_secret_store(None)


@contextlib.contextmanager
def _acting_as(context):
    token = push_tenant(context)
    try:
        yield
    finally:
        pop_tenant(token)


def test_a_sealed_value_opens_only_for_its_workspace_and_name() -> None:
    keyring = SecretKeyring(KEY)
    sealed = keyring.seal("sk-or-a", workspace_id="workspace:a", name="provider:openrouter")

    assert b"sk-or-a" not in sealed.ciphertext
    assert sealed.key_id == key_id(KEY)
    assert keyring.open(sealed, workspace_id="workspace:a", name="provider:openrouter") == "sk-or-a"
    with pytest.raises(InvalidTag):
        keyring.open(sealed, workspace_id="workspace:b", name="provider:openrouter")
    with pytest.raises(InvalidTag):
        keyring.open(sealed, workspace_id="workspace:a", name="provider:cerebras")
    with pytest.raises(InvalidTag):
        SecretKeyring(OLD_KEY).open(sealed, workspace_id="workspace:a", name="provider:openrouter")


def test_a_retired_key_still_opens_what_it_sealed_while_it_is_listed() -> None:
    sealed = SecretKeyring(OLD_KEY).seal("sk", workspace_id="workspace:a", name="provider:openrouter")

    rotated = SecretKeyring(KEY, (OLD_KEY,))
    assert rotated.open(sealed, workspace_id="workspace:a", name="provider:openrouter") == "sk"
    assert rotated.seal("sk", workspace_id="workspace:a", name="provider:openrouter").key_id == key_id(KEY)


def test_the_server_key_comes_from_the_environment_and_is_checked() -> None:
    current, previous = new_secret_key(), new_secret_key()
    keyring = SecretKeyring.from_environment({"OMNIX_SECRET_KEY": current, "OMNIX_SECRET_KEYS_PREVIOUS": f" {previous} ,"})
    assert len(keyring.current) == 32 and len(keyring.previous) == 1

    with pytest.raises(SecretKeyUnavailable):
        SecretKeyring.from_environment({})
    with pytest.raises(SecretKeyUnavailable):
        SecretKeyring.from_environment({"OMNIX_SECRET_KEY": "dG9vLXNob3J0"})
    with pytest.raises(SecretKeyUnavailable):
        SecretKeyring.from_environment({"OMNIX_SECRET_KEY": current, "OMNIX_SECRET_KEYS_PREVIOUS": "not base64!"})


def test_the_profile_is_local_unless_cloud_is_named() -> None:
    assert deployment_profile({}) == "local"
    assert deployment_profile({"OMNIX_PROFILE": " Cloud "}) == "cloud"
    assert RuntimeConfig.from_environment({"OMNIX_PROFILE": "cloud"}).is_cloud
    assert not RuntimeConfig.from_environment({}).is_cloud
    with pytest.raises(ValueError):
        deployment_profile({"OMNIX_PROFILE": "shared"})


def test_each_workspace_reads_only_its_own_keys(cloud) -> None:
    database, events = cloud
    with _acting_as(_context("workspace:a")):
        store.save_provider_secrets({"api_keys": {"openrouter": "sk-or-a"}})
        store.save_research_provider_secret("brave", "brave-a")
    with _acting_as(_context("workspace:b")):
        assert store.load_provider_secrets() == {"api_keys": {"openrouter": "", "cerebras": ""}}
        assert store.load_research_provider_secrets() == {"brave": "", "tavily": ""}
        assert store.research_provider_credential_source("brave") == "missing"
        store.save_provider_secrets({"api_keys": {"openrouter": "sk-or-b"}})
        assert store.load_provider_secrets()["api_keys"]["openrouter"] == "sk-or-b"
    with _acting_as(_context("workspace:a")):
        assert store.load_provider_secrets()["api_keys"] == {"openrouter": "sk-or-a", "cerebras": ""}
        assert store.load_research_provider_secrets()["brave"] == "brave-a"
        assert store.research_provider_credential_source("brave") == "workspace_store"
        assert store.research_provider_credential_editable("brave")
        store.save_provider_secrets({"api_keys": {"openrouter": ""}})
        assert store.load_provider_secrets()["api_keys"]["openrouter"] == ""

    assert set(database.rows) == {("workspace:a", "research:brave"), ("workspace:b", "provider:openrouter")}
    assert all(b"sk-or" not in row[2] for row in database.rows.values())
    assert [action for action, _ in events] == ["secret.set", "secret.set", "secret.set", "secret.delete"]
    assert all("sk-or" not in repr(details) and "brave-a" not in repr(details) for _, details in events)


def test_no_workspace_and_the_installation_itself_get_no_key(cloud, caplog) -> None:
    database, _events = cloud
    with _acting_as(_context("workspace:a")):
        store.save_provider_secrets({"api_keys": {"openrouter": "sk-or-a"}})

    with caplog.at_level(logging.WARNING):
        assert store.load_provider_secrets()["api_keys"]["openrouter"] == ""
    with _acting_as(local_tenant_context()):
        assert store.load_provider_secrets()["api_keys"]["openrouter"] == ""
        with pytest.raises(TenantAccessDenied):
            store.save_provider_secrets({"api_keys": {"openrouter": "sk-local"}})
    with pytest.raises(TenantAccessDenied):
        store.save_research_provider_secret("tavily", "tavily-x")
    assert set(database.rows) == {("workspace:a", "provider:openrouter")}


def test_only_the_workspace_owner_or_an_admin_sets_its_keys(cloud) -> None:
    with _acting_as(_context("workspace:a", "member")):
        with pytest.raises(TenantAccessDenied):
            store.save_provider_secrets({"api_keys": {"openrouter": "sk-member"}})
    with _acting_as(_context("workspace:a", "admin", "member")):
        store.save_provider_secrets({"api_keys": {"openrouter": "sk-admin"}})
    with _acting_as(_context("workspace:a", "member")):
        assert store.load_provider_secrets()["api_keys"]["openrouter"] == "sk-admin"


def test_the_installations_own_credentials_are_out_of_reach(cloud) -> None:
    with _acting_as(_context("workspace:a")):
        assert store.load_trading_provider_secrets()["alpaca_iex"]["api_key_id"] == ""
        assert set(store.trading_provider_credential_sources("alpaca_iex").values()) == {"missing"}
        assert store.load_model_hub_token() == ""
        assert store.model_hub_token_source() == "missing"
        assert store.load_alert_webhook("alert:1") is None
        assert store.load_alert_notification_secret("smtp") is None
        for refused in (
            lambda: store.save_trading_provider_secrets("alpaca_iex", {"api_key_id": "x"}),
            lambda: store.save_model_hub_token("hf_x"),
            lambda: store.save_alert_webhook("alert:1", "https://example.test/hook", "s"),
            lambda: store.save_alert_notification_secret("smtp", "pw"),
        ):
            with pytest.raises(store.CloudCredentialRefused):
                refused()
        # Clearing what cannot exist is not an error.
        store.save_model_hub_token("")
        store.save_trading_provider_secrets("alpaca_iex", {"api_key_id": ""})
        store.delete_alert_webhooks(["alert:1"])
        store.delete_alert_notification_secret("smtp")


def test_a_row_the_server_key_cannot_open_reads_as_not_set(cloud) -> None:
    database, _events = cloud
    with _acting_as(_context("workspace:a")):
        store.save_provider_secrets({"api_keys": {"openrouter": "sk-or-a"}})
    # The row moved into another workspace does not open there.
    database.rows[("workspace:b", "provider:openrouter")] = database.rows[("workspace:a", "provider:openrouter")]
    with _acting_as(_context("workspace:b")):
        assert store.load_provider_secrets()["api_keys"]["openrouter"] == ""
    # A server key replaced without listing the old one reads every row as not set.
    install_workspace_secret_store(WorkspaceSecretStore(database, SecretKeyring(OLD_KEY)))
    with _acting_as(_context("workspace:a")):
        assert store.load_provider_secrets()["api_keys"]["openrouter"] == ""


def test_without_the_store_a_cloud_process_gets_no_key_and_cannot_save(cloud) -> None:
    install_workspace_secret_store(None)
    with _acting_as(_context("workspace:a")):
        assert store.load_provider_secrets()["api_keys"]["openrouter"] == ""
        with pytest.raises(store.ProviderSecretStoreUnavailable):
            store.save_provider_secrets({"api_keys": {"openrouter": "sk"}})


@pytest.mark.parametrize("env", [{"OMNIX_ENV": "test"}, {"OMNIX_ENV": "development"}])
def test_a_shared_server_never_starts_without_sign_in(env) -> None:
    source = {"OMNIX_AUTH_MODE": "disabled", "OMNIX_PROFILE": "cloud", **env}
    with pytest.raises(AuthConfigurationError):
        assert_auth_startup_allowed(resolve_auth_settings(source), bind_host="127.0.0.1", env=source)
    signed_in = {"OMNIX_PROFILE": "cloud", "OMNIX_ENV": "production"}
    assert_auth_startup_allowed(resolve_auth_settings(signed_in), bind_host="0.0.0.0", env=signed_in)


def test_a_shared_server_never_signs_everyone_into_one_workspace() -> None:
    """OIDC puts every account in OMNIX_OIDC_WORKSPACE_ID; the cloud gives each account its own (review r1)."""
    source = {"OMNIX_AUTH_MODE": "oidc", "OMNIX_PROFILE": "cloud", "OMNIX_ENV": "production",
              "OMNIX_OIDC_ISSUER": "https://issuer.example", "OMNIX_OIDC_CLIENT_ID": "omnix",
              "OMNIX_OIDC_REDIRECT_URI": "https://omnix.example/api/auth/oidc/callback"}
    with pytest.raises(AuthConfigurationError, match="OMNIX_AUTH_MODE=local"):
        assert_auth_startup_allowed(resolve_auth_settings(source), bind_host="0.0.0.0", env=source)


def test_the_model_provider_takes_the_calling_workspaces_key(cloud) -> None:
    from app.providers.service import _cache_key, _provider_config
    from app.settings.access import load_secrets

    configs = {}
    for workspace, key in (("workspace:a", "sk-or-a"), ("workspace:b", "sk-or-b")):
        with _acting_as(_context(workspace)):
            store.save_provider_secrets({"api_keys": {"openrouter": key}})
            configs[workspace] = _provider_config("openrouter", {"openrouter": {}}, load_secrets())[1]
    assert configs["workspace:a"].api_key == "sk-or-a"
    assert configs["workspace:b"].api_key == "sk-or-b"
    assert _cache_key("openrouter", configs["workspace:a"]) != _cache_key("openrouter", configs["workspace:b"])
    # Outside any workspace the server's OPENROUTER_API_KEY is not a fallback.
    assert _provider_config("openrouter", {"openrouter": {}}, load_secrets())[1].api_key == ""
