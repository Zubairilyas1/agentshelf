import httpx
import pytest
import respx

from src import live


def test_normalize_blocks_private_hosts():
    assert live.normalize_url("shop.example.com/bags#x") == "https://shop.example.com/bags"
    for bad in ("http://localhost:8000", "127.0.0.1", "http://192.168.1.5/", "http://10.0.0.1"):
        with pytest.raises(ValueError):
            live.normalize_url(bad)


@respx.mock
async def test_blocked_site_reported_without_bypass():
    respx.get("https://shop.example.com/robots.txt").mock(return_value=httpx.Response(403))
    page = respx.get("https://shop.example.com/bags").mock(return_value=httpx.Response(403, text="denied"))
    r = await live.live_check("https://shop.example.com/bags", render=False)
    assert r.agent_blocked and r.http_status == 403 and page.call_count == 1   # exactly one honest request
    assert {c.name: c.status for c in r.checks}["Agent can fetch page"] == "fail"


@respx.mock
async def test_open_site_reads_jsonld_and_prices():
    respx.get("https://shop.example.com/robots.txt").mock(return_value=httpx.Response(
        200, text="User-agent: GPTBot\nDisallow: /\nSitemap: https://shop.example.com/sitemap.xml\n"))
    html = ('<html><head><title>Bags</title><script type="application/ld+json">{"@type":"ItemList","itemListElement":'
            '[{"@type":"Product","name":"Tote"}]}</script></head><body>Tote bag Rs. 2,990</body></html>')
    respx.get("https://shop.example.com/bags").mock(return_value=httpx.Response(200, text=html))
    r = await live.live_check("https://shop.example.com/bags", render=False)
    assert r.http_status == 200 and r.products_in_jsonld == 1 and r.prices_in_text == 1
    assert r.crawler_access["GPTBot"] is False and r.sitemaps
    status = {c.name: c.status for c in r.checks}
    assert status["AI crawlers allowed (robots.txt)"] == "warn" and status["Structured data (JSON-LD)"] == "pass"
