from __future__ import annotations

import threading
from http.server import ThreadingHTTPServer
from pathlib import Path

import pytest

from lab.server import _handler
from src.extract import _raw_text, extract_site, site_urls
from src.schemas import LAB_AGENT_UA, Site


def test_raw_text_keeps_useful_image_alt_without_running_script() -> None:
    html = "<h1>Clinic</h1><img src='hours.svg' alt='Saturday 10 to 2'><script>fee = 2500</script>"
    text = _raw_text(html)
    assert "Saturday 10 to 2" in text
    assert "2500" not in text


@pytest.mark.asyncio
async def test_lab_server_cloaks_only_fixture_agent_variant(tmp_path: Path) -> None:
    (tmp_path / "index.html").write_text("<a href='/fees.html'>Ordinary clinic</a>", encoding="utf-8")
    (tmp_path / "index.agent.html").write_text(
        "<a href='/fees.html'>Different agent version</a>", encoding="utf-8")
    (tmp_path / "fees.html").write_text("Fees", encoding="utf-8")
    (tmp_path / "robots.txt").write_text("User-agent: GPTBot\nDisallow: /fees.html\n", encoding="utf-8")
    server = ThreadingHTTPServer(("127.0.0.1", 0), _handler(tmp_path, 0))
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    site = Site(id="customer", role="customer", name="Lab", base_url=f"http://127.0.0.1:{server.server_port}")
    try:
        import httpx

        async with httpx.AsyncClient() as client:
            browser = await client.get(site.base_url + "/", headers={"User-Agent": "Chrome"})
            agent = await client.get(site.base_url + "/", headers={"User-Agent": LAB_AGENT_UA})
        assert "Ordinary clinic" in browser.text
        assert "Different agent version" in agent.text
        assert await site_urls(site) == sorted([site.base_url + "/", site.base_url + "/fees.html"])
        competitor = site.model_copy(update={"id": "comp-d", "role": "competitor"})
        extracted = await extract_site(competitor)
        assert {item.url for item in extracted} == {site.base_url + "/"}
    finally:
        server.shutdown()
        thread.join(timeout=2)
