import asyncio
from urllib.parse import urlsplit

from httpx import AsyncClient, InvalidURL, RequestError, TimeoutException

_SEARCH_URL = "https://api.desearch.ai/search"
_TIMEOUT_SECONDS = 10.0
_UNAVAILABLE = "Desearch is temporarily unavailable. Try again later."


def _is_web_url(url: str) -> bool:
    if any(char.isspace() or ord(char) < 32 or char in "\\\x7f" for char in url):
        return False
    try:
        parts = urlsplit(url)
        return (
            parts.scheme in {"http", "https"}
            and bool(parts.hostname)
            and parts.username is None
            and (parts.port is None or parts.port > 0)
        )
    except ValueError:
        return False


async def search_web(query: str, api_key: str) -> str:
    try:
        async with AsyncClient(timeout=_TIMEOUT_SECONDS, trust_env=False) as client:
            response = await asyncio.wait_for(
                client.post(
                    _SEARCH_URL,
                    headers={"Authorization": api_key},
                    json={
                        "query": query,
                        "mode": "fast",
                        "count": 10,
                        "highlights": False,
                        "page_text": False,
                        "summary": False,
                    },
                ),
                timeout=_TIMEOUT_SECONDS,
            )
    except (asyncio.TimeoutError, TimeoutException):
        return "Desearch timed out. Try again."
    except (RequestError, InvalidURL, ValueError):
        return _UNAVAILABLE

    if response.status_code in {401, 403}:
        return "Desearch rejected the API key. Check the bot's configuration."
    if response.status_code == 429:
        return "Desearch rate limit reached. Try again later."
    if response.status_code == 402:
        return "Desearch API credits are unavailable. Check the account balance."
    if not response.is_success:
        return _UNAVAILABLE

    try:
        data = response.json()
    except ValueError:
        return _UNAVAILABLE
    if not isinstance(data, dict) or not isinstance(data.get("results"), list):
        return _UNAVAILABLE

    sources = []
    for result in data["results"]:
        if not isinstance(result, dict):
            continue
        title, url = result.get("title"), result.get("url")
        if not isinstance(title, str) or not isinstance(url, str):
            continue
        title = " ".join(title.split())
        if not title or not _is_web_url(url) or api_key in title or api_key in url:
            continue
        sources.append(f"{len(sources) + 1}. {title}\n{url}")
        if len(sources) == 3:
            break

    return "\n\n".join(sources) if sources else "No web sources found."
