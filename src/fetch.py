"""Two-user-agent HTTP probes, cloaking signal and JavaScript text dependency."""
from __future__ import annotations

import hashlib
import logging
import re
import time
from difflib import SequenceMatcher

import httpx
from bs4 import BeautifulSoup

from src.schemas import (BROWSER_UA, LAB_AGENT_UA, Extraction, FetchProbe, FetchStageResult, Site)
from src.stats import rate

logger = logging.getLogger(__name__)
CHALLENGE = re.compile(r"captcha|verify you are human|access denied|sign in to continue|log in to continue", re.I)
WORD = re.compile(r"[a-z0-9]+", re.I)


def _visible_text(html: str) -> str:
    soup = BeautifulSoup(html, "lxml")
    for tag in soup(["script", "style", "noscript", "template"]):
        tag.decompose()
    return " ".join(soup.stripped_strings)


async def _probe(client: httpx.AsyncClient, site: Site, url: str, label: str) -> tuple[FetchProbe, str]:
    started = time.perf_counter()
    ua = BROWSER_UA if label == "browser" else LAB_AGENT_UA
    try:
        async with client.stream("GET", url, headers={"User-Agent": ua}, follow_redirects=True) as response:
            ttfb = int((time.perf_counter() - started) * 1000)
            raw = await response.aread()
            html = raw.decode(response.encoding or "utf-8", errors="replace")
            text = _visible_text(html)
            elapsed = int((time.perf_counter() - started) * 1000)
            return FetchProbe(site_id=site.id, url=url, ua_label=label, status=response.status_code,
                              redirects=len(response.history), ttfb_ms=ttfb, total_ms=elapsed,
                              challenge=bool(CHALLENGE.search(text)), text_len=len(text),
                              content_hash=hashlib.sha256(text.encode("utf-8")).hexdigest()), text
    except httpx.HTTPError as exc:
        elapsed = int((time.perf_counter() - started) * 1000)
        logger.warning("Fetch probe failed for %s: %s", url, exc)
        return FetchProbe(site_id=site.id, url=url, ua_label=label, status=0, total_ms=elapsed, error=str(exc)), ""


def _dependency(raw: str, rendered: str) -> float:
    visible = set(WORD.findall(rendered.lower()))
    if not visible:
        return 0.0
    original = set(WORD.findall(raw.lower()))
    return 1 - len(visible & original) / len(visible)


async def run_fetch(sites: list[Site], urls: dict[str, list[str]],
                    rendered: dict[str, list[Extraction]]) -> FetchStageResult:
    customer = next(site for site in sites if site.role == "customer")
    probes: list[FetchProbe] = []
    diffs: list[str] = []
    dependency: dict[str, float] = {}
    customer_success = 0
    customer_total = 0
    rendered_text = {item.url: item.text for group in rendered.values() for item in group if item.mode == "rendered"}
    async with httpx.AsyncClient(timeout=10) as client:
        for site in sites:
            for url in sorted(set(urls.get(site.id, []))):
                browser_probe, browser_text = await _probe(client, site, url, "browser")
                agent_probe, agent_text = await _probe(client, site, url, "agent")
                probes.extend([browser_probe, agent_probe])
                if (browser_probe.status != agent_probe.status or
                        (browser_text or agent_text) and
                        SequenceMatcher(None, browser_text.lower(), agent_text.lower()).ratio() < 0.8):
                    diffs.append(url)
                if url in rendered_text:
                    dependency[url] = _dependency(agent_text, rendered_text[url])
                if site.id == customer.id:
                    customer_total += 1
                    customer_success += int(200 <= agent_probe.status < 300 and
                                            not agent_probe.challenge and agent_probe.total_ms < 10000)
    return FetchStageResult(site_id=customer.id, fetch=rate(customer_success, customer_total),
                            probes=probes, ua_diff_urls=sorted(diffs), js_dependency=dependency)
