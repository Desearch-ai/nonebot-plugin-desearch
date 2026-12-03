import os

import httpx
import pytest
from nonebot.adapters.onebot.v11 import MessageSegment
from pydantic import SecretStr
from test_command import (
    _QUERY_COMMAND,
    _check_request,
    _command_event,
    _dispatch,
    _install_transport,
    _save_cycle,
)


@pytest.mark.live
async def test_authorized_live(app, monkeypatch):
    from nonebot_plugin_desearch import _config

    key = os.environ.get("DESEARCH_QA_API_KEY")
    if not key:
        pytest.skip("The live QA key was not injected")
    secret = _config.desearch_api_key
    if secret is None or secret.get_secret_value() != key:
        pytest.fail("NoneBot did not load the process environment key", pytrace=False)

    captures = []
    async with _command_event(app, _QUERY_COMMAND) as (ctx, event, command):
        ctx.should_pass_permission(command)
        ctx.should_pass_rule(command)
        ctx.should_finished(command)

        class RecordingTransport(httpx.AsyncHTTPTransport):
            async def handle_async_request(self, request):
                _check_request(request, key)
                response = await super().handle_async_request(request)
                if response.status_code != 200:
                    pytest.fail(
                        f"Live Search HTTP {response.status_code}", pytrace=False
                    )
                await response.aread()
                if key.encode() in response.content:
                    pytest.fail("Live response contained the credential", pytrace=False)
                data = response.json()
                assert len(data["results"]) >= 3
                lines = []
                for index, row in enumerate(data["results"][:3], 1):
                    assert row["url"].startswith(("http://", "https://"))
                    title = " ".join(row["title"].split())
                    lines.append(f"{index}. {title}\n{row['url']}")
                reply = "\n\n".join(lines)
                ctx.should_call_send(event, MessageSegment.text(reply), result=None)
                captures.append((data, reply))
                return response

        _install_transport(monkeypatch, RecordingTransport())

    assert len(captures) == 1
    _save_cycle("live", *captures[0])


@pytest.mark.live
async def test_invalid_live(app, monkeypatch):
    from nonebot_plugin_desearch import _config

    canary = os.getenv("QA_INVALID_CANARY")
    if not canary:
        pytest.skip("The invalid canary was not injected")
    monkeypatch.setattr(_config, "desearch_api_key", SecretStr(canary))
    statuses = []

    class RecordingTransport(httpx.AsyncHTTPTransport):
        async def handle_async_request(self, request):
            _check_request(request, canary)
            response = await super().handle_async_request(request)
            statuses.append(response.status_code)
            return response

    _install_transport(monkeypatch, RecordingTransport())
    await _dispatch(
        app,
        _QUERY_COMMAND,
        "Desearch rejected the API key. Check the bot's configuration.",
    )
    assert len(statuses) == 1
    assert statuses[0] in {401, 403}
    print(f"Invalid credential received HTTP {statuses[0]} and a sanitized reply")
