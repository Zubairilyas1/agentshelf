"""AT-G: gateway success, 429 backoff + key rotation, cache < 5 ms, CACHE_ONLY, unparsable not cached."""
import time

import httpx
import pytest
import respx

from src import gateway

GROQ_URL = "https://api.groq.com/openai/v1/chat/completions"


def _ok(content: str) -> httpx.Response:
    return httpx.Response(200, json={"choices": [{"message": {"content": content}}]})


@pytest.fixture(autouse=True)
def env(monkeypatch, tmp_path):
    monkeypatch.setenv("AGENTRANK_DB", str(tmp_path / "cache.db"))
    monkeypatch.setenv("GROQ_KEYS", "k1,k2")
    monkeypatch.setenv("CACHE_ONLY", "0")
    monkeypatch.delenv("GROQ_MODEL", raising=False)

    async def no_sleep(_s):
        return None

    monkeypatch.setattr(gateway.asyncio, "sleep", no_sleep)
    gateway._rr.clear()
    gateway.reset_stats()
    yield


@respx.mock
async def test_success_parses_json_with_fence():
    respx.post(GROQ_URL).mock(return_value=_ok('```json\n{"chosen_id": "O2"}\n```'))
    r = await gateway.chat_json("groq", "sys", "user-1")
    assert r.parsed == {"chosen_id": "O2"} and not r.cached and r.provider == "groq"


@respx.mock
async def test_429_rotates_key_then_succeeds():
    route = respx.post(GROQ_URL).mock(side_effect=[httpx.Response(429, text="rate"), _ok('{"a": 1}')])
    r = await gateway.chat_json("groq", "sys", "user-2")
    assert r.parsed == {"a": 1} and r.attempts == 2
    auths = [c.request.headers["Authorization"] for c in route.calls]
    assert auths == ["Bearer k1", "Bearer k2"]


@respx.mock
async def test_cache_hit_fast():
    route = respx.post(GROQ_URL).mock(return_value=_ok('{"x": 1}'))
    await gateway.chat_json("groq", "sys", "user-3", seed=1)
    t0 = time.perf_counter()
    r = await gateway.chat_json("groq", "sys", "user-3", seed=1)
    assert r.cached and r.parsed == {"x": 1}
    assert (time.perf_counter() - t0) * 1000 < 5
    assert route.call_count == 1 and gateway.stats()["cache_hits"] == 1


async def test_cache_only_miss_raises(monkeypatch):
    monkeypatch.setenv("CACHE_ONLY", "1")
    with pytest.raises(gateway.GatewayError, match="cache miss"):
        await gateway.chat_json("groq", "sys", "never-cached")


@respx.mock
async def test_unparsable_not_cached():
    route = respx.post(GROQ_URL).mock(return_value=_ok("not json at all"))
    r1 = await gateway.chat_json("groq", "sys", "user-4")
    r2 = await gateway.chat_json("groq", "sys", "user-4")
    assert r1.parsed is None and not r2.cached and route.call_count == 2


@respx.mock
async def test_gives_up_after_max_attempts():
    respx.post(GROQ_URL).mock(return_value=httpx.Response(503))
    with pytest.raises(gateway.GatewayError):
        await gateway.chat_json("groq", "sys", "user-5")
    assert gateway.stats()["provider_status"]["groq"].startswith("failed")
