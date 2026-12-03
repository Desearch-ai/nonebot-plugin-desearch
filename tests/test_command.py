import json
import os
import secrets
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from pathlib import Path

import httpx
import nonebot
import pytest
from nonebot.adapters.onebot.v11 import MessageSegment, PrivateMessageEvent
from pydantic import SecretStr

_QUERY = "NoneBot 2 plugin publishing documentation"
_QUERY_COMMAND = f"/desearch {_QUERY}"
_REQUEST = {
    "query": _QUERY,
    "mode": "fast",
    "count": 10,
    "highlights": False,
    "page_text": False,
    "summary": False,
}
_REPLY_START = "Desearch is temporarily unavailable. Try again later."
_FIXTURE = {
    "results": [
        {"title": "NoneBot [CQ:at,qq=all]", "url": "https://nonebot.dev/"},
        {"title": "Invalid link", "url": "javascript:alert(1)"},
        {"title": "Invalid port", "url": "https://example.org:wrong"},
        {"title": "  Plugin   publishing\n guide ", "url": "https://nonebot.dev/docs/"},
        {"title": "Invalid host", "url": "https:///missing-host"},
        {"title": "Repository", "url": "https://github.com/nonebot/nonebot2"},
        {"title": "A fourth source", "url": "https://example.org/"},
    ]
}
_FIXTURE_REPLY = (
    "1. NoneBot [CQ:at,qq=all]\nhttps://nonebot.dev/\n\n"
    "2. Plugin publishing guide\nhttps://nonebot.dev/docs/\n\n"
    "3. Repository\nhttps://github.com/nonebot/nonebot2"
)


def _check_request(request, key):
    assert request.method == "POST"
    assert str(request.url) == "https://api.desearch.ai/search"
    if request.headers.get("Authorization") != key:
        pytest.fail("Authorization header did not carry the raw key", pytrace=False)
    assert json.loads(request.content) == _REQUEST


def _save_cycle(name, payload, reply):
    output = os.getenv("QA_OUTPUT_DIR")
    if output:
        path = Path(output) / f"{name}-cycle.json"
        path.write_text(
            json.dumps(
                {
                    "completed_at": datetime.now(timezone.utc).isoformat(),
                    "query": _QUERY,
                    "http_status": 200,
                    "response": payload,
                    "reply": reply,
                },
                ensure_ascii=False,
                indent=2,
            )
            + "\n",
            encoding="utf-8",
        )


def _install_transport(monkeypatch, transport):
    from nonebot_plugin_desearch import search

    def client(**kwargs):
        return httpx.AsyncClient(transport=transport, **kwargs)

    monkeypatch.setattr(search, "AsyncClient", client)


def _mock_response(monkeypatch, handler, key="fixture-key"):
    from nonebot_plugin_desearch import _config

    monkeypatch.setattr(_config, "desearch_api_key", SecretStr(key))
    requests = []

    def handle(request):
        _check_request(request, key)
        requests.append(request.method)
        return handler(request)

    _install_transport(monkeypatch, httpx.MockTransport(handle))
    return requests


@asynccontextmanager
async def _command_event(app, message, user_id=123456789):
    # Delayed import keeps the normal NoneBot loader responsible for registration.
    from nonebot_plugin_desearch import command

    event = PrivateMessageEvent.model_validate(
        {
            "time": 1,
            "self_id": 10000,
            "post_type": "message",
            "message_type": "private",
            "sub_type": "friend",
            "message_id": 1,
            "user_id": user_id,
            "message": message,
            "original_message": message,
            "raw_message": message,
            "font": 0,
            "sender": {"user_id": user_id},
            "to_me": True,
        }
    )
    async with app.test_matcher(command) as ctx:
        bot = ctx.create_bot(self_id="10000")
        ctx.receive_event(bot, event)
        yield ctx, event, command


async def _dispatch(
    app, message, expected=None, *, unauthorized=False, unmatched=False
):
    user_id = 987654321 if unauthorized else 123456789
    async with _command_event(app, message, user_id) as (ctx, event, command):
        if unauthorized:
            ctx.should_not_pass_permission(command)
        elif unmatched:
            ctx.should_not_pass_rule(command)
        else:
            ctx.should_pass_permission(command)
            ctx.should_pass_rule(command)
            ctx.should_call_send(event, MessageSegment.text(expected), result=None)
            ctx.should_finished(command)


def test_metadata(app):
    from nonebot_plugin_desearch.config import Config

    plugin = nonebot.get_plugin("nonebot_plugin_desearch")
    assert plugin.metadata.name == "Desearch"
    assert plugin.metadata.type == "application"
    assert plugin.metadata.config is Config
    assert plugin.metadata.supported_adapters is None
    assert plugin.metadata.homepage == (
        "https://github.com/Desearch-ai/nonebot-plugin-desearch"
    )
    assert plugin.metadata.description and plugin.metadata.usage


async def test_keyless_load_and_command(app, monkeypatch):
    from nonebot_plugin_desearch import _config

    assert _config.desearch_api_key is None
    requests = _mock_response(monkeypatch, lambda _: pytest.fail("Unexpected request"))
    monkeypatch.setattr(_config, "desearch_api_key", None)
    await _dispatch(
        app,
        _QUERY_COMMAND,
        "Desearch needs an API key. Set DESEARCH_API_KEY and restart the bot.",
    )
    assert not requests


@pytest.mark.parametrize("message", ["/desearch", "/desearch    "])
async def test_empty_query(app, monkeypatch, message):
    requests = _mock_response(monkeypatch, lambda _: pytest.fail("Unexpected request"))
    await _dispatch(app, message, "Enter a search query after the desearch command.")
    assert not requests


async def test_permission(app, monkeypatch):
    requests = _mock_response(monkeypatch, lambda _: pytest.fail("Unexpected request"))
    await _dispatch(app, _QUERY_COMMAND, unauthorized=True)
    assert not requests


@pytest.mark.parametrize("message", [f"desearch {_QUERY}", f"/desearch{_QUERY}"])
async def test_noncommand(app, monkeypatch, message):
    requests = _mock_response(monkeypatch, lambda _: pytest.fail("Unexpected request"))
    await _dispatch(app, message, unmatched=True)
    assert not requests


async def test_ranked_results(app, monkeypatch):
    requests = _mock_response(monkeypatch, lambda _: httpx.Response(200, json=_FIXTURE))
    await _dispatch(app, f"!desearch  {_QUERY}  ", _FIXTURE_REPLY)
    assert requests == ["POST"]
    _save_cycle("fixture", _FIXTURE, _FIXTURE_REPLY)


@pytest.mark.parametrize(
    ("status", "expected"),
    [
        (302, _REPLY_START),
        (400, _REPLY_START),
        (401, "Desearch rejected the API key. Check the bot's configuration."),
        (402, "Desearch API credits are unavailable. Check the account balance."),
        (403, "Desearch rejected the API key. Check the bot's configuration."),
        (429, "Desearch rate limit reached. Try again later."),
        (500, _REPLY_START),
        (503, _REPLY_START),
    ],
)
async def test_http_status(app, monkeypatch, status, expected):
    requests = _mock_response(
        monkeypatch, lambda _: httpx.Response(status, text="error")
    )
    await _dispatch(app, _QUERY_COMMAND, expected)
    assert requests == ["POST"]


@pytest.mark.parametrize("result", [None, {}, {"results": None}, {"results": "broken"}])
async def test_malformed_payload(app, monkeypatch, result):
    requests = _mock_response(monkeypatch, lambda _: httpx.Response(200, json=result))
    await _dispatch(app, _QUERY_COMMAND, _REPLY_START)
    assert requests == ["POST"]


async def test_invalid_json(app, monkeypatch):
    requests = _mock_response(
        monkeypatch, lambda _: httpx.Response(200, text="<html/>")
    )
    await _dispatch(app, _QUERY_COMMAND, _REPLY_START)
    assert requests == ["POST"]


@pytest.mark.parametrize(
    "rows", [[], [None, {}, {"title": " ", "url": "https://a.test/"}]]
)
async def test_no_displayable_results(app, monkeypatch, rows):
    requests = _mock_response(
        monkeypatch, lambda _: httpx.Response(200, json={"results": rows})
    )
    await _dispatch(app, _QUERY_COMMAND, "No web sources found.")
    assert requests == ["POST"]


@pytest.mark.parametrize(
    ("exception", "expected"),
    [
        (httpx.ReadTimeout, "Desearch timed out. Try again."),
        (httpx.ConnectError, _REPLY_START),
    ],
)
async def test_transport_failure(app, monkeypatch, exception, expected):
    def fail(request):
        raise exception("transport failure", request=request)

    requests = _mock_response(monkeypatch, fail)
    await _dispatch(app, _QUERY_COMMAND, expected)
    assert requests == ["POST"]


async def test_credential_canary(app, monkeypatch):
    canary = os.getenv("QA_INVALID_CANARY") or secrets.token_hex(32)
    requests = _mock_response(
        monkeypatch, lambda _: httpx.Response(401, text=canary), canary
    )
    await _dispatch(
        app,
        _QUERY_COMMAND,
        "Desearch rejected the API key. Check the bot's configuration.",
    )
    assert requests == ["POST"]

    def reflect_key(_request):
        return httpx.Response(
            200,
            json={
                "results": [
                    {"title": canary, "url": "https://example.org/"},
                    {"title": "Echoed key", "url": f"https://example.org/{canary}"},
                ]
            },
        )

    requests = _mock_response(monkeypatch, reflect_key, canary)
    await _dispatch(app, _QUERY_COMMAND, "No web sources found.")
    assert requests == ["POST"]
