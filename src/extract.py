"""Collect the page text an agent sees in raw HTML, rendered DOM and accessibility output."""
from __future__ import annotations

import logging
import xml.etree.ElementTree as ET
from collections import deque
from urllib.parse import urldefrag, urljoin, urlsplit
from urllib.robotparser import RobotFileParser

import httpx
from bs4 import BeautifulSoup
from playwright.async_api import Error as PlaywrightError, async_playwright

from src.schemas import AI_CRAWLERS, Extraction, LAB_AGENT_UA, Site

logger = logging.getLogger(__name__)
MAX_PAGES = 8


def _crawler_token(ua: str) -> str:
    return next((token for token in AI_CRAWLERS if token.lower() in ua.lower()), ua)


def _same_site(url: str, site: Site) -> bool:
    parsed = urlsplit(url)
    return parsed.scheme in {"http", "https"} and parsed.netloc == urlsplit(site.base_url).netloc


def _links(html: str, base: str, site: Site) -> list[str]:
    soup = BeautifulSoup(html, "lxml")
    links: set[str] = set()
    for anchor in soup.select("a[href]"):
        url = urldefrag(urljoin(base, anchor["href"]))[0]
        if _same_site(url, site) and (urlsplit(url).path.endswith(("/", ".html", ".htm"))):
            links.add(url)
    return sorted(links)


async def site_urls(site: Site) -> list[str]:
    """Prefer a valid sitemap, then follow same-host HTML links up to eight pages."""
    home = site.base_url.rstrip("/") + "/"
    async with httpx.AsyncClient(headers={"User-Agent": LAB_AGENT_UA}, timeout=10, follow_redirects=True) as client:
        parser = RobotFileParser()
        if site.role == "competitor":
            try:
                robots = await client.get(urljoin(home, "robots.txt"))
                parser.parse(robots.text.splitlines() if robots.is_success else [])
            except httpx.HTTPError:
                parser.parse([])
        try:
            response = await client.get(urljoin(home, "sitemap.xml"))
            if response.is_success:
                root = ET.fromstring(response.text)
                listed = [node.text.strip() for node in root.iter() if node.tag.endswith("}loc") or node.tag == "loc"
                          if node.text]
                valid = sorted({url for url in listed if _same_site(url, site)})
                if valid:
                    return valid[:MAX_PAGES]
        except (httpx.HTTPError, ET.ParseError) as exc:
            logger.debug("Sitemap unavailable for %s: %s", site.id, exc)
        queue = deque([home])
        seen: set[str] = set()
        while queue and len(seen) < MAX_PAGES:
            url = queue.popleft()
            if url in seen:
                continue
            seen.add(url)
            if site.role == "competitor" and not parser.can_fetch(_crawler_token(LAB_AGENT_UA), url):
                continue
            try:
                response = await client.get(url)
                if response.is_success and "html" in response.headers.get("content-type", ""):
                    queue.extend(link for link in _links(response.text, str(response.url), site)
                                 if link not in seen and link not in queue)
            except httpx.HTTPError as exc:
                logger.debug("Page discovery failed for %s: %s", url, exc)
    return sorted(seen)


def _raw_text(html: str) -> str:
    soup = BeautifulSoup(html, "lxml")
    for tag in soup(["script", "style", "noscript", "template"]):
        tag.decompose()
    for img in soup.find_all("img"):
        if img.get("alt"):
            img.replace_with(" " + img["alt"] + " ")
    return " ".join(soup.stripped_strings)


async def extract_site(site: Site, ua: str = LAB_AGENT_UA) -> list[Extraction]:
    urls = await site_urls(site)
    output: list[Extraction] = []
    async with httpx.AsyncClient(headers={"User-Agent": ua}, timeout=10, follow_redirects=True) as client:
        if site.role == "competitor":
            parser = RobotFileParser()
            try:
                robots = await client.get(site.base_url.rstrip("/") + "/robots.txt")
                parser.parse(robots.text.splitlines() if robots.is_success else [])
                urls = [url for url in urls if parser.can_fetch(_crawler_token(ua), url)]
            except httpx.HTTPError as exc:
                logger.warning("robots check failed for competitor %s: %s", site.id, exc)
                return []
        for url in urls:
            try:
                response = await client.get(url)
                if response.is_success and "html" in response.headers.get("content-type", ""):
                    output.append(Extraction(site_id=site.id, url=url, mode="raw", text=_raw_text(response.text),
                                             html=response.text))
            except httpx.HTTPError as exc:
                logger.warning("Raw extraction failed for %s: %s", url, exc)
    if not output:
        return output
    try:
        async with async_playwright() as playwright:
            browser = await playwright.chromium.launch(headless=True)
            context = await browser.new_context(user_agent=ua)
            try:
                for raw in [item for item in output if item.mode == "raw"]:
                    page = await context.new_page()
                    try:
                        await page.goto(raw.url, wait_until="networkidle", timeout=10000)
                        output.append(Extraction(site_id=site.id, url=raw.url, mode="rendered",
                                                 text=await page.locator("body").inner_text()))
                        output.append(Extraction(site_id=site.id, url=raw.url, mode="a11y",
                                                 text=await page.locator("body").aria_snapshot()))
                    except PlaywrightError as exc:
                        logger.warning("Browser extraction failed for %s: %s", raw.url, exc)
                    finally:
                        await page.close()
            finally:
                await context.close()
                await browser.close()
    except PlaywrightError as exc:
        logger.warning("Chromium unavailable for %s: %s", site.id, exc)
    return output
