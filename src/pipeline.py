"""Audit orchestrator: the ONLY module app.py calls for actions (WORK_DIVISION §4.1, §5).

Stage modules owned by teammates are imported lazily. If one is not merged yet or fails, the stage is recorded as
"not measured" with a note and the audit continues (status PARTIAL). Nothing is ever faked.
"""
from __future__ import annotations

import importlib
import json
import logging
import time
from pathlib import Path
from typing import Callable, Optional, TypeVar

from pydantic import BaseModel

from src import choose, gateway, scoring
from src.schemas import (AuditResult, Extraction, FactSheet, FixPack, Goal, ModelSlot, Phase, Progress, Reason,
                         Site, Stage, Task, Template, VerifyResult, utcnow)

logger = logging.getLogger(__name__)
ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "data" / "results"
SITES_JSON = ROOT / "lab" / "sites.json"
ALL_STAGES: list[Stage] = ["search", "fetch", "read", "choose", "act"]
ProgressCb = Optional[Callable[[Progress], None]]
M = TypeVar("M", bound=BaseModel)


# ---------------- persistence ----------------
def save(audit_id: str, name: str, obj: BaseModel) -> None:
    d = RESULTS / audit_id
    d.mkdir(parents=True, exist_ok=True)
    (d / f"{name}.json").write_text(obj.model_dump_json(indent=2), encoding="utf-8")


def load(audit_id: str, name: str, cls: type[M]) -> Optional[M]:
    p = RESULTS / audit_id / f"{name}.json"
    return cls.model_validate_json(p.read_text(encoding="utf-8")) if p.exists() else None


def latest(name: str, cls: type[M]) -> Optional[M]:
    files = sorted(RESULTS.glob(f"*/{name}.json"), key=lambda p: p.stat().st_mtime, reverse=True)
    return cls.model_validate_json(files[0].read_text(encoding="utf-8")) if files else None


# ---------------- helpers ----------------
def _mod(name: str):
    """Import a teammate's module; None if not merged yet."""
    try:
        return importlib.import_module(name)
    except ImportError as e:
        logger.warning("module %s unavailable: %s", name, e)
        return None


def _emit(cb: ProgressCb, stage: str, done: int, total: int, current: str = "") -> None:
    if cb:
        st = gateway.stats()
        cb(Progress(stage=stage, done=done, total=total, cache_hits=st.get("cache_hits", 0), current=current,
                    provider_status=st.get("provider_status", {})))


def default_slots() -> list[ModelSlot]:
    """Up to 3 cloud families with keys; Ollama only as a fallback (D-gateway)."""
    slots = gateway.available_slots()
    cloud = [s for s in slots if s != "ollama"]
    return (cloud or slots)[:3]


# ---------------- setup ----------------
def load_sites(phase: Phase) -> list[Site]:
    """lab/sites.json entries: {id, role, name, folder, port, variant?}. Customer variant 'after' -> fixed site."""
    entries = json.loads(SITES_JSON.read_text(encoding="utf-8"))
    sites: list[Site] = []
    for e in entries:
        if e["id"] == "customer" and e.get("variant", "before") != phase:
            continue
        sites.append(Site(id=e["id"], role=e.get("role", "competitor"), name=e["name"],
                          base_url=f"http://127.0.0.1:{e['port']}", template=e.get("template", "clinic")))
    sites.sort(key=lambda s: (s.role != "customer", s.id))
    return sites


def load_lab(phase: Phase) -> tuple[list[Site], Template, list[Task]]:
    tasks_mod = _mod("src.tasks")
    if tasks_mod is None:
        raise RuntimeError("src/tasks.py is not merged yet (Tawassul). Use Mock mode in the UI.")
    template: Template = tasks_mod.load_template("clinic")
    tasks: list[Task] = tasks_mod.load_tasks("clinic")
    sites = load_sites(phase)
    goals = template.goal_presets
    for s in sites:
        if s.role == "customer" and not s.goals:
            s.goals = list(goals)
    return sites, template, tasks


def owner_fact_sheet(site_id: str = "customer") -> FactSheet:
    """The demo 'owner' confirms the true facts from lab/facts/customer_true_facts.json."""
    fs_mod = _mod("src.factsheet")
    fs = FactSheet(site_id=site_id)
    if fs_mod is None:
        return fs
    for f in fs_mod.load_owner_facts():
        fs = fs_mod.add_fact(fs, f["attribute"], str(f["value"]), f.get("unit"), "owner", f.get("source_note", ""))
    return fs


def estimate_cost(tasks: list[Task], slots: list[ModelSlot], n_facts: int = 10, phase: Phase = "before",
                  stages: Optional[list[Stage]] = None) -> tuple[int, float]:
    """(LLM calls, USD). Free tiers -> USD 0.00 (NFR-C2)."""
    stages = stages or ALL_STAGES
    n_opts = 5
    choose_tasks = len(tasks) if phase == "before" else len([t for t in tasks if t.split == "verification"])
    calls = 0
    calls += len(tasks) if "search" in stages else 0
    calls += n_facts * 2 if "read" in stages else 0
    calls += choose_tasks * n_opts * len(slots) if "choose" in stages else 0
    calls += 12 * 2 * len(slots) if "act" in stages else 0
    return calls, 0.0


# ---------------- audit ----------------
async def run_audit(phase: Phase, stages: Optional[list[Stage]] = None, progress_cb: ProgressCb = None,
                    fact_sheet: Optional[FactSheet] = None, slots: Optional[list[ModelSlot]] = None) -> AuditResult:
    stages = stages or list(ALL_STAGES)
    slots = slots or default_slots()
    sites, template, tasks = load_lab(phase)
    customer = next(s for s in sites if s.role == "customer")
    audit_id = f"{phase}-{time.strftime('%Y%m%d-%H%M%S')}"
    calls, usd = estimate_cost(tasks, slots, len(template.fact_schema), phase, stages)
    audit = AuditResult(audit_id=audit_id, phase=phase, status="RUNNING", template=template.id,
                        customer_url=customer.base_url, sites=sites, task_ids=[t.id for t in tasks],
                        models=[gateway.model_id(s) for s in slots], cost_estimate_usd=usd)
    audit.notes.append(f"Estimated {calls} LLM calls on free tiers (USD {usd:.2f}). Models: {', '.join(slots)}.")
    if not slots:
        audit.notes.append("No model keys configured: LLM stages cannot run.")
    gateway_start = gateway.stats()
    partial = False

    def note_fail(stage: str, err: Exception) -> None:
        nonlocal partial
        partial = True
        audit.notes.append(f"{stage}: not measured ({type(err).__name__}: {err})")
        logger.exception("stage %s failed", stage)

    # 0. Lab server + extraction (needed by most stages)
    server = _mod("lab.server")
    if server is not None:
        try:
            server.ensure_running()
        except Exception as e:  # noqa: BLE001
            note_fail("lab server", e)
    extractions: dict[str, list[Extraction]] = {}
    extract = _mod("src.extract")
    if extract is None:
        note_fail("extract", ImportError("src/extract.py not merged"))
    else:
        for i, s in enumerate(sites):
            _emit(progress_cb, "extract", i, len(sites), s.name)
            try:
                extractions[s.id] = await extract.extract_site(s)
            except Exception as e:  # noqa: BLE001
                note_fail(f"extract {s.id}", e)
                extractions[s.id] = []
        _emit(progress_cb, "extract", len(sites), len(sites))
    save(audit_id, "extractions", _Extractions(items=extractions))

    async def stage(name: str, module: str, fn):
        mod = _mod(module)
        if mod is None:
            note_fail(name, ImportError(f"{module} not merged"))
            return None
        _emit(progress_cb, name, 0, 1)
        try:
            out = await fn(mod)
            _emit(progress_cb, name, 1, 1)
            return out
        except Exception as e:  # noqa: BLE001
            note_fail(name, e)
            return None

    async def _maybe(x):
        return await x if hasattr(x, "__await__") else x

    # Fetch first (firewall uses its UA diff for cloaking)
    if "fetch" in stages:
        urls = {s: sorted({e.url for e in ex}) for s, ex in extractions.items()}
        rendered = {s: [e for e in ex if e.mode == "rendered"] for s, ex in extractions.items()}
        audit.fetch = await stage("fetch", "src.fetch", lambda m: m.run_fetch(sites, urls, rendered))
    audit.firewall = await stage("firewall", "src.firewall",
                                 lambda m: _maybe(m.run_firewall(extractions, audit.fetch)))
    if "search" in stages:
        audit.search = await stage("search", "src.search", lambda m: m.run_search(sites, tasks, extractions, k=3))
    if "read" in stages:
        fs = fact_sheet or owner_fact_sheet(customer.id)
        audit.read = await stage("read", "src.read",
                                 lambda m: m.run_read(customer, extractions.get(customer.id, []), fs))
    if "choose" in stages and slots:
        try:
            if phase == "before":
                audit.choose_diagnosis = await choose.run_choose(audit_id, sites, extractions, tasks, "diagnosis",
                                                                 phase, slots, progress_cb)
            audit.choose_verification = await choose.run_choose(audit_id, sites, extractions, tasks,
                                                                "verification", phase, slots, progress_cb)
        except Exception as e:  # noqa: BLE001
            note_fail("choose", e)
    if "act" in stages and slots:
        goal: Optional[Goal] = (customer.goals or template.goal_presets or [None])[0]
        if goal is None:
            note_fail("act", ValueError("no goal defined"))
        else:
            audit.act = await stage("act", "src.act",
                                    lambda m: m.run_act(audit_id, customer, goal, tasks, slots, phase, trials=2))

    audit.status = "SCORING"
    audit.score = scoring.agentrank_score(audit, template.weights)
    end = gateway.stats()
    audit.llm_calls = end.get("calls", 0) - gateway_start.get("calls", 0)
    audit.cache_hits = end.get("cache_hits", 0) - gateway_start.get("cache_hits", 0)
    for s, st in end.get("provider_status", {}).items():
        if st.startswith("failed"):
            audit.notes.append(f"{s}: {st} (degraded to remaining models)")
    audit.status = "PARTIAL" if partial else "COMPLETED"
    audit.finished_at = utcnow()
    save(audit_id, "audit", audit)
    return audit


class _Extractions(BaseModel):
    items: dict[str, list[Extraction]]


def load_extractions(audit_id: str) -> dict[str, list[Extraction]]:
    x = load(audit_id, "extractions", _Extractions)
    return x.items if x else {}


# ---------------- fix + verify ----------------
async def build_fix_pack(audit: AuditResult, fs: Optional[FactSheet] = None) -> tuple[list[Reason], FixPack]:
    diag = _mod("src.diagnosis")
    fix = _mod("src.fixpack")
    tasks_mod = _mod("src.tasks")
    if diag is None or fix is None or tasks_mod is None:
        raise RuntimeError("diagnosis/fixpack/tasks not merged yet")
    fs = fs or owner_fact_sheet()
    reasons: list[Reason] = diag.diagnose(audit)
    template = tasks_mod.load_template(audit.template)
    customer = next(s for s in audit.sites if s.role == "customer")
    pack: FixPack = await fix.generate_fix_pack(audit, reasons, fs, template, customer)
    save(audit.audit_id, "reasons", _Reasons(items=reasons))
    save(audit.audit_id, "fix_pack", pack)
    save(audit.audit_id, "fact_sheet", fs)
    return reasons, pack


class _Reasons(BaseModel):
    items: list[Reason]


def load_reasons(audit_id: str) -> list[Reason]:
    x = load(audit_id, "reasons", _Reasons)
    return x.items if x else []


async def verify(before: AuditResult, fix_pack: FixPack, progress_cb: ProgressCb = None,
                 fact_sheet: Optional[FactSheet] = None) -> tuple[AuditResult, VerifyResult]:
    if not fix_pack.fixes or not all(f.approved for f in fix_pack.fixes):
        raise ValueError("Every fix must be approved before Verify (FR-11.9)")
    stages: list[Stage] = [s for s in ALL_STAGES if _measured(before, s)]
    after = await run_audit("after", stages, progress_cb, fact_sheet)
    result = scoring.compare(before, after)
    diag = _mod("src.diagnosis")
    if diag is not None:
        try:
            result.resolved_codes = diag.resolved(diag.diagnose(before), diag.diagnose(after))
        except Exception as e:  # noqa: BLE001
            logger.warning("resolved codes unavailable: %s", e)
    save(after.audit_id, "verify", result)
    save(before.audit_id, "verify", result)
    return after, result


def _measured(audit: AuditResult, stage: Stage) -> bool:
    return {"search": audit.search, "fetch": audit.fetch, "read": audit.read,
            "choose": audit.choose_verification, "act": audit.act}[stage] is not None
