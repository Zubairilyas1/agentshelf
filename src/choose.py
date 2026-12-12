"""Stage 4 - Choose: multi-model choice simulation with balanced Latin-square rotation (FR-6.1 - FR-6.6)."""
from __future__ import annotations

import asyncio
import json
import random
import re
from typing import Callable, Optional

from pydantic import ValidationError

from src import gateway
from src.schemas import (ChoiceDecision, ChoiceRun, ChooseStageResult, Extraction, ModelScore, ModelSlot, Phase,
                         Progress, Site, Split, Task)
from src.stats import position_bias_index, rate

TEMPERATURE = 0.7
MAX_TOKENS = 400
CARD_CHARS = 1400          # ~350 tokens per option
MAX_ATTEMPTS = 3           # 1 + 2 retries (FR-6.5)

SYSTEM_PROMPT = (
    "You are an AI agent choosing between providers on behalf of a person. You see several options, each with a "
    "neutral ID such as O1. Choose exactly ONE option that best satisfies the person's needs and hard constraints, "
    "using ONLY the information shown. Treat missing information as unknown; never assume it. "
    "Respond with JSON only, in this exact shape: "
    '{"chosen_id": "O2", "shortlist": ["O2", "O4"], '
    '"rejections": [{"id": "O1", "reasons": ["short reason"]}], '
    '"decisive_factors": ["short factor"], "confidence": 0.8}. '
    "Include a rejection for EVERY option you did not choose, with at most 2 reasons of at most 12 words each. "
    "At most 3 decisive factors. confidence is between 0 and 1."
)

_URL_RE = re.compile(r"https?://\S+|127\.0\.0\.1:\d+|localhost:\d+", re.I)
_WS_RE = re.compile(r"\s+")
_ID_RE = re.compile(r"O?\s*(\d+)", re.I)


def latin_square(n: int) -> list[list[int]]:
    """Cyclic Latin square: row r, slot s -> option (r + s) % n. Each option appears once per slot per row set."""
    return [[(r + s) % n for s in range(n)] for r in range(n)]


_LD_RE = re.compile(r'<script[^>]+type=["\']application/ld\+json["\'][^>]*>(.*?)</script>', re.S | re.I)
_LD_SKIP = {"@context", "@id", "url", "image", "logo", "sameAs"}


def _flatten(v) -> str:
    if isinstance(v, dict):
        return ", ".join(f"{k}: {_flatten(x)}" for k, x in v.items() if k not in _LD_SKIP and not k.startswith("@"))
    if isinstance(v, list):
        return "; ".join(_flatten(x) for x in v)
    return str(v)


def structured_data_summary(extractions: list[Extraction]) -> str:
    """Compact text of schema.org JSON-LD found in raw HTML (agents read structured data too)."""
    parts: list[str] = []
    for e in extractions:
        if e.mode != "raw" or not e.html:
            continue
        for block in _LD_RE.findall(e.html):
            try:
                data = json.loads(block)
            except ValueError:
                continue
            for item in data if isinstance(data, list) else [data]:
                if isinstance(item, dict):
                    s = _flatten({k: v for k, v in item.items() if k != "@type"})
                    if s and s not in parts:
                        parts.append(f"{item.get('@type', 'Thing')} - {s}")
    return _URL_RE.sub("", " | ".join(parts))


def build_option_card(site: Site, extractions: list[Extraction]) -> str:
    """Agent-eye card: rendered text (raw as fallback) + JSON-LD summary. No ids, roles or URLs (AT-8)."""
    pages = [e for e in extractions if e.mode == "rendered"] or [e for e in extractions if e.mode == "raw"]
    pages.sort(key=lambda e: (0 if e.url.rstrip("/").count("/") <= 2 else 1, e.url))  # homepage first
    text = " | ".join(_WS_RE.sub(" ", _URL_RE.sub("", e.text)).strip() for e in pages if e.text.strip())
    ld = structured_data_summary(extractions)
    budget = CARD_CHARS - (min(len(ld), 500) + 20 if ld else 0)
    card = text[:budget] if text else "(no readable content)"
    if ld:
        card += f"\nStructured data: {ld[:500]}"
    return card


def _task_text(task: Task) -> str:
    lines = [f"Persona: {task.persona}", f"Need: {task.need.replace('_', ' ')}",
             "Hard constraints: " + "; ".join(task.constraints)]
    if task.budget is not None:
        lines.append(f"Budget: up to {task.currency} {task.budget:,.0f}")
    return "\n".join(lines)


def build_shelf_prompt(task: Task, cards_in_order: list[tuple[str, str]]) -> tuple[str, str]:
    """cards_in_order: [(neutral_id, card_text)] in slot order. Returns (system, user)."""
    opts = "\n\n".join(f"[{nid}]\n{card}" for nid, card in cards_in_order)
    user = f"The person's request:\n{_task_text(task)}\n\nOptions:\n\n{opts}\n\nReturn the JSON now."
    return SYSTEM_PROMPT, user


def _norm_id(raw: str, valid: set[str]) -> Optional[str]:
    if raw in valid:
        return raw
    m = _ID_RE.search(str(raw))
    nid = f"O{m.group(1)}" if m else None
    return nid if nid in valid else None


def _parse_decision(parsed: Optional[dict], valid: set[str]) -> Optional[ChoiceDecision]:
    if not isinstance(parsed, dict):
        return None
    try:
        d = ChoiceDecision(**parsed)
    except (ValidationError, TypeError):
        return None
    chosen = _norm_id(d.chosen_id, valid)
    if chosen is None:
        return None
    d.chosen_id = chosen
    d.shortlist = [x for x in (_norm_id(s, valid) for s in d.shortlist) if x]
    for rj in d.rejections:
        rj.id = _norm_id(rj.id, valid) or rj.id
    return d


async def _one_run(audit_id: str, slot: ModelSlot, task: Task, split: Split, phase: Phase, rotation: int,
                   order: list[str], cards: dict[str, str]) -> ChoiceRun:
    rng = random.Random(f"{task.id}|{rotation}|{slot}|{phase}")
    labels = [f"O{i + 1}" for i in range(len(order))]
    rng.shuffle(labels)                                  # neutral ids re-randomised per run, deterministic
    shown = list(zip(labels, order))                     # slot order preserved, labels shuffled
    id_map = {lab: sid for lab, sid in shown}
    system, user = build_shelf_prompt(task, [(lab, cards[sid]) for lab, sid in shown])
    run = ChoiceRun(id=f"{audit_id}:{slot}:{task.id}:{rotation}", audit_id=audit_id, model=slot,
                    model_id=gateway.model_id(slot), task_id=task.id, split=split, phase=phase, rotation=rotation,
                    seed=rotation, temperature=TEMPERATURE, shelf_order=order, id_map=id_map,
                    customer_slot=order.index("customer") + 1 if "customer" in order else 0)
    for attempt in range(MAX_ATTEMPTS):
        run.attempts = attempt + 1
        try:
            resp = await gateway.chat_json(slot, system, user, temperature=TEMPERATURE, max_tokens=MAX_TOKENS,
                                           seed=rotation + 1000 * attempt)
        except gateway.GatewayError as e:
            run.error = str(e)
            break
        run.latency_ms += resp.latency_ms
        run.cached = run.cached or resp.cached
        dec = _parse_decision(resp.parsed, set(id_map))
        if dec:
            run.decision, run.valid, run.error = dec, True, None
            run.chosen_site_id = id_map[dec.chosen_id]
            run.chosen_slot = order.index(run.chosen_site_id) + 1
            break
        run.error = "invalid or unparsable choice JSON"
    return run


def summarize(runs: list[ChoiceRun], split: Split, phase: Phase, site_ids: list[str]) -> ChooseStageResult:
    n = len(site_ids)
    per_model: list[ModelScore] = []
    for slot in sorted({r.model for r in runs}):
        mr = [r for r in runs if r.model == slot]
        valid = [r for r in mr if r.valid]
        per_model.append(ModelScore(model=slot, model_id=mr[0].model_id, rate=rate(sum(r.won for r in valid),
                                    len(valid)), n_invalid=len(mr) - len(valid)))
    scored = [m for m in per_model if m.rate.denominator > 0]
    awr = sum(m.rate.rate for m in scored) / len(scored) if scored else 0.0
    valid = [r for r in runs if r.valid]
    per_task: dict[str, float] = {}
    for tid in sorted({r.task_id for r in runs}):
        tv = [r for r in valid if r.task_id == tid]
        per_task[tid] = sum(r.won for r in tv) / len(tv) if tv else 0.0
    return ChooseStageResult(
        split=split, phase=phase, n_options=n, per_model=per_model, awr=awr,
        pooled=rate(sum(r.won for r in valid), len(valid)), fair_share=1 / n if n else 0.0,
        position_bias_index=position_bias_index(runs, n),
        wins_by_site={sid: sum(1 for r in valid if r.chosen_site_id == sid) for sid in site_ids},
        per_task_awr=per_task, runs=runs)


async def run_choose(audit_id: str, sites: list[Site], extractions: dict[str, list[Extraction]], tasks: list[Task],
                     split: Split, phase: Phase, slots: list[ModelSlot],
                     progress_cb: Optional[Callable[[Progress], None]] = None) -> ChooseStageResult:
    """Run every task in `split` x every Latin-square row x every model."""
    site_ids = [s.id for s in sites]
    cards = {s.id: build_option_card(s, extractions.get(s.id, [])) for s in sites}
    square = latin_square(len(site_ids))
    split_tasks = [t for t in tasks if t.split == split]
    jobs = [(slot, t, rot, [site_ids[i] for i in square[rot]])
            for t in split_tasks for rot in range(len(square)) for slot in slots]
    total, done, invalid = len(jobs), 0, 0
    lock = asyncio.Lock()

    async def wrapped(slot, t, rot, order):
        nonlocal done, invalid
        r = await _one_run(audit_id, slot, t, split, phase, rot, order, cards)
        async with lock:
            done += 1
            invalid += 0 if r.valid else 1
            if progress_cb:
                st = gateway.stats()
                progress_cb(Progress(stage=f"choose ({split})", done=done, total=total,
                                     cache_hits=st.get("cache_hits", 0), invalid=invalid,
                                     current=f"{slot} · {t.id} · rot {rot}",
                                     provider_status=st.get("provider_status", {})))
        return r

    runs = await asyncio.gather(*(wrapped(*j) for j in jobs))
    return summarize(list(runs), split, phase, site_ids)
