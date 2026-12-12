"""Robots/sitemap checks and a repeatable BM25 search index for Lab mode."""
from __future__ import annotations

import logging
import re
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from urllib.parse import urljoin, urlsplit
from urllib.robotparser import RobotFileParser

import httpx
from rank_bm25 import BM25Okapi

from src import gateway
from src.extract import site_urls
from src.schemas import (AI_CRAWLERS, BROWSER_UA, CrawlAccess, Extraction, SearchHit, SearchQueryResult,
                         SearchStageResult, Site, Task)
from src.stats import rate

logger = logging.getLogger(__name__)
TOKEN = re.compile(r"[a-z0-9]+", re.IGNORECASE)


def _tokens(text: str) -> list[str]:
    return TOKEN.findall(text.lower())


async def crawl_access(site: Site) -> CrawlAccess:
    base = site.base_url.rstrip("/") + "/"
    robots_url = urljoin(base, "robots.txt")
    sitemap_url = urljoin(base, "sitemap.xml")
    async with httpx.AsyncClient(headers={"User-Agent": BROWSER_UA}, timeout=10) as client:
        try:
            robots_response = await client.get(robots_url)
            robots_present = robots_response.is_success
            parser = RobotFileParser()
            parser.parse(robots_response.text.splitlines() if robots_present else [])
        except httpx.HTTPError as exc:
            logger.warning("robots check failed for %s: %s", site.id, exc)
            robots_present = False
            parser = RobotFileParser()
            parser.parse([])
        try:
            sitemap_response = await client.get(sitemap_url)
            sitemap_present = sitemap_response.is_success
            root = ET.fromstring(sitemap_response.text) if sitemap_present else None
        except (httpx.HTTPError, ET.ParseError) as exc:
            logger.debug("sitemap check failed for %s: %s", site.id, exc)
            sitemap_present = locals().get("sitemap_present", False)
            root = None
    urls: list[str] = []
    fresh = False
    if root is not None and root.tag.endswith("urlset"):
        for item in root:
            loc = next((node.text for node in item if node.tag.endswith("loc")), None)
            if loc and urlsplit(loc).netloc == urlsplit(base).netloc:
                urls.append(loc)
            lastmod = next((node.text for node in item if node.tag.endswith("lastmod")), None)
            if lastmod:
                try:
                    changed = datetime.fromisoformat(lastmod.replace("Z", "+00:00"))
                    if changed.tzinfo is None:
                        changed = changed.replace(tzinfo=timezone.utc)
                    fresh |= 0 <= (datetime.now(timezone.utc) - changed).days <= 90
                except ValueError:
                    pass
    try:
        paths = [urlsplit(url).path or "/" for url in await site_urls(site)]
    except httpx.HTTPError:
        paths = ["/"]
    allowed = {crawler: parser.can_fetch(crawler, base) for crawler in AI_CRAWLERS}
    blocked = {crawler: sorted(path for path in paths if not parser.can_fetch(crawler, urljoin(base, path)))
               for crawler in AI_CRAWLERS}
    return CrawlAccess(site_id=site.id, robots_present=robots_present, allowed_home=allowed,
                       blocked_paths=blocked, sitemap_present=sitemap_present,
                       sitemap_valid=bool(urls), sitemap_url_count=len(urls), sitemap_fresh=fresh)


def _query_text(item: object) -> str:
    """A query may come back as a plain string or as an object such as {"query": "..."} (issue #21)."""
    if isinstance(item, str):
        return item.strip()
    if isinstance(item, dict):
        for key in ("query", "text", "q", "search"):
            value = item.get(key)
            if isinstance(value, str) and value.strip():
                return value.strip()
    return ""


async def derive_queries(tasks: list[Task]) -> dict[str, list[str]]:
    """Ask the shared gateway for two neutral queries; use task wording if no model is available."""
    queries: dict[str, list[str]] = {}
    slots = gateway.available_slots()
    for task in tasks:
        category = {"clinic": "dentist", "ecommerce": "product", "saas": "software"}[task.template]
        fallback = [" ".join([task.need.replace("_", " "), category] + task.constraints).strip(),
                    " ".join([category] + task.constraints).strip()]
        if slots:
            try:
                response = await gateway.chat_json(
                    slots[0], "Return JSON with queries: two neutral, short web searches. No business names.",
                    f"Persona: {task.persona}\nNeed: {task.need}\nConstraints: {', '.join(task.constraints)}",
                    temperature=0, max_tokens=100, seed=42)
                parsed = response.parsed or {}
                proposed = parsed.get("queries", [])
                if isinstance(proposed, list):
                    clean = [q for q in (_query_text(item) for item in proposed) if q][:2]
                    if len(clean) == 2:
                        queries[task.id] = clean
                        continue
            except gateway.GatewayError as exc:
                logger.warning("Query derivation unavailable for %s: %s", task.id, exc)
        queries[task.id] = fallback
    return queries


class LabIndex:
    """Private, deterministic in-memory index. SearchHit is the output contract."""

    def __init__(self, documents: list[tuple[Site, Extraction]]) -> None:
        self.documents = sorted(documents, key=lambda item: (item[0].id, item[1].url))
        self.corpus = [_tokens(extraction.text) or [""] for _, extraction in self.documents]
        self.bm25 = BM25Okapi(self.corpus) if self.corpus else None

    def search(self, query: str, k: int = 3) -> list[SearchHit]:
        if self.bm25 is None:
            return []
        scores = self.bm25.get_scores(_tokens(query))
        order = sorted(range(len(scores)), key=lambda i: (-float(scores[i]), self.documents[i][0].id,
                                                         self.documents[i][1].url))[:k]
        hits = []
        for rank, i in enumerate(order, 1):
            site, extraction = self.documents[i]
            text = extraction.text
            hits.append(SearchHit(rank=rank, url=extraction.url, site_id=site.id,
                                  title=site.name, snippet=text[:180], score=float(scores[i])))
        return hits


def build_lab_index(sites: list[Site], pages: dict[str, list[Extraction]], crawl: list[CrawlAccess],
                    crawler: str = "GPTBot") -> LabIndex:
    access = {item.site_id: item for item in crawl}
    documents: list[tuple[Site, Extraction]] = []
    for site in sites:
        rules = access.get(site.id)
        if rules is None:
            continue
        for page in pages.get(site.id, []):
            if page.mode != "raw":
                continue
            path = urlsplit(page.url).path or "/"
            if path == "/" and not rules.allowed_home.get(crawler, True):
                continue
            if path in rules.blocked_paths.get(crawler, []):
                continue
            documents.append((site, page))
    return LabIndex(documents)


async def run_search(sites: list[Site], tasks: list[Task], pages: dict[str, list[Extraction]],
                     k: int = 3) -> SearchStageResult:
    crawl = [await crawl_access(site) for site in sites]
    index = build_lab_index(sites, pages, crawl)
    task_queries = await derive_queries(tasks)
    results: list[SearchQueryResult] = []
    per_task: dict[str, bool] = {}
    ranks: list[int] = []
    customer = next(site for site in sites if site.role == "customer")
    for task in tasks:
        best: int | None = None
        for query in task_queries[task.id]:
            hits = index.search(query, k)
            results.append(SearchQueryResult(task_id=task.id, query=query, locale=task.locale, hits=hits))
            customer_ranks = [hit.rank for hit in hits if hit.site_id == customer.id]
            if customer_ranks:
                best = min([best] + customer_ranks) if best is not None else min(customer_ranks)
        per_task[task.id] = best is not None
        if best is not None:
            ranks.append(best)
    return SearchStageResult(site_id=customer.id, k=k, found=rate(len(ranks), len(tasks)),
                             mean_rank=sum(ranks) / len(ranks) if ranks else None,
                             per_task_found=per_task, queries=results, crawl=crawl)
