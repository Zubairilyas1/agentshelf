"""Diagnosis (FR-9.1 - FR-9.4): turn stage evidence into plain-language reasons (SRS Appendix B).

Impact = stage drop (1 - stage rate) x share of affected runs/checks (FR-9.3). Reasons are sorted by impact.
Choice reasons come ONLY from the diagnosis split; the verification split stays held out for Verify.
Diagnosis is deterministic and needs no LLM, so the pipeline can call it synchronously.
"""
from __future__ import annotations

import logging
import re
from collections import Counter
from typing import Optional

from src.schemas import (AuditResult, ChooseStageResult, FixKind, Reason, ReasonCode, SearchStageResult, Stage)

logger = logging.getLogger(__name__)

CUSTOMER_ID = "customer"
JS_DEPENDENCY_THRESHOLD = 0.3

TAXONOMY: dict[ReasonCode, tuple[str, Stage | str, Optional[FixKind]]] = {
    "S-BLK": ("AI crawlers blocked in robots.txt or by bot protection", "search", "robots"),
    "S-IDX": ("Not indexed / missing sitemap", "search", "sitemap"),
    "S-RNK": ("Ranked below top-k for task queries", "search", "content"),
    "F-ERR": ("Errors, timeouts or slow pages", "fetch", None),
    "F-JS": ("Content requires JavaScript", "fetch", "content"),
    "F-WALL": ("Challenge, login or interstitial wall", "fetch", None),
    "R-IMG": ("Facts only in images or PDFs", "read", "content"),
    "R-HID": ("Facts behind tabs, interactions or hidden", "read", "content"),
    "R-SCH": ("Missing or invalid structured data", "read", "jsonld"),
    "C-MA": ("Missing attribute", "choose", "choose_copy"),
    "C-PV": ("Price or variant unclear", "choose", "choose_copy"),
    "C-PW": ("Weak policy or warranty info", "choose", "choose_copy"),
    "C-FIT": ("Poor fit to the stated need", "choose", "choose_copy"),
    "C-TR": ("Weak trust signals", "choose", "choose_copy"),
    "C-PR": ("Price disadvantage (business decision, not auto-fixed)", "choose", None),
    "A-POP": ("Pop-up or overlay blocks the action", "act", "form"),
    "A-CTL": ("Unlabelled or custom control", "act", "form"),
    "A-VAL": ("Unclear validation errors", "act", "form"),
    "A-CAP": ("CAPTCHA or login required", "act", "form"),
    "X-INJ": ("Content likely flagged by agent firewalls", "all", None),
}
FAILURE_CODES: dict[str, ReasonCode] = {"popup_overlay": "A-POP", "unlabeled_control": "A-CTL",
                                        "validation_error": "A-VAL", "captcha_login": "A-CAP"}

# ---------------- choice-reason rules ----------------
_MISSING = (r"(not (clearly )?(stated|listed|mentioned|shown|provided|specified|given|available|displayed|visible)|"
            r"no (info|information|mention|details|data)|unknown|missing|unclear|lacks?|lacking|absent|"
            r"(does not|doesn't|did not) (state|list|mention|show|specify)|unspecified|unavailable|n/a|"
            r"can't (find|see|confirm)|cannot (find|see|confirm)|vague|unconfirmed)")
_ATTRS: list[tuple[str, list[str]]] = [
    (r"saturday|weekend", ["saturday_hours"]),
    (r"hours?|timings?|opening|schedule|open\b", ["weekday_hours"]),
    (r"insur\w*|panel", ["insurance_accepted"]),
    (r"parking", ["parking"]),
    (r"phone|contact number|telephone", ["phone"]),
    (r"address|location", ["address"]),
    (r"emergenc\w*|urgent|kids?|child\w*|p(a)?ediatric|cosmetic|whitening|services?|treatments?", ["services"]),
]
_FEE = re.compile(r"\b(fees?|pric\w*|costs?|pkr|rs|rupees|charges?|rates?)\b", re.I)
_PRICE_DISADVANTAGE = re.compile(r"cheaper|more expensive|too expensive|pricier|costs more|higher (fee|price|cost)|"
                                 r"(over|exceeds?|above|beyond) (the |my |your |stated |given )*budget|"
                                 r"lower (fee|price)", re.I)
_POLICY = re.compile(r"cancel\w*|refund\w*|polic(y|ies)|warrant\w*|guarantee\w*|reschedul\w*", re.I)
_TRUST = re.compile(r"reviews?|ratings?|trust\w*|credential\w*|certif\w*|accredit\w*|experience\w*|qualifi\w*|"
                    r"reputation|marketing|generic|unverified|reliab\w*|established", re.I)
_UNCLEAR = re.compile(r"unclear|ambiguous|vague|not clear|confusing|range", re.I)


def classify_choice_reason(text: str) -> tuple[ReasonCode, list[str]]:
    """Rule-based mapping of one rejection reason to (code, missing attributes). Leftovers count as poor fit."""
    t = (text or "").lower()
    missing = re.search(_MISSING, t) is not None
    if _PRICE_DISADVANTAGE.search(t):
        return "C-PR", []
    if _POLICY.search(t):
        return "C-PW", ["cancellation_policy"]
    if _FEE.search(t):
        if _UNCLEAR.search(t) and not re.search(r"not (stated|listed|mentioned|shown)|no (fee|price)|missing", t):
            return "C-PV", ["consultation_fee"]
        if missing:
            return "C-MA", ["consultation_fee"]
    for pattern, attrs in _ATTRS:
        if re.search(rf"\b({pattern})", t):
            return ("C-MA" if missing else "C-FIT"), attrs if missing else []
    if _TRUST.search(t):
        return "C-TR", []
    return "C-FIT", []


# ---------------- per-stage collectors ----------------
class _Acc:
    """Accumulates one reason code: affected unit ids, evidence quotes, models, attributes."""

    def __init__(self) -> None:
        self.units: set[str] = set()
        self.quotes: Counter[str] = Counter()
        self.models: set[str] = set()
        self.attrs: list[str] = []

    def add(self, unit: str, quote: str = "", model: str = "", attrs: Optional[list[str]] = None) -> None:
        self.units.add(unit)
        if quote:
            self.quotes[quote] += 1
        if model:
            self.models.add(model)
        for a in attrs or []:
            if a not in self.attrs:
                self.attrs.append(a)


def _reason(code: ReasonCode, acc: _Acc, total: int, drop: float) -> Reason:
    label, stage, fix_kind = TAXONOMY[code]
    share = len(acc.units) / total if total else 0.0
    quotes = [q for q, _ in sorted(acc.quotes.items(), key=lambda kv: (-kv[1], kv[0]))][:2]
    return Reason(code=code, stage=stage, label=label, count=len(acc.units), share=round(share, 4),
                  models=sorted(acc.models), examples=quotes, impact=round(max(0.0, drop) * share, 4),
                  missing_attributes=list(acc.attrs), auto_fixable=code != "C-PR", fix_kind=fix_kind)


def _search(search: SearchStageResult) -> list[Reason]:
    out: list[Reason] = []
    drop = 1 - search.found.rate
    crawl = next((c for c in search.crawl if c.site_id == CUSTOMER_ID), None)
    if crawl is not None:
        blk = _Acc()
        for crawler in sorted(set(crawl.blocked_paths) | {c for c, ok in crawl.allowed_home.items() if not ok}):
            paths = crawl.blocked_paths.get(crawler) or (["/"] if not crawl.allowed_home.get(crawler, True) else [])
            blk.add(crawler, f"{crawler} disallowed: {', '.join(paths)}")
        if blk.units:
            out.append(_reason("S-BLK", blk, max(len(crawl.allowed_home), len(blk.units)), drop))
        if not crawl.sitemap_present or not crawl.sitemap_valid:
            idx = _Acc()
            idx.add("sitemap", "No sitemap.xml found" if not crawl.sitemap_present else "sitemap.xml is invalid")
            out.append(_reason("S-IDX", idx, 1, drop))
    rnk = _Acc()
    for task_id, found in sorted(search.per_task_found.items()):
        if not found:
            q = next((q for q in search.queries if q.task_id == task_id), None)
            top = ", ".join(h.site_id for h in (q.hits if q else [])[:search.k])
            rnk.add(task_id, f'"{q.query}" -> top {search.k}: {top}' if q else f"{task_id}: not in top {search.k}")
    if rnk.units:
        out.append(_reason("S-RNK", rnk, len(search.per_task_found), drop))
    return out


def _fetch_and_read(audit: AuditResult) -> list[Reason]:
    out: list[Reason] = []
    read_drop = 1 - audit.read.coverage.rate if audit.read else None
    if audit.fetch:
        f = audit.fetch
        drop = 1 - f.fetch.rate
        probes = [p for p in f.probes if p.site_id == CUSTOMER_ID and p.ua_label == "agent"]
        err, wall = _Acc(), _Acc()
        for p in probes:
            if p.challenge:
                wall.add(p.url, f"{p.url}: challenge or interstitial page")
            elif not 200 <= p.status < 300 or p.error:
                err.add(p.url, f"{p.url}: HTTP {p.status}" + (f" ({p.error})" if p.error else ""))
        if err.units:
            out.append(_reason("F-ERR", err, len(probes), drop))
        if wall.units:
            out.append(_reason("F-WALL", wall, len(probes), drop))
        base = audit.customer_url.rstrip("/")
        cust_js = {u: v for u, v in f.js_dependency.items() if u.startswith(base)}
        js = _Acc()
        for url, share in sorted(cust_js.items()):
            if share > JS_DEPENDENCY_THRESHOLD:
                js.add(url, f"{url}: {share:.0%} of visible text needs JavaScript")
        if js.units:  # the loss shows up in Read, so use the Read drop when it was measured
            out.append(_reason("F-JS", js, len(cust_js), read_drop if read_drop is not None else drop))
    if audit.read:
        r = audit.read
        n_facts = len({c.fact_id for c in r.checks}) or len(r.flagged)
        img, hid = _Acc(), _Acc()
        for fl in r.flagged:
            m = re.match(r"^\[(\w+)\]", fl.evidence)
            attrs = [m.group(1)] if m else []
            if fl.reason == "image_only":
                img.add(fl.fact_id, fl.evidence, attrs=attrs)
            elif fl.reason in ("hidden", "js_only"):
                hid.add(fl.fact_id, fl.evidence, attrs=attrs)
        if img.units:
            out.append(_reason("R-IMG", img, n_facts, read_drop or 0.0))
        if hid.units:
            out.append(_reason("R-HID", hid, n_facts, read_drop or 0.0))
        if not r.jsonld.present or not r.jsonld.valid:
            sch = _Acc()
            if not r.jsonld.present:
                sch.add("jsonld", "No JSON-LD structured data found")
            else:
                sch.add("jsonld", "JSON-LD invalid; missing: " + (", ".join(r.jsonld.missing_props) or "required type"))
            out.append(_reason("R-SCH", sch, 1, read_drop or 0.0))
    return out


def _choose(cs: ChooseStageResult) -> list[Reason]:
    if cs.split != "diagnosis":
        raise ValueError("choice reasons may only come from the diagnosis split (held-out tasks stay unseen)")
    valid = [r for r in cs.runs if r.valid and r.split == "diagnosis"]
    drop = 1 - cs.pooled.rate
    accs: dict[ReasonCode, _Acc] = {}
    for run in valid:
        if run.won or run.decision is None:
            continue
        cust_neutral = next((k for k, v in run.id_map.items() if v == CUSTOMER_ID), None)
        rej = next((r for r in run.decision.rejections if r.id == cust_neutral), None)
        if rej is None:
            continue
        for text in rej.reasons:
            code, attrs = classify_choice_reason(text)
            accs.setdefault(code, _Acc()).add(run.id, text.strip(), run.model, attrs)
    return [_reason(code, acc, len(valid), drop) for code, acc in accs.items()]


def _act(audit: AuditResult) -> list[Reason]:
    act = audit.act
    if act is None or not act.runs:
        return []
    drop = 1 - act.completion.rate
    accs: dict[ReasonCode, _Acc] = {}
    for run in act.runs:
        code = FAILURE_CODES.get(run.failure_class or "")
        if run.success or code is None:
            continue
        last = run.steps[-1] if run.steps else None
        detail = (last.error or last.rationale) if last else ""
        quote = f"{run.model} trial {run.trial}: {run.failure_class}" + (f" - {detail}" if detail else "")
        accs.setdefault(code, _Acc()).add(run.id, quote[:200], run.model)
    return [_reason(code, acc, len(act.runs), drop) for code, acc in accs.items()]


def _firewall(audit: AuditResult) -> list[Reason]:
    if audit.firewall is None:
        return []
    # low-severity notes (e.g. a repeated word on an imported page) are informational, not firewall triggers
    own = [f for f in audit.firewall.findings if f.site_id == CUSTOMER_ID and f.severity in ("high", "medium")]
    if not own:
        return []
    acc = _Acc()
    for f in own:
        acc.add(f.id, f"{f.rule}: {f.evidence}"[:200])
    return [_reason("X-INJ", acc, len(own), 1.0)]  # firewalls can drop the whole site


# ---------------- public API ----------------
def diagnose(audit: AuditResult) -> list[Reason]:
    """Every measured stage loss mapped to Appendix B, sorted by impact (highest first)."""
    reasons: list[Reason] = []
    if audit.search:
        reasons += _search(audit.search)
    reasons += _fetch_and_read(audit)
    if audit.choose_diagnosis:
        reasons += _choose(audit.choose_diagnosis)
    reasons += _act(audit)
    reasons += _firewall(audit)
    return sorted(reasons, key=lambda r: (-r.impact, -r.count, r.code))


def resolved(before: list[Reason], after: list[Reason]) -> list[ReasonCode]:
    """Codes present before and gone after. Choice codes are excluded: the after audit re-runs only the held-out
    verification split, so choice improvement is reported by the held-out comparison, not here."""
    after_codes = {r.code for r in after}
    return sorted({r.code for r in before if r.stage != "choose" and r.code not in after_codes})
