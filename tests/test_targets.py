"""Several NAS behind one server: SYNOLOGY_TARGETS, and the `nas` argument of every tool."""

from __future__ import annotations

import asyncio
import json

import pytest

from synology_mcp import main
from synology_mcp.client import SynologyClient, SynologyError
from synology_mcp.config import NasTarget, Settings

NAS2 = {"url": "http://192.168.1.92:5000", "username": "svc-nas2", "password": "pw2"}


def settings(monkeypatch, targets: dict | None = None, **env: str) -> Settings:
    monkeypatch.setenv("SYNOLOGY_URL", "http://192.168.1.93:5000")
    monkeypatch.setenv("SYNOLOGY_USERNAME", "svc-nas3")
    monkeypatch.setenv("SYNOLOGY_PASSWORD", "pw3")
    monkeypatch.delenv("SYNOLOGY_NAME", raising=False)
    monkeypatch.delenv("SYNOLOGY_TARGETS", raising=False)
    if targets is not None:
        monkeypatch.setenv("SYNOLOGY_TARGETS", json.dumps(targets))
    for key, value in env.items():
        monkeypatch.setenv(key, value)
    return Settings(_env_file=None)


def test_the_flat_variables_are_the_default_nas_named_nas3(monkeypatch):
    s = settings(monkeypatch)
    assert s.default_nas == "nas3"
    assert s.nas_targets() == {
        "nas3": NasTarget(
            url="http://192.168.1.93:5000", username="svc-nas3", password="pw3", auth_version="6"
        )
    }


def test_synology_name_renames_the_default_nas(monkeypatch):
    s = settings(monkeypatch, SYNOLOGY_NAME="rs819")
    assert list(s.nas_targets()) == ["rs819"]


def test_synology_targets_adds_more_nas_after_the_default(monkeypatch):
    s = settings(monkeypatch, {"nas2": NAS2})
    targets = s.nas_targets()
    assert list(targets) == ["nas3", "nas2"]
    assert targets["nas2"] == NasTarget(
        url="http://192.168.1.92:5000", username="svc-nas2", password="pw2", auth_version="6"
    )


def test_a_target_may_set_its_own_auth_version(monkeypatch):
    s = settings(monkeypatch, {"nas2": {**NAS2, "auth_version": "3"}})
    assert s.nas_targets()["nas2"].auth_version == "3"


def test_a_target_named_like_the_default_is_refused(monkeypatch):
    with pytest.raises(ValueError, match="nas3"):
        settings(monkeypatch, {"nas3": NAS2}).nas_targets()


def test_a_target_without_a_url_is_refused(monkeypatch):
    with pytest.raises(ValueError):
        settings(monkeypatch, {"nas2": {"username": "x", "password": "y"}})


def test_targets_never_show_a_password_in_their_repr(monkeypatch):
    s = settings(monkeypatch, {"nas2": NAS2})
    assert "pw2" not in repr(s.nas_targets()["nas2"])


@pytest.fixture
def logged_in(monkeypatch):
    """Clients log in without a DSM; records which URL and account each one used."""
    seen: list[tuple[str, str]] = []

    async def authenticate(self: SynologyClient) -> str:
        seen.append((self.base_url, self.username))
        return "sid"

    monkeypatch.setattr(SynologyClient, "authenticate", authenticate)
    return seen


def test_client_talks_to_the_default_nas_without_a_name(monkeypatch, logged_in):
    monkeypatch.setattr(main, "settings", settings(monkeypatch, {"nas2": NAS2}))
    client = asyncio.run(main._client())
    asyncio.run(client._client.aclose())
    assert logged_in == [("http://192.168.1.93:5000", "svc-nas3")]


def test_client_talks_to_the_named_nas(monkeypatch, logged_in):
    monkeypatch.setattr(main, "settings", settings(monkeypatch, {"nas2": NAS2}))
    client = asyncio.run(main._client("nas2"))
    asyncio.run(client._client.aclose())
    assert logged_in == [("http://192.168.1.92:5000", "svc-nas2")]


def test_client_refuses_an_unknown_nas_naming_the_known_ones(monkeypatch, logged_in):
    monkeypatch.setattr(main, "settings", settings(monkeypatch, {"nas2": NAS2}))
    with pytest.raises(SynologyError, match=r"nas9.*nas3, nas2"):
        asyncio.run(main._client("nas9"))
    assert logged_in == []


def test_every_tool_but_list_nas_takes_an_optional_nas_argument():
    tools = asyncio.run(main.mcp.list_tools())
    missing = [
        t.name for t in tools if t.name != "list_nas" and "nas" not in t.parameters["properties"]
    ]
    assert missing == []
    required = [t.name for t in tools if "nas" in t.parameters.get("required", [])]
    assert required == []


def test_list_nas_names_every_nas_and_its_url_but_no_credentials(monkeypatch):
    monkeypatch.setattr(main, "settings", settings(monkeypatch, {"nas2": NAS2}))
    listed = (
        asyncio.run(main.list_nas.fn())
        if hasattr(main.list_nas, "fn")
        else asyncio.run(main.list_nas())
    )
    assert listed == {
        "default": "nas3",
        "nas": [
            {"name": "nas3", "url": "http://192.168.1.93:5000"},
            {"name": "nas2", "url": "http://192.168.1.92:5000"},
        ],
    }
    assert "pw" not in json.dumps(listed)
