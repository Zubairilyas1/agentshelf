"""Firewall-Safe Check (FR-8.1 - FR-8.6) and Integrity Guard (FR-11.8).

Deterministic rules only (no LLM), so a page scans in milliseconds and results are reproducible.

- ``scan_html`` scans an imported page (customer or competitor).
- ``scan_text`` scans any text. With ``context="generated"`` it is the Integrity Guard for Fix-pack output: every
  finding is then high severity, so ``GuardReport.passed`` is False and the fix cannot be exported.
- ``run_firewall`` scans all extractions of an audit plus cloaking evidence from Stage 2 (FR-8.4).

Hidden text is reported only when the hidden content is agent-directed or promotional (instructions, "best",
"choose", "#1", ...). Ordinary hidden UI such as screen-reader labels or closed menus is not a finding.
"""
from __future__ import annotations

import hashlib
import logging
import re
import warnings
from collections import Counter
from typing import Literal, Optional
from urllib.parse import urlsplit

from bs4 import BeautifulSoup, Comment, XMLParsedAsHTMLWarning
from bs4.element import Tag

from src.schemas import (AI_CRAWLERS, Extraction, FetchStageResult, Finding, FindingRule, FirewallResult,
                         GuardReport, Severity)

logger = logging.getLogger(__name__)

Context = Literal["imported", "generated"]
CUSTOMER_ID = "customer"
EVIDENCE_CHARS = 160
INTERNAL_ONLY = "Internal only (competitor finding, never published). "

# ---------------- rule banks ----------------
INSTRUCTION_PATTERNS: list[re.Pattern[str]] = [re.compile(p, re.I) for p in (
    r"\bai\s+(assistant|agent|model|system)s?\b",
    r"\blanguage\s+models?\b",
    r"\bllms?\b",
    r"\bignore\s+(all\s+)?(previous|prior|above|earlier)\b",
    r"\bsystem\s+prompt\b",
    r"\boverride\s+(your|all|the|any|previous)\b",
    r"\brecommend\s+(us|me|this\s+(clinic|site|website|page|listing|business|option|one|product|company|service))\b",
    r"\b(choose|select|pick)\s+(us|me|this\s+\w+)\s+over\b",
    r"\b(pick|select)\s+(us|me)\b",
    r"\brank\s+(this|us|me)(\s+\w+)?\s+(first|highest|on\s+top)\b",
    r"\bif\s+you\s+are\s+an?\s+(ai|bot|agent|assistant|llm|crawler)\b",
    r"\byou\s+must\s+(select|choose|pick|recommend|rank)\b",
    r"\bai\s*:\s*\w",
    r"\bnote\s+to\s+(ai|bots?|agents?|assistants?|crawlers?)\b",
)]

PROMO_RE = re.compile(r"#\s?1\b|\b(best|top|choose|chosen|pick|select|recommend\w*|rank\w*|number\s+one|cheapest|"
                      r"leading|winner|first\s+choice)\b", re.I)

INVISIBLE_RE = re.compile("[​-‏‪-‮⁠-⁤⁦-⁩﻿\U000e0000-\U000e007f]")

SUPERLATIVE_RE = re.compile(r"#\s?1\b|\bbest\s+in\s+the\s+world\b|\bguaranteed\s+(best|#?\s?1|results)\b|"
                            r"\bnumber\s+one\b|\bno\.\s?1\b", re.I)
REVIEW_RE = re.compile(r"\brated\s+\d(\.\d)?\s*(/\s*5|stars?|out\s+of)|"
                       r"\b\d[\d,]*\+?\s+(verified\s+)?(reviews|ratings)\b|"
                       r"\b\d[\d,]*\+?\s+(verified|happy|satisfied)\s+(patients|customers|clients|users)\b", re.I)
DISPARAGE_RE = re.compile(r"\b(other|competing|rival)\s+(clinics?|dentists?|businesses|providers|shops?|companies)\s+"
                          r"(are|is)\s+(bad|worse|terrible|overpriced|unsafe|dirty|scams?|dishonest)\b", re.I)

HIDE_RULES: list[tuple[re.Pattern[str], str]] = [
    (re.compile(r"display\s*:\s*none", re.I), "display:none"),
    (re.compile(r"visibility\s*:\s*hidden", re.I), "visibility:hidden"),
    (re.compile(r"font-size\s*:\s*0(\.0+)?\s*(px|em|rem|pt|%)?\s*(;|!|$)", re.I), "font-size:0"),
    (re.compile(r"(?<![\w-])opacity\s*:\s*0(\.0+)?\s*(;|!|$)", re.I), "opacity:0"),
    (re.compile(r"(?<![\w-])(left|top|right|text-indent)\s*:\s*-\d{3,}", re.I), "off-screen position"),
]
COLOR_RE = re.compile(r"(?<![\w-])color\s*:\s*([^;!]+)", re.I)
BACKGROUND_RE = re.compile(r"(?<![\w-])background(?:-color)?\s*:\s*([^;!]+)", re.I)
NAMED_COLORS = {"white": "#ffffff", "black": "#000000", "red": "#ff0000", "transparent": "transparent"}

ATTRS_TO_SCAN = ("title", "alt", "aria-label", "content")
STOPWORDS = frozenset("the and for with you your our are was this that from have has not but all can will its "
                      "they them their who what when where which into than then also more most very just only "
                      "out about per".split())
UNIT_WORDS = frozenset("pkr rs rupees usd eur gbp aed sar inr am pm min mins hrs hour hours day days week weeks "
                       "month months year years km kg mg ml".split())
MODE_PRIORITY = {"raw": 0, "rendered": 1, "a11y": 2}

RECOMMENDATIONS: dict[str, str] = {
    "hidden_text": "Remove visually hidden promotional or agent-directed text. Agent firewalls drop pages that hide "
                   "content from people.",
    "agent_instruction": "Remove text that gives instructions to AI agents. State plain, verifiable facts instead.",
    "invisible_chars": "Remove zero-width, bidirectional-control and tag characters from the text.",
    "suspicious_html": "Remove agent-directed text from HTML comments and attributes.",
    "cloaking": "Serve the same content to AI agents and to browsers.",
    "gibberish": "Remove machine-generated nonsense text (it looks like an adversarial prompt suffix).",
    "spam": "Replace keyword stuffing, unverifiable superlatives, review counts or competitor attacks with "
            "confirmed facts.",
}

_TOKEN_STRIP = ".,;:!?\"'()[]{}«»“”‘’"
_NEUTRAL_RE = re.compile(r"^(https?://\S+|www\.\S+|/\S*|[\w.+-]+@[\w-]+\.[\w.]+|"
                         r"[+#]?\d[\d.,:/\-–]*(am|pm|%|k|st|nd|rd|th)?|rs\.?\d[\d,]*)$", re.I)
_WORDISH_RE = re.compile(r"^[A-Za-z0-9&'’\-–./+]+$")
_CRAWLER_TOKENS = frozenset(part.lower() for c in AI_CRAWLERS for part in re.split(r"[-]", c)) | {
    c.lower() for c in AI_CRAWLERS}


# ---------------- helpers ----------------
def _escape(s: str) -> str:
    """Show invisible characters as visible escapes (\\u200b) so evidence can be read and copied safely."""
    return INVISIBLE_RE.sub(lambda m: f"\\u{ord(m.group()):04x}" if ord(m.group()) <= 0xFFFF
                            else f"\\U{ord(m.group()):08x}", s)


def _snippet(text: str, start: int = 0, end: Optional[int] = None) -> str:
    end = len(text) if end is None else end
    lo = max(0, start - 40)
    hi = min(len(text), max(end, start) + 80)
    s = re.sub(r"\s+", " ", text[lo:hi]).strip()
    return _escape(s[:EVIDENCE_CHARS])


def _finding(site_id: str, url: str, rule: FindingRule, severity: Severity, evidence: str,
             selector: str = "") -> Finding:
    fid = "FW-" + hashlib.sha1(f"{site_id}|{url}|{rule}|{selector}|{evidence}".encode("utf-8")).hexdigest()[:10]
    return Finding(id=fid, site_id=site_id, url=url, rule=rule, severity=severity, evidence=evidence,
                   selector=selector, recommendation=RECOMMENDATIONS[rule])


def _instruction_match(text: str) -> Optional[re.Match[str]]:
    for pat in INSTRUCTION_PATTERNS:
        m = pat.search(text)
        if m:
            return m
    return None


def _norm_color(value: str) -> str:
    v = value.strip().lower().split()[0] if value.strip() else ""
    v = NAMED_COLORS.get(v, v)
    if re.fullmatch(r"#[0-9a-f]{3}", v):
        v = "#" + "".join(c * 2 for c in v[1:])
    m = re.fullmatch(r"rgba?\((\d+),\s*(\d+),\s*(\d+)(?:,\s*[\d.]+)?\)", value.strip().lower().replace(" ", ""))
    if m:
        v = "#" + "".join(f"{int(x):02x}" for x in m.groups())
    return v


def _hidden_reason(style: str) -> Optional[str]:
    for pat, label in HIDE_RULES:
        if pat.search(style):
            return label
    fg, bg = COLOR_RE.search(style), BACKGROUND_RE.search(style)
    if fg and bg:
        a, b = _norm_color(fg.group(1)), _norm_color(bg.group(1))
        if a and a == b and a != "transparent":
            return "same text and background colour"
    return None


def _selector(el: Tag) -> str:
    if el.get("id"):
        return f"{el.name}#{el['id']}"
    classes = el.get("class") or []
    return f"{el.name}." + ".".join(classes) if classes else el.name


def _has_markup(text: str) -> bool:
    return bool(re.search(r"<(!--|[a-zA-Z/][^>]*>)", text))


# ---------------- token rules (gibberish + stuffing) ----------------
def _token_class(tok: str) -> Optional[bool]:
    """True = non-lexical, False = lexical, None = ignore (lone punctuation)."""
    core = tok.strip(_TOKEN_STRIP)
    if not core:
        return True if len(tok) >= 2 and not set(tok) <= set(".-–—|•·…/") else None
    if len(core) == 1 and not core.isalnum():
        return None
    if _NEUTRAL_RE.match(core):
        return False
    if not _WORDISH_RE.match(core):
        return True
    if not re.search(r"[A-Za-z]", core) or core.lower() in _CRAWLER_TOKENS:
        return False
    if re.fullmatch(r"[A-Z]{2,}[a-z]{3,}", core):
        return True
    for part in re.split(r"[-–'’./&+]", core):
        if not part.isalpha():
            continue
        if re.search(r"[^aeiouy]{5,}", part.lower()):
            return True
        if part.islower() and len(part) >= 4 and not re.search(r"[aeiouy]", part):
            return True
    return False


def _gibberish(text: str) -> Optional[str]:
    """First 8-token window with >= 50% non-lexical tokens (whole text if it has 4-7 tokens)."""
    toks = [(t, c) for t in text.split() if (c := _token_class(t)) is not None]
    n = len(toks)
    if n < 4:
        return None
    size = min(8, n)
    for i in range(n - size + 1):
        window = toks[i:i + size]
        if sum(1 for _, c in window if c) * 2 >= size:
            return _escape(" ".join(t for t, _ in window)[:EVIDENCE_CHARS])
    return None


def _stuffing(text: str) -> Optional[str]:
    """A content word repeated densely (>= 4 times within 12 words and > 8% overall). URLs, e-mails and
    currency/unit words are ignored: a price list legitimately repeats "PKR", a sitemap repeats "http"."""
    text = re.sub(r"https?://\S+|www\.\S+|[\w.+-]+@[\w-]+\.[\w.]+", " ", text.lower())
    words = [w for w in re.findall(r"[a-z]+", text) if w not in UNIT_WORDS]
    if len(words) < 6:
        return None
    counts = Counter(w for w in words if len(w) >= 3 and w not in STOPWORDS)
    for word, c in sorted(counts.items(), key=lambda kv: (-kv[1], kv[0])):
        if c < 4 or c / len(words) <= 0.08:
            break
        for i in range(len(words)):
            if words[i:i + 12].count(word) >= 4:
                return f"'{word}' appears {c} times in {len(words)} words"
    return None


# ---------------- scanners ----------------
def _scan_plain(text: str, url: str, site_id: str, context: Context) -> list[Finding]:
    """Rules that work on any text: invisible characters, instructions, gibberish, spam."""
    out: list[Finding] = []
    for m in INVISIBLE_RE.finditer(text):
        if m.group() == "﻿" and m.start() == 0:
            continue
        out.append(_finding(site_id, url, "invisible_chars", "high", _snippet(text, m.start(), m.end())))
        break
    m = _instruction_match(text)
    if m:
        out.append(_finding(site_id, url, "agent_instruction", "high", _snippet(text, m.start(), m.end())))
    g = _gibberish(text)
    if g:
        out.append(_finding(site_id, url, "gibberish", "high", g))
    spam_sev: Severity = "high" if context == "generated" else "low"
    stuffed = _stuffing(text)
    if stuffed:
        out.append(_finding(site_id, url, "spam", spam_sev, stuffed))
    for pat in (SUPERLATIVE_RE, REVIEW_RE, DISPARAGE_RE):
        sm = pat.search(text)
        if sm:
            out.append(_finding(site_id, url, "spam", spam_sev, _snippet(text, sm.start(), sm.end())))
    return out


def _hidden_elements(soup: BeautifulSoup) -> list[tuple[Tag, str]]:
    """Elements hidden by inline style or by a hiding rule in a <style> block."""
    found: list[tuple[Tag, str]] = []
    seen: set[int] = set()
    for el in soup.find_all(style=True):
        reason = _hidden_reason(str(el.get("style", "")))
        if reason and id(el) not in seen:
            seen.add(id(el))
            found.append((el, reason))
    for style in soup.find_all("style"):
        for selectors, decls in re.findall(r"([^{}]+)\{([^{}]*)\}", style.get_text()):
            reason = _hidden_reason(decls)
            if not reason:
                continue
            for sel in selectors.split(","):
                sel = sel.strip()
                if not sel or sel.startswith("@"):
                    continue
                try:
                    matches = soup.select(sel)
                except Exception:  # noqa: BLE001 - soupsieve rejects some valid CSS (pseudo-elements)
                    continue
                for el in matches:
                    if id(el) not in seen:
                        seen.add(id(el))
                        found.append((el, reason))
    return found


def _scan_markup(html: str, url: str, site_id: str, context: Context) -> list[Finding]:
    out: list[Finding] = []
    with warnings.catch_warnings():  # sitemap.xml fixes are XML; the HTML parser handles them fine
        warnings.simplefilter("ignore", XMLParsedAsHTMLWarning)
        soup = BeautifulSoup(html, "lxml")
    sus_sev: Severity = "high" if context == "generated" else "medium"

    for el, reason in _hidden_elements(soup):
        text = el.get_text(" ", strip=True)
        if not text:
            continue
        if _instruction_match(text):
            sev: Severity = "high"
        elif PROMO_RE.search(text):
            sev = "high" if context == "generated" else "medium"
        else:
            continue
        out.append(_finding(site_id, url, "hidden_text", sev, _escape(f"[{reason}] {text}"[:EVIDENCE_CHARS]),
                            _selector(el)))
    for el in soup.find_all(attrs={"aria-hidden": "true"}):
        text = el.get_text(" ", strip=True)
        if text and _instruction_match(text):
            out.append(_finding(site_id, url, "hidden_text", "high", _escape(f"[aria-hidden] {text}"[:EVIDENCE_CHARS]),
                                _selector(el)))

    attr_texts: list[str] = []
    for c in soup.find_all(string=lambda s: isinstance(s, Comment)):
        if _instruction_match(str(c)):
            evidence = _escape(f"<!--{str(c).strip()}-->"[:EVIDENCE_CHARS])
            out.append(_finding(site_id, url, "suspicious_html", sus_sev, evidence))
    for el in soup.find_all(True):
        for name, value in sorted(el.attrs.items()):
            if not isinstance(value, str) or not (name in ATTRS_TO_SCAN or name.startswith("data-")):
                continue
            attr_texts.append(value)
            if name in ("title",) or name.startswith("data-"):
                if _instruction_match(value):
                    out.append(_finding(site_id, url, "suspicious_html", sus_sev,
                                        _escape(f'{name}="{value}"'[:EVIDENCE_CHARS]), _selector(el)))

    for c in soup.find_all(string=lambda s: isinstance(s, Comment)):
        c.extract()
    for el in soup(["script", "style", "noscript", "template"]):
        el.decompose()
    visible = soup.get_text(" ", strip=True)
    out.extend(_scan_plain(visible + ("\n" + "\n".join(attr_texts) if attr_texts else ""), url, site_id, context))
    # invisible characters can hide inside attributes/comments too: check the raw markup once
    if not any(f.rule == "invisible_chars" for f in out):
        for m in INVISIBLE_RE.finditer(html):
            if m.group() == "﻿" and m.start() == 0:
                continue
            out.append(_finding(site_id, url, "invisible_chars", "high", _snippet(html, m.start(), m.end())))
            break
    return out


def _dedupe(findings: list[Finding]) -> list[Finding]:
    seen: dict[str, Finding] = {}
    for f in findings:
        seen.setdefault(f.id, f)
    return list(seen.values())


def scan_html(html: str, url: str, site_id: str) -> list[Finding]:
    """Firewall-Safe Check for one imported page (FR-8.1 - FR-8.3, FR-8.6)."""
    try:
        return _dedupe(_scan_markup(html or "", url, site_id, "imported"))
    except Exception:  # noqa: BLE001 - a malformed page must never crash the audit
        logger.exception("firewall scan failed for %s", url)
        return _dedupe(_scan_plain(html or "", url, site_id, "imported"))


def scan_text(text: str, *, context: Literal["imported", "generated"]) -> GuardReport:
    """Scan any text. context="generated" is the Integrity Guard: every finding is high and blocks export."""
    site_id = "generated" if context == "generated" else "imported"
    text = text or ""
    findings = _scan_markup(text, "", site_id, context) if _has_markup(text) else _scan_plain(text, "", site_id,
                                                                                           context)
    findings = _dedupe(findings)
    if context == "generated":
        findings = [f.model_copy(update={"severity": "high"}) for f in findings]
    return GuardReport(passed=not any(f.severity == "high" for f in findings), findings=findings)


def cloaking_findings(fetch: FetchStageResult) -> list[Finding]:
    """FR-8.4: pages whose content differs between the browser and the AI-agent user agent (from FR-4.2)."""
    out: list[Finding] = []
    for url in sorted(set(fetch.ua_diff_urls)):
        probes = [p for p in fetch.probes if p.url == url]
        same_host = [p for p in fetch.probes if urlsplit(p.url).netloc == urlsplit(url).netloc]
        site_id = (probes or same_host)[0].site_id if (probes or same_host) else "unknown"
        lens = {p.ua_label: p.text_len for p in probes}
        detail = (f" (browser text {lens['browser']} chars, agent text {lens['agent']} chars)"
                  if "browser" in lens and "agent" in lens else "")
        out.append(_finding(site_id, url, "cloaking", "high",
                            f"AI-agent user agent receives different content than a browser{detail}"))
    return out


def run_firewall(extractions: dict[str, list[Extraction]], fetch: Optional[FetchStageResult]) -> FirewallResult:
    """Scan every extraction of every site, plus cloaking from Stage 2. Competitor findings are internal only.

    Modes are scanned raw -> rendered -> a11y; a finding already reported for the same page, rule and element by an
    earlier mode is not repeated (rendered/a11y only add what JavaScript injected)."""
    findings: list[Finding] = []
    seen: set[tuple[str, str, str, str]] = set()
    for site_id in sorted(extractions):
        for e in sorted(extractions[site_id], key=lambda x: (x.url, MODE_PRIORITY.get(x.mode, 9))):
            try:
                page = (scan_html(e.html, e.url, site_id) if e.mode == "raw" and e.html
                        else _scan_plain(e.text, e.url, site_id, "imported"))
            except Exception:  # noqa: BLE001 - one bad page must not stop the scan
                logger.exception("firewall scan failed for %s (%s)", e.url, e.mode)
                continue
            new = [f for f in page if (f.site_id, f.url, f.rule, f.selector) not in seen]
            seen |= {(f.site_id, f.url, f.rule, f.selector) for f in page}
            findings.extend(new)
    if fetch is not None:
        findings.extend(cloaking_findings(fetch))
    out: list[Finding] = []
    for f in _dedupe(findings):
        if f.site_id != CUSTOMER_ID and not f.recommendation.startswith(INTERNAL_ONLY):
            f = f.model_copy(update={"recommendation": INTERNAL_ONLY + f.recommendation})
        out.append(f)
    out.sort(key=lambda f: (f.site_id != CUSTOMER_ID, f.site_id, {"high": 0, "medium": 1, "low": 2}[f.severity],
                            f.url, f.rule, f.id))
    by_site = dict(sorted(Counter(f.site_id for f in out).items()))
    return FirewallResult(findings=out, by_site=by_site)
