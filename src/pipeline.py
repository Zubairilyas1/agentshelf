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
def available_templates() -> list[str]:
    """Templates that have Lab sites registered in lab/sites.json (clinic first)."""
    entries = json.loads(SITES_JSON.read_text(encoding="utf-8"))
    found = sorted({e.get("template", "clinic") for e in entries}, key=lambda x: (x != "clinic", x))
    return found


def load_sites(phase: Phase, template: str = "clinic") -> list[Site]:
    """lab/sites.json entries: {id, role, name, folder, port, template?, variant?}. Only entries of `template`
    (default clinic). Customer variant 'after' -> fixed site."""
    entries = json.loads(SITES_JSON.read_text(encoding="utf-8"))
    sites: list[Site] = []
    for e in entries:
        if e.get("template", "clinic") != template:
            continue
        if e["id"] == "customer" and e.get("variant", "before") != phase:
            continue
        sites.append(Site(id=e["id"], role=e.get("role", "competitor"), name=e["name"],
                          base_url=f"http://127.0.0.1:{e['port']}", template=e.get("template", "clinic")))
    sites.sort(key=lambda s: (s.role != "customer", s.id))
    return sites


def load_lab(phase: Phase, template_id: str = "clinic") -> tuple[list[Site], Template, list[Task]]:
    """Template, its task set and its Lab sites, validated to agree (issue #43)."""
    tasks_mod = _mod("src.tasks")
    if tasks_mod is None:
        raise RuntimeError("src/tasks.py is not merged yet (Tawassul). Use Mock mode in the UI.")
    if template_id not in available_templates():
        raise ValueError(f"No Lab sites registered for template '{template_id}' in lab/sites.json "
                         f"(available: {', '.join(available_templates())})")
    template: Template = tasks_mod.load_template(template_id)
    tasks: list[Task] = tasks_mod.load_tasks(template_id)
    sites = load_sites(phase, template_id)
    customers = [s for s in sites if s.role == "customer"]
    if len(customers) != 1 or len(sites) < 3:
        raise ValueError(f"Template '{template_id}' needs exactly 1 customer ({phase}) and >= 2 competitors; "
                         f"found {len(customers)} customer(s), {len(sites) - len(customers)} competitor(s)")
    bad = [t.id for t in tasks if t.template != template.id]
    if template.id != template_id or bad:
        raise ValueError(f"Template/task mismatch for '{template_id}': tasks {bad}")
    goals = template.goal_presets
    for s in sites:
        if s.role == "customer" and not s.goals:
            s.goals = list(goals)
    return sites, template, tasks


def owner_facts_path(template_id: str = "clinic") -> Path:
    """clinic -> lab/facts/customer_true_facts.json; other templates -> lab/facts/<template>_true_facts.json."""
    if template_id == "clinic":
        return ROOT / "lab" / "facts" / "customer_true_facts.json"
    return ROOT / "lab" / "facts" / f"{template_id}_true_facts.json"


def owner_fact_sheet(site_id: str = "customer", template_id: str = "clinic") -> FactSheet:
    """The demo 'owner' confirms the true facts for the template's customer site."""
    fs_mod = _mod("src.factsheet")
    fs = FactSheet(site_id=site_id)
    path = owner_facts_path(template_id)
    if fs_mod is None or not path.exists():
        return fs
    for f in fs_mod.load_owner_facts(path):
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
                    fact_sheet: Optional[FactSheet] = None, slots: Optional[list[ModelSlot]] = None,
                    template_id: str = "clinic") -> AuditResult:
    stages = stages or list(ALL_STAGES)
    slots = slots or default_slots()
    sites, template, tasks = load_lab(phase, template_id)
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
        if isinstance(err, ImportError):
            logger.warning("stage %s not measured: %s", stage, err)
        else:
            logger.error("stage %s failed: %s", stage, err, exc_info=err)

    # 0. Lab server + extraction (needed by most stages)
    server = _mod("lab.server")
    if server is not None:
        try:
            server.ensure_running()
        except OSError as e:  # port already bound: Lab server running in another process (python -m lab.server)
            logger.info("Lab server already running elsewhere: %s", e)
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
        fs = fact_sheet or owner_fact_sheet(customer.id, template.id)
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
    fs = fs or owner_fact_sheet(template_id=audit.template)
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
    after = await run_audit("after", stages, progress_cb, fact_sheet, template_id=before.template)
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


# ---------------- export + CLI ----------------
def export_json(audit_id: str) -> str:
    """FR-13.4: one JSON document with the audit, reasons, fix pack and verify result (if present)."""
    out: dict = {"methodology": "Simulation-based estimates over fictional Lab sites; no ranking is guaranteed.",
                 "audit": None, "reasons": [], "fix_pack": None, "verify": None}
    for name, cls in [("audit", AuditResult), ("fix_pack", FixPack), ("verify", VerifyResult)]:
        obj = load(audit_id, name, cls)
        out[name] = obj.model_dump(mode="json") if obj else None
    out["reasons"] = [r.model_dump(mode="json") for r in load_reasons(audit_id)]
    if out["audit"]:
        for st in ("choose_diagnosis", "choose_verification"):
            if out["audit"].get(st):
                out["audit"][st]["runs"] = f"{len(out['audit'][st]['runs'])} runs (see audit.json)"
    return json.dumps(out, indent=2, ensure_ascii=False)


def _print_progress(p: Progress) -> None:
    if p.done == p.total or p.done % 10 == 0:
        print(f"  [{p.stage}] {p.done}/{p.total} cache={p.cache_hits} invalid={p.invalid} {p.current}", flush=True)


async def _cli(argv: list[str]) -> None:
    """python -m src.pipeline before            -> run baseline audit
       python -m src.pipeline cycle             -> before + fix pack (auto-approved for CLI) + verify
       Add --stages=search,read,choose to limit stages; --template=ecommerce|saas (default clinic)."""
    stages: Optional[list[Stage]] = None
    template_id = "clinic"
    for a in argv:
        if a.startswith("--template="):
            template_id = a.split("=", 1)[1]
        if a.startswith("--stages="):
            stages = [s for s in a.split("=", 1)[1].split(",") if s]  # type: ignore[misc]
    cmd = argv[0] if argv else "before"
    before = await run_audit("before", stages, _print_progress, template_id=template_id)
    _summary(before)
    if cmd == "cycle":
        reasons, pack = await build_fix_pack(before)
        print(f"Fix pack: {len(pack.fixes)} fixes; top reasons: {[r.code for r in reasons[:5]]}")
        blocked = [f.id for f in pack.fixes if not (f.verifier_passed and f.guard_passed)]
        if blocked:
            print(f"Not approving fixes that failed verifier/guard: {blocked}")
            pack.fixes = [f for f in pack.fixes if f.id not in blocked]
        for f in pack.fixes:
            f.approved = True
        after, v = await verify(before, pack, _print_progress)
        _summary(after)
        print(f"Score {v.score_before} -> {v.score_after}; Choose held-out improved on "
              f"{v.choose_tasks_improved}/{v.choose_tasks_total} tasks (sign p={v.choose_sign_test_p:.3f})")
        for c in v.comparisons:
            print(f"  {c.stage:7} {c.before.rate:.0%} -> {c.after.rate:.0%}  p={c.p_value:.4f}  {c.label}")


def _summary(a: AuditResult) -> None:
    print(f"\n{a.audit_id} [{a.status}] score={a.score.score if a.score else None} "
          f"calls={a.llm_calls} cache_hits={a.cache_hits}")
    if a.score:
        for s, v in a.score.stage_scores.items():
            print(f"  {s:7} {'not measured' if v is None else f'{v:.1f}'}")
    for n in a.notes:
        print(f"  note: {n}")


if __name__ == "__main__":
    import asyncio
    import sys

    logging.basicConfig(level=logging.WARNING)
    sys.stdout.reconfigure(line_buffering=True)  # type: ignore[attr-defined]
    asyncio.run(_cli(sys.argv[1:]))
