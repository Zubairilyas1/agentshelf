"""Claim Verifier (FR-11.7, NFR-I1): truth-lock every generated claim to confirmed facts.

A claim is supported only if:
1. every fact ID it cites exists AND is confirmed;
2. every number or time in it appears in a cited fact (2,500 = 2500, 2pm = 14:00);
3. every sensitive topic it mentions (hours, fees, insurance, warranty, ...) is backed by a cited fact on that topic;
4. any superlative ("best", "#1", ...) appears in a cited fact;
5. an uncited claim has no number, no sensitive topic and no superlative.
Unsupported claims are removed from the fix and listed in ``removed_claims``.
"""
from __future__ import annotations

import logging
import re
from typing import Optional

from src.read import normalize
from src.schemas import Claim, Fact, FactSheet, Fix, UnsupportedClaim

logger = logging.getLogger(__name__)

# topic -> (trigger regex on the claim, attribute keys that satisfy it)
SENSITIVE_TOPICS: dict[str, tuple[str, tuple[str, ...]]] = {
    "hours": (r"\b(open|opens|opening|hours?|closes?|closing|closed|saturdays?|sundays?|weekdays?|weekends?|mondays?|"
              r"tuesdays?|wednesdays?|thursdays?|fridays?|timings?)\b|\d{1,2}:\d{2}", ("hours", "timing", "schedule")),
    "fee": (r"\b(fees?|pric\w*|costs?|pkr|rs|rupees|charges?|affordabl\w*|cheap\w*|discount\w*)\b",
            ("fee", "price", "cost", "rate")),
    "insurance": (r"\binsur\w*|\bpanels?\b", ("insurance",)),
    "cancellation": (r"\b(cancel\w*|refund\w*|reschedul\w*)", ("cancellation", "refund")),
    "warranty": (r"\b(warrant\w*|guarantee\w*)", ("warranty", "guarantee")),
    "certification": (r"\b(certified|certification|accredit\w*|licensed|pmdc|iso)\b", ("certif", "accredit", "licen")),
    "years": (r"\b(since \d{4}|established|founded|years? of experience|experienced)\b",
              ("years", "established", "experience", "founded")),
    "doctors": (r"\b(dr|doctors?|specialists?|surgeons?|orthodontists?|dentists on staff)\b", ("doctor", "staff")),
    "reviews": (r"\b(reviews?|ratings?|rated|stars?|testimonials?)\b", ("review", "rating")),
    "parking": (r"\bparking\b", ("parking",)),
    "emergency": (r"\b(emergenc\w*|urgent|24/7)", ("emergency",)),
}
SUPERLATIVE_RE = re.compile(r"#\s?1\b|\b(best|finest|greatest|cheapest|leading|top[- ]rated|world[- ]class|unbeatable|"
                            r"unmatched|number one|no\.\s?1|most (trusted|popular|experienced|affordable))\b", re.I)
_TIME_RE = re.compile(r"\b\d{2}:\d{2}\b")
_NUM_RE = re.compile(r"\d+(?:\.\d+)?")


def numbers_in(text: str) -> set[str]:
    """Canonical numbers and HH:MM times in a text (normalised first, so 2,500 -> 2500 and 2pm -> 14:00)."""
    n = normalize(text)
    times = set(_TIME_RE.findall(n))
    rest = _TIME_RE.sub(" ", n)
    nums = {str(int(x)) if x.isdigit() else str(float(x)) for x in _NUM_RE.findall(rest)}
    return times | nums


def _fact_text(f: Fact) -> str:
    return f"{f.value} {f.unit or ''}".strip()


def _topic_ok(topic: str, cited: list[Fact]) -> bool:
    trigger, keys = SENSITIVE_TOPICS[topic]
    return any(any(k in f.attribute.lower() for k in keys) or re.search(trigger, _fact_text(f).lower())
               for f in cited)


def check_claim(claim: Claim, fs: FactSheet) -> Optional[str]:
    """None if the claim is supported; otherwise a plain-language reason."""
    text = claim.text.strip()
    if not text:
        return "empty claim"
    facts = fs.by_id()
    cited: list[Fact] = []
    for fid in claim.fact_ids:
        f = facts.get(fid)
        if f is None:
            return f"cites unknown fact {fid}"
        if f.status != "confirmed":
            return f"cites unconfirmed fact {fid} ({f.attribute})"
        cited.append(f)
    low = text.lower()
    topics = [t for t, (trigger, _) in SENSITIVE_TOPICS.items() if re.search(trigger, low)]
    nums = numbers_in(text)
    sup = SUPERLATIVE_RE.search(text)
    if not cited:
        if nums:
            return f"states numbers {sorted(nums)} without citing a fact"
        if topics:
            return f"mentions {topics[0]} without citing a confirmed fact"
        if sup:
            return f"uses the superlative '{sup.group()}' without a confirmed fact"
        return None
    fact_nums: set[str] = set()
    for f in cited:
        fact_nums |= numbers_in(_fact_text(f))
    missing = sorted(nums - fact_nums)
    if missing:
        return f"numbers {missing} are not in the cited facts"
    for t in topics:
        if not _topic_ok(t, cited):
            return f"mentions {t} but no cited fact is about {t}"
    if sup and not any(sup.group().lower() in _fact_text(f).lower() for f in cited):
        return f"uses the superlative '{sup.group()}' that no cited fact supports"
    return None


def verify_fix(fix: Fix, fs: FactSheet) -> Fix:
    """Remove unsupported claims (and their text from content). verifier_passed = only supported claims remain."""
    out = fix.model_copy(deep=True)
    kept: list[Claim] = []
    removed = list(out.removed_claims)
    for claim in out.claims:
        reason = check_claim(claim, fs)
        if reason is None:
            kept.append(claim)
        else:
            removed.append(UnsupportedClaim(claim=claim, reason=reason))
            if claim.text and claim.text not in {k.text for k in kept}:
                out.content = out.content.replace(claim.text, "")
    out.claims = kept
    out.removed_claims = removed
    out.content = re.sub(r"[ \t]+\n", "\n", re.sub(r"[ \t]{2,}", " ", out.content)).strip()
    out.verifier_passed = bool(out.content.strip()) and all(check_claim(c, fs) is None for c in kept)
    if removed:
        logger.info("verifier removed %d unsupported claim(s) from %s", len(removed) - len(fix.removed_claims), fix.id)
    return out
