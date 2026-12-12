from __future__ import annotations

import httpx
import pytest
import respx

from src import search
from src.schemas import AI_CRAWLERS, CrawlAccess, Extraction, Site, Task


@pytest.mark.asyncio
async def test_robots_for_all_ai_crawlers(monkeypatch: pytest.MonkeyPatch) -> None:
    site = Site(id="customer", role="customer", name="Lab", base_url="http://127.0.0.1:8801")

    async def urls(_: Site) -> list[str]:
        return ["http://127.0.0.1:8801/", "http://127.0.0.1:8801/services.html"]

    monkeypatch.setattr(search, "site_urls", urls)
    robots = "User-agent: GPTBot\nDisallow: /services.html\n\nUser-agent: *\nAllow: /\n"
    with respx.mock:
        respx.get("http://127.0.0.1:8801/robots.txt").mock(return_value=httpx.Response(200, text=robots))
        respx.get("http://127.0.0.1:8801/sitemap.xml").mock(return_value=httpx.Response(404))
        result = await search.crawl_access(site)
    assert set(result.allowed_home) == set(AI_CRAWLERS)
    assert result.blocked_paths["GPTBot"] == ["/services.html"]
    assert all(result.allowed_home.values())
    assert not result.sitemap_present


@pytest.mark.asyncio
async def test_bm25_ranking_and_found_rate_are_repeatable(monkeypatch: pytest.MonkeyPatch) -> None:
    sites = [Site(id="customer", role="customer", name="Lab", base_url="http://127.0.0.1:8801"),
             Site(id="comp-a", role="competitor", name="A", base_url="http://127.0.0.1:8803"),
             Site(id="comp-b", role="competitor", name="B", base_url="http://127.0.0.1:8804")]
    pages = {site.id: [Extraction(site_id=site.id, url=site.base_url + "/", mode="raw", text=text)]
             for site, text in zip(sites, ["Saturday dentist Lahore parking", "whitening dental Lahore",
                                           "emergency dental Lahore"], strict=True)}
    crawl = [CrawlAccess(site_id=site.id, robots_present=False,
                         allowed_home={"GPTBot": True}, blocked_paths={"GPTBot": []},
                         sitemap_present=False, sitemap_valid=False) for site in sites]

    async def access(site: Site) -> CrawlAccess:
        return next(item for item in crawl if item.site_id == site.id)

    async def queries(_: list[Task]) -> dict[str, list[str]]:
        return {"T01": ["Saturday parking"], "T02": ["whitening"]}

    monkeypatch.setattr(search, "crawl_access", access)
    monkeypatch.setattr(search, "derive_queries", queries)
    tasks = [Task(id="T01", template="clinic", persona="p", need="saturday_visit", constraints=["x"]),
             Task(id="T02", template="clinic", persona="p", need="cosmetic", constraints=["x"])]
    first = await search.run_search(sites, tasks, pages, k=1)
    second = await search.run_search(sites, tasks, pages, k=1)
    assert first.per_task_found == {"T01": True, "T02": False}
    assert first.found.numerator == 1 and first.found.denominator == 2
    assert [q.hits[0].site_id for q in first.queries] == [q.hits[0].site_id for q in second.queries]
    crawl[0].blocked_paths["GPTBot"] = ["/"]
    blocked = search.build_lab_index(sites, pages, crawl)
    assert all(hit.site_id != "customer" for hit in blocked.search("Saturday parking", 3))


async def test_derive_queries_accepts_object_items(monkeypatch: pytest.MonkeyPatch) -> None:
    """Issue #21: models sometimes return [{"query": ...}] instead of plain strings."""
    from src.schemas import LLMResponse

    async def fake_chat_json(slot, system, user, **kwargs):  # noqa: ANN001, ANN003
        items = [{"query": "dentist open saturday Lahore", "intent": "x"}, {"text": "dental clinic Lahore weekend"}]
        return LLMResponse(text="{}", parsed={"queries": items}, provider="groq", model_id="test")

    monkeypatch.setattr(search.gateway, "available_slots", lambda: ["groq"])
    monkeypatch.setattr(search.gateway, "chat_json", fake_chat_json)
    task = Task(id="T01", template="clinic", persona="p", need="saturday_visit", constraints=["Lahore"])
    out = await search.derive_queries([task])
    assert out["T01"] == ["dentist open saturday Lahore", "dental clinic Lahore weekend"]


async def test_derive_queries_mixed_and_unusable_items(monkeypatch: pytest.MonkeyPatch) -> None:
    from src.schemas import LLMResponse

    async def fake_chat_json(slot, system, user, **kwargs):  # noqa: ANN001, ANN003
        return LLMResponse(text="{}", parsed={"queries": [{"score": 1}, "kids dentist Lahore", {"query": " "}]},
                           provider="groq", model_id="test")

    monkeypatch.setattr(search.gateway, "available_slots", lambda: ["groq"])
    monkeypatch.setattr(search.gateway, "chat_json", fake_chat_json)
    task = Task(id="T05", template="clinic", persona="p", need="kids_dentist", constraints=["Lahore"])
    out = await search.derive_queries([task])
    assert out["T05"] == ["kids dentist dentist Lahore", "dentist Lahore"]   # only 1 usable -> fallback
