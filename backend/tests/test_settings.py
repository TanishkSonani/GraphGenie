"""Tests for runtime settings overrides + the /api/settings endpoints.

Covers the Phase E guardrail: PATCHing ``llm_provider`` must rebuild the LLM
singleton (``get_settings.cache_clear()`` + ``reset_llm()`` together) so the
next ``get_llm()`` reflects the new provider. Secrets are never echoed.
"""
import pytest
from fastapi.testclient import TestClient

from app.config import get_settings, reset_settings_overrides
from app.llm.adapter import get_llm, reset_llm
from app.main import create_app


@pytest.fixture()
def client():
    app = create_app()
    with TestClient(app) as c:
        yield c


@pytest.fixture(autouse=True)
def _reset():
    reset_llm()
    yield
    reset_settings_overrides()
    reset_llm()


def test_get_settings_safe_view_hides_secrets(client):
    r = client.get("/api/settings")
    assert r.status_code == 200
    body = r.json()
    assert "fields" in body
    # no raw keys ever exposed; only *_set booleans
    assert "llm_api_key" not in body["fields"]
    assert "embedding_api_key" not in body["fields"]
    assert isinstance(body["llm_api_key_set"], bool)
    assert isinstance(body["embedding_api_key_set"], bool)
    assert body["runtime"]["llm_provider"] == "offline"


def test_patch_llm_provider_rebuilds_singleton(client):
    # baseline: offline adapter
    assert get_llm().provider == "offline"
    # patch to an http provider with a dummy key so HttpLLM constructs
    r = client.patch("/api/settings", json={
        "llm_provider": "openai", "llm_api_key": "sk-test-dummy"})
    assert r.status_code == 200
    body = r.json()
    assert body["runtime"]["llm_provider"] == "openai"
    assert body["llm_api_key_set"] is True
    # the key guardrail: adapter singleton was rebuilt
    assert get_llm().provider == "openai_compatible"


def test_patch_invalid_value_rejected(client):
    r = client.patch("/api/settings", json={"llm_provider": "bogus"})
    assert r.status_code == 422


def test_patch_non_secret_field_applied(client):
    r = client.patch("/api/settings", json={"llm_timeout": 90})
    assert r.status_code == 200
    assert get_settings().llm_timeout == 90


def test_update_settings_direct_round_trip():
    from app.config import update_settings
    s = update_settings({"llm_model": "custom-model"})
    assert s.llm_model == "custom-model"
    # cache was cleared and rebuilt
    assert get_settings().llm_model == "custom-model"