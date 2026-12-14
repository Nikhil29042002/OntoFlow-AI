import asyncio
from tempfile import TemporaryDirectory
from pathlib import Path
import json
from unittest.mock import Mock
import httpx
import pytest
import desk
import knowledge as k
import workflow as w
from catalog import ROOT, SERVICES

cases = json.loads((ROOT / "golden.json").read_text())


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    monkeypatch.delenv("DESK_MODE", raising=False)
    monkeypatch.delenv("DESK_URL", raising=False)
    with TemporaryDirectory(dir=ROOT) as folder:
        monkeypatch.setenv("DESK_DB", str(Path(folder) / "test.sqlite"))
        yield


@pytest.mark.parametrize("case", cases)
def test_golden(case):
    result = asyncio.run(w.app.ainvoke({"request": case["request"]}))
    assert result["result"] == "completed", result
    assert case.items() <= result.items()
    assert result["details"]["notified"]


@pytest.mark.parametrize("service", SERVICES)
@pytest.mark.parametrize("i", [0, 3, 4])
def test_alias(service, i):
    assert k.identify("Help: " + service[i].upper() + "!") == service[0]


@pytest.mark.parametrize("service", SERVICES)
def test_route(service):
    assert k.route(service[0]) == dict(team=service[1], priority=service[2])


@pytest.mark.parametrize("service", SERVICES)
def test_guide(service):
    assert k.GUIDES[service[0]] == service[-1]


@pytest.mark.parametrize("name", k.QUERIES)
def test_sparql(name):
    assert bool(k.query(name)) == (
        name not in {"missing_owner", "missing_guide", "duplicates"}
    )


@pytest.mark.parametrize(
    "request_text",
    ["", "vpn email", "something else", "vpn" + " " * 2 + "a" * 2000, "vpnish"],
)
def test_review(request_text):
    result = asyncio.run(w.app.ainvoke({"request": request_text}))
    assert result["result"] == "needs_review"
    assert "ticket" not in result


@pytest.mark.parametrize("code,attempts", [(401, 1), (403, 1), (429, 3), (503, 3)])
def test_retry(monkeypatch, code, attempts):
    monkeypatch.setenv("DESK_MODE", "remote")
    monkeypatch.setenv("DESK_URL", "https://example.invalid")
    monkeypatch.setattr(desk.time, "sleep", lambda _: None)
    mock = Mock(
        side_effect=httpx.HTTPStatusError(
            "fail", request=None, response=httpx.Response(code)
        )
    )
    monkeypatch.setattr(desk, "remote", mock)
    with pytest.raises(httpx.HTTPStatusError):
        desk.execute("create", {})
    assert mock.call_count == attempts


def test_oauth(monkeypatch):
    monkeypatch.setenv("DESK_MODE", "remote")
    for key, value in dict(
        DESK_URL="https://desk.invalid",
        TOKEN_URL="https://auth.invalid",
        CLIENT_ID="id",
        CLIENT_SECRET="secret",
    ).items():
        monkeypatch.setenv(key, value)
    client = Mock()
    factory = Mock()
    factory.return_value.__enter__ = Mock(return_value=client)
    factory.return_value.__exit__ = Mock(return_value=False)
    monkeypatch.setattr(desk, "OAuth2Client", factory)
    desk.execute("notify", {"ticket": "t"})
    client.fetch_token.assert_called_once_with(
        "https://auth.invalid", grant_type="client_credentials"
    )
    assert client.post.call_args.kwargs["headers"]["Idempotency-Key"] == "t-notify"


def test_partial_failure(monkeypatch):
    monkeypatch.setattr(
        desk,
        "execute",
        Mock(side_effect=[dict(ticket="t", ok=True), RuntimeError("private")]),
    )
    result = asyncio.run(w.app.ainvoke(dict(request="vpn", ticket="t")))
    assert result["failed_step"] == "dispatch"
    assert "private" not in str(result)
    assert desk.execute.call_count == 2


def test_size():
    assert len(k.GRAPH) >= 100 and len(cases) == 100
    assert len(asyncio.run(desk.server.list_tools())) == 5
