"""Live passive check of any public URL (V1 preview of FR-1.1, FR-3.1/3.2, FR-4.1, FR-5.1/5.4, FR-8).

Passive and polite by design (SRS C3, NFR-P4): honours robots.txt, identifies itself honestly (it never impersonates
AI crawlers on third-party sites), makes at most ~4 requests, never clicks, submits or buys anything (no Stage 5 on
unverified sites, FR-1.4). Search and Choose need a live search provider / competitor set and are not run here.
"""
from __future__ import annotations

import json
import re
import time
import urllib.robotparser
from typing import Literal, Optional
from urllib.parse import urljoin, urlsplit

import httpx
from bs4 import BeautifulSoup
from pydantic import BaseModel, Field

from src.schemas import AI_CRAWLERS, Finding

LIVE_UA = "Mozilla/5.0 (compatible; AgentRankLab/0.1; +https://github.com/Zubairilyas1/agentshelf)"
TIMEOUT = 15.0
Status = Literal["pass", "warn", "fail", "info"]


class LiveCheckItem(BaseModel):
    stage: Literal["search", "fetch", "read", "firewall"]
    name: str
    status: Status
    detail: str
    fix: str = ""


class LiveCheckResult(BaseModel):
    url: str
    final_url: str = ""
    checked_at: float = Field(default_factory=time.time)
    allowed_by_robots: bool = True
    robots_status: int = 0
    http_status: int = 0
    agent_blocked: bool = False
    ttfb_ms: int = 0
    total_ms: int = 0
    page_bytes: int = 0
    title: str = ""
    crawler_access: dict[str, bool] = Field(default_factory=dict)
    sitemaps: list[str] = Field(default_factory=list)
    jsonld_types: list[str] = Field(default_factory=list)
    products_in_jsonld: int = 0
    prices_in_text: int = 0
    text_words: int = 0
    rendered_words: Optional[int] = None
    js_dependency: Optional[float] = None
    findings: list[Finding] = Field(default_factory=list)
    checks: list[LiveCheckItem] = Field(default_factory=list)
    score: int = 0                       # share of pass among scored checks, 0-100 (indicative only)
    note: str = ("Passive live check: robots.txt, one page fetch, structured data and firewall scan. "
                 "Search, Choose and Act are not run on unverified third-party sites.")


def normalize_url(url: str) -> str:
    """FR-1.1: add scheme, strip fragment; reject anything that is not public http(s)."""
    url = url.strip()
    if not re.match(r"^https?://", url, re.I):
        url = "https://" + url
    parts = urlsplit(url)
    host = (parts.hostname or "").lower()
    if not host or "." not in host or host in {"localhost"} or host.startswith(("127.", "10.", "192.168.", "169.254.")) \
            or re.match(r"^172\.(1[6-9]|2\d|3[01])\.", host):
        raise ValueError("Enter a public website URL (private and local addresses are blocked).")  # NFR-S4
    return parts._replace(fragment="").geturl()


def _words(text: str) -> int:
    return len(re.findall(r"\w+", text))


def _jsonld(soup: BeautifulSoup) -> tuple[list[str], int]:
    types: list[str] = []
    products = 0

    def walk(node) -> None:
        nonlocal products
        if isinstance(node, list):
            for x in node:
                walk(x)
        elif isinstance(node, dict):
            t = node.get("@type")
            for tt in (t if isinstance(t, list) else [t] if t else []):
                types.append(str(tt))
                products += str(tt) == "Product"
            for v in node.values():
                if isinstance(v, (dict, list)):
                    walk(v)
    for tag in soup.find_all("script", attrs={"type": re.compile("ld\\+json", re.I)}):
        try:
            walk(json.loads(tag.string or tag.get_text() or "null"))
        except ValueError:
            types.append("(invalid JSON-LD)")
    return sorted(set(types)), products


async def _rendered_words(url: str) -> Optional[int]:
    try:
        from playwright.async_api import async_playwright
        async with async_playwright() as p:
            browser = await p.chromium.launch()
            try:
                page = await browser.new_page(user_agent=LIVE_UA)
                await page.goto(url, wait_until="networkidle", timeout=20000)
                return _words(await page.inner_text("body"))
            finally:
                await browser.close()
    except Exception:  # noqa: BLE001 - rendering is optional
        return None


async def live_check(url: str, render: bool = True) -> LiveCheckResult:
    url = normalize_url(url)
    res = LiveCheckResult(url=url)
    parts = urlsplit(url)
    root = f"{parts.scheme}://{parts.netloc}"
    checks = res.checks
    async with httpx.AsyncClient(timeout=TIMEOUT, follow_redirects=True, headers={"User-Agent": LIVE_UA}) as client:
        # robots.txt (FR-3.1) + sitemap (FR-3.2)
        rp = urllib.robotparser.RobotFileParser()
        try:
            r = await client.get(root + "/robots.txt")
            res.robots_status = r.status_code
            lines = r.text.splitlines() if r.status_code == 200 else []
        except httpx.HTTPError:
            lines = []
        rp.parse(lines)
        res.crawler_access = {c: rp.can_fetch(c, url) for c in AI_CRAWLERS}
        res.sitemaps = [ln.split(":", 1)[1].strip() for ln in lines if ln.lower().startswith("sitemap:")]
        res.allowed_by_robots = rp.can_fetch("AgentRankLab", url)
        blocked = [c for c, ok in res.crawler_access.items() if not ok]
        if not lines:
            res.crawler_access = {}
            checks.append(LiveCheckItem(
                stage="search", name="robots.txt readable by agents", status="fail" if res.robots_status in (401, 403) else "warn",
                detail=f"robots.txt returned HTTP {res.robots_status} to an automated agent, so its AI-crawler policy is unknown.",
                fix="Serve robots.txt to automated clients and state which AI crawlers are allowed (S-BLK)."))
        else:
          checks.append(LiveCheckItem(
            stage="search", name="AI crawlers allowed (robots.txt)",
            status="pass" if not blocked else ("fail" if len(blocked) == len(AI_CRAWLERS) else "warn"),
            detail="All major AI crawlers may fetch this page." if not blocked else f"Blocked for: {', '.join(blocked)}",
            fix="" if not blocked else "Allow the AI crawlers you want to reach you in robots.txt (S-BLK)."))
          checks.append(LiveCheckItem(
            stage="search", name="Sitemap declared", status="pass" if res.sitemaps else "warn",
            detail=f"{len(res.sitemaps)} sitemap(s) in robots.txt" if res.sitemaps else "No Sitemap: line in robots.txt",
            fix="" if res.sitemaps else "Declare sitemap.xml in robots.txt (S-IDX)."))
        if not res.allowed_by_robots:
            checks.append(LiveCheckItem(stage="fetch", name="Page fetch", status="info",
                                        detail="robots.txt disallows generic crawlers here, so the page was not fetched."))
            return _score(res)

        # Fetch (FR-4.1)
        t0 = time.perf_counter()
        try:
            async with client.stream("GET", url) as resp:
                ttfb = time.perf_counter()
                body = await resp.aread()
            res.http_status, res.final_url = resp.status_code, str(resp.url)
            res.ttfb_ms, res.total_ms = int((ttfb - t0) * 1000), int((time.perf_counter() - t0) * 1000)
            res.page_bytes = len(body)
            html = body.decode(resp.encoding or "utf-8", errors="replace")
        except httpx.HTTPError as e:
            checks.append(LiveCheckItem(stage="fetch", name="Page reachable", status="fail", detail=f"{type(e).__name__}"))
            return _score(res)
    ok = 200 <= res.http_status < 300
    res.agent_blocked = res.http_status in (401, 403, 429)
    checks.append(LiveCheckItem(
        stage="fetch", name="Agent can fetch page", status="pass" if ok else "fail",
        detail=f"HTTP {res.http_status} in {res.total_ms} ms for an honest automated agent",
        fix="" if ok else ("Bot protection refuses agent traffic, so AI agents cannot read this page at all. "
                           "Allow-list AI agents for public pages (F-WALL)." if res.agent_blocked
                           else "Agents get an error page (F-ERR).")))
    if res.agent_blocked:
        checks.append(LiveCheckItem(stage="read", name="Read / structured data", status="info",
                                    detail="Not assessed: the site refused the agent. We do not bypass bot protection."))
    challenge = bool(re.search(r"captcha|verify you are human|access denied|cf-chl", html, re.I))
    checks.append(LiveCheckItem(stage="fetch", name="No bot challenge", status="fail" if challenge else "pass",
                                detail="A CAPTCHA/challenge page was served." if challenge else "No challenge or wall detected.",
                                fix="Allow-list agent traffic for public pages (F-WALL)." if challenge else ""))
    if not ok:
        return _score(res)

    # Read (FR-5.1, FR-5.4)
    soup = BeautifulSoup(html, "lxml")
    res.title = (soup.title.string or "").strip() if soup.title else ""
    res.jsonld_types, res.products_in_jsonld = _jsonld(soup)
    for t in soup(["script", "style", "noscript"]):
        t.decompose()
    text = soup.get_text(" ", strip=True)
    res.text_words = _words(text)
    res.prices_in_text = len(re.findall(r"(?:Rs\.?|PKR|\$|USD|€|£)\s?\d[\d,]*", text, re.I))
    has_ld = bool([t for t in res.jsonld_types if not t.startswith("(")])
    checks.append(LiveCheckItem(
        stage="read", name="Structured data (JSON-LD)", status="pass" if has_ld else "fail",
        detail=f"Types: {', '.join(res.jsonld_types)}" if res.jsonld_types else "No schema.org JSON-LD found.",
        fix="" if has_ld else "Add schema.org JSON-LD so agents read facts reliably (R-SCH)."))
    checks.append(LiveCheckItem(
        stage="read", name="Products described in structured data",
        status="pass" if res.products_in_jsonld else "warn",
        detail=f"{res.products_in_jsonld} Product item(s) in JSON-LD" if res.products_in_jsonld
        else "No Product items in JSON-LD on this page.",
        fix="" if res.products_in_jsonld else "Expose each product (name, price, availability) as Product/ItemList JSON-LD."))
    checks.append(LiveCheckItem(
        stage="read", name="Prices visible in raw HTML", status="pass" if res.prices_in_text else "warn",
        detail=f"{res.prices_in_text} price mention(s) without running JavaScript" if res.prices_in_text
        else "No prices in the raw HTML text.", fix="" if res.prices_in_text else "Render prices server-side (F-JS / C-PV)."))
    if render:
        res.rendered_words = await _rendered_words(res.final_url or url)
        if res.rendered_words:
            res.js_dependency = max(0.0, 1 - res.text_words / res.rendered_words)
            hi = res.js_dependency > 0.4
            checks.append(LiveCheckItem(
                stage="read", name="Content without JavaScript", status="warn" if hi else "pass",
                detail=f"{res.js_dependency:.0%} of visible text appears only after JavaScript runs.",
                fix="Server-render key content; many agents read raw HTML (F-JS)." if hi else ""))

    # Firewall-Safe Check (FR-8)
    try:
        from src.firewall import scan_html
        res.findings = scan_html(html, res.final_url or url, "live")
    except ImportError:
        res.findings = []
    high = [f for f in res.findings if f.severity == "high"]
    checks.append(LiveCheckItem(
        stage="firewall", name="Firewall-Safe (no hidden or agent-directed text)", status="fail" if high else "pass",
        detail=f"{len(high)} high-severity finding(s)" if high else f"{len(res.findings)} low/medium finding(s), none blocking",
        fix="Remove hidden or agent-directed content (X-INJ)." if high else ""))
    return _score(res)


def _score(res: LiveCheckResult) -> LiveCheckResult:
    scored = [c for c in res.checks if c.status != "info"]
    pts = sum(1.0 if c.status == "pass" else 0.5 if c.status == "warn" else 0.0 for c in scored)
    res.score = round(100 * pts / len(scored)) if scored else 0
    return res


if __name__ == "__main__":
    import asyncio
    import sys

    r = asyncio.run(live_check(sys.argv[1] if len(sys.argv) > 1 else "https://example.com"))
    print(f"{r.url} -> score {r.score} | HTTP {r.http_status} | {r.title!r}")
    for c in r.checks:
        print(f"  [{c.status:4}] {c.stage:8} {c.name}: {c.detail}" + (f"  -> {c.fix}" if c.fix else ""))
