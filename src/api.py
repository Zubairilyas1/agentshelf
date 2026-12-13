"""FastAPI layer over src/pipeline.py for the React website (web/).

Run:  uvicorn src.api:app --port 8000 --reload        (React dev server on http://localhost:5173)
Docs: http://localhost:8000/docs  (OpenAPI 3.1, every response is a src/schemas.py model)

Long work (audit, verify) runs as a background job: POST returns {job_id}; follow progress with
GET /api/jobs/{job_id}/events (Server-Sent Events) or poll GET /api/jobs/{job_id}.
"""
from __future__ import annotations

import asyncio
import importlib
import json
import logging
import os
import uuid
from typing import Any, Literal, Optional

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response, StreamingResponse
from pydantic import BaseModel, Field

from src import gateway, mock, pipeline
from src.schemas import (AuditResult, Extraction, FactSheet, FixPack, GuardReport, Progress, Reason, Site, Stage,
                         Task, Template, VerifyResult)

logger = logging.getLogger(__name__)

app = FastAPI(title="AgentRank Lab API", version="0.1.0",
              description="Crash-test for agent traffic. Simulation-based estimates over fictional Lab sites.")
app.add_middleware(CORSMiddleware, allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
                   allow_methods=["*"], allow_headers=["*"])


# ---------------- response models (API-only, wrap schemas) ----------------
class Health(BaseModel):
    ok: bool = True
    slots: list[str]
    provider_status: dict[str, str]
    cache_only: bool
    llm_calls: int
    cache_hits: int


class LabInfo(BaseModel):
    sites: list[Site]
    template: Template
    diagnosis_tasks: list[Task]
    verification_task_count: int       # held-out tasks are hidden until Verify


class Estimate(BaseModel):
    llm_calls: int
    usd: float
    slots: list[str]


class Job(BaseModel):
    job_id: str
    kind: Literal["audit", "verify"]
    status: Literal["queued", "running", "done", "failed"] = "queued"
    progress: Optional[Progress] = None
    audit_id: Optional[str] = None        # result audit id when done
    error: Optional[str] = None


class StartAudit(BaseModel):
    stages: Optional[list[Stage]] = None
    template: str = "clinic"


class FixPackResponse(BaseModel):
    reasons: list[Reason]
    fix_pack: FixPack


class Approve(BaseModel):
    approved: bool = True


class NewFact(BaseModel):
    attribute: str
    value: str
    unit: Optional[str] = None
    note: str = ""


class GuardScan(BaseModel):
    text: str
    context: Literal["imported", "generated"] = "generated"


class Settings(BaseModel):
    cache_only: bool


class State(BaseModel):
    """Everything the dashboard needs in one call (latest saved results)."""
    audit_before: Optional[AuditResult] = None
    audit_after: Optional[AuditResult] = None
    reasons: list[Reason] = Field(default_factory=list)
    fix_pack: Optional[FixPack] = None
    fact_sheet: Optional[FactSheet] = None
    verify: Optional[VerifyResult] = None


# ---------------- jobs ----------------
_JOBS: dict[str, Job] = {}
_TASKS: set[asyncio.Task] = set()


def _start_job(kind: Literal["audit", "verify"], coro_factory) -> Job:
    job = Job(job_id=uuid.uuid4().hex[:12], kind=kind)
    _JOBS[job.job_id] = job

    def on_progress(p: Progress) -> None:
        job.progress = p

    async def runner() -> None:
        job.status = "running"
        try:
            job.audit_id = await coro_factory(on_progress)
            job.status = "done"
        except Exception as e:  # noqa: BLE001 - surfaced to the UI
            logger.exception("job %s failed", job.job_id)
            job.status, job.error = "failed", f"{type(e).__name__}: {e}"

    t = asyncio.create_task(runner())
    _TASKS.add(t)
    t.add_done_callback(_TASKS.discard)
    return job


def _job(job_id: str) -> Job:
    if job_id not in _JOBS:
        raise HTTPException(404, "unknown job")
    return _JOBS[job_id]


def _audit(audit_id: str) -> AuditResult:
    a = pipeline.load(audit_id, "audit", AuditResult)
    if a is None:
        raise HTTPException(404, f"audit {audit_id} not found")
    return a


def _fact_sheet(audit_id: Optional[str] = None) -> FactSheet:
    if audit_id:
        fs = pipeline.load(audit_id, "fact_sheet", FactSheet)
        if fs:
            return fs
    return pipeline.owner_fact_sheet()


def _factsheet_mod():
    try:
        return importlib.import_module("src.factsheet")
    except ImportError as e:
        raise HTTPException(503, "src/factsheet.py not available") from e


# ---------------- endpoints ----------------
@app.get("/api/health", response_model=Health)
def health() -> Health:
    st = gateway.stats()
    return Health(slots=pipeline.default_slots(), provider_status=st.get("provider_status", {}),
                  cache_only=os.getenv("CACHE_ONLY", "0") == "1", llm_calls=st.get("calls", 0),
                  cache_hits=st.get("cache_hits", 0))


@app.get("/api/templates", response_model=list[str])
def templates() -> list[str]:
    """Templates with Lab sites registered (clinic first)."""
    return pipeline.available_templates()


@app.post("/api/settings", response_model=Health)
def settings(s: Settings) -> Health:
    """Demo Mode: cache_only=true -> only cached LLM answers (instant, offline-safe)."""
    os.environ["CACHE_ONLY"] = "1" if s.cache_only else "0"
    return health()


@app.get("/api/lab", response_model=LabInfo)
def lab(phase: Literal["before", "after"] = "before", template: str = "clinic") -> LabInfo:
    try:
        sites, template, tasks = pipeline.load_lab(phase, template)  # type: ignore[assignment]
    except Exception as e:  # noqa: BLE001
        raise HTTPException(503, str(e)) from e
    return LabInfo(sites=sites, template=template, diagnosis_tasks=[t for t in tasks if t.split == "diagnosis"],
                   verification_task_count=sum(t.split == "verification" for t in tasks))


@app.get("/api/estimate", response_model=Estimate)
def estimate(phase: Literal["before", "after"] = "before", template: str = "clinic") -> Estimate:
    try:
        _, tpl, tasks = pipeline.load_lab(phase, template)
    except Exception as e:  # noqa: BLE001
        raise HTTPException(404, str(e)) from e
    template_obj = tpl
    slots = pipeline.default_slots()
    calls, usd = pipeline.estimate_cost(tasks, slots, len(template_obj.fact_schema), phase)
    return Estimate(llm_calls=calls, usd=usd, slots=slots)


@app.post("/api/audits", response_model=Job)
async def start_audit(body: StartAudit) -> Job:
    async def work(cb) -> str:
        a = await pipeline.run_audit("before", body.stages, cb, template_id=body.template)
        return a.audit_id
    return _start_job("audit", work)


@app.get("/api/jobs/{job_id}", response_model=Job)
def job_status(job_id: str) -> Job:
    return _job(job_id)


@app.get("/api/jobs/{job_id}/events")
async def job_events(job_id: str) -> StreamingResponse:
    """SSE stream: one `data: <Job JSON>` event per change, ends when the job is done or failed."""
    job = _job(job_id)

    async def gen():
        last = ""
        while True:
            payload = job.model_dump_json()
            if payload != last:
                last = payload
                yield f"data: {payload}\n\n"
            if job.status in ("done", "failed"):
                break
            await asyncio.sleep(0.5)
    return StreamingResponse(gen(), media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


@app.get("/api/audits/latest", response_model=Optional[AuditResult])
def latest_audit(phase: Literal["before", "after"] = "before") -> Optional[AuditResult]:
    files = sorted(pipeline.RESULTS.glob(f"{phase}-*/audit.json"), key=lambda p: p.stat().st_mtime, reverse=True)
    return AuditResult.model_validate_json(files[0].read_text(encoding="utf-8")) if files else None


@app.get("/api/audits/{audit_id}", response_model=AuditResult)
def get_audit(audit_id: str) -> AuditResult:
    return _audit(audit_id)


@app.get("/api/audits/{audit_id}/extractions", response_model=list[Extraction])
def extractions(audit_id: str, site_id: str = "customer") -> list[Extraction]:
    """Agent-eye view (UI-6): what agents actually read on each page."""
    return pipeline.load_extractions(audit_id).get(site_id, [])


@app.get("/api/audits/{audit_id}/factsheet", response_model=FactSheet)
def get_fact_sheet(audit_id: str) -> FactSheet:
    return _fact_sheet(audit_id)


@app.post("/api/audits/{audit_id}/factsheet/facts", response_model=FactSheet)
def add_fact(audit_id: str, f: NewFact) -> FactSheet:
    fs = _factsheet_mod().add_fact(_fact_sheet(audit_id), f.attribute, f.value, f.unit, "owner", f.note)
    pipeline.save(audit_id, "fact_sheet", fs)
    return fs


@app.post("/api/audits/{audit_id}/factsheet/{fact_id}/confirm", response_model=FactSheet)
def confirm_fact(audit_id: str, fact_id: str) -> FactSheet:
    fs = _factsheet_mod().confirm(_fact_sheet(audit_id), fact_id)
    pipeline.save(audit_id, "fact_sheet", fs)
    return fs


@app.delete("/api/audits/{audit_id}/factsheet/{fact_id}", response_model=FactSheet)
def delete_fact(audit_id: str, fact_id: str) -> FactSheet:
    fs = _factsheet_mod().delete_fact(_fact_sheet(audit_id), fact_id)
    pipeline.save(audit_id, "fact_sheet", fs)
    return fs


@app.get("/api/audits/{audit_id}/reasons", response_model=list[Reason])
def reasons(audit_id: str) -> list[Reason]:
    saved = pipeline.load_reasons(audit_id)
    if saved:
        return saved
    try:
        return importlib.import_module("src.diagnosis").diagnose(_audit(audit_id))
    except ImportError as e:
        raise HTTPException(503, "src/diagnosis.py not available") from e


@app.post("/api/audits/{audit_id}/fixes", response_model=FixPackResponse)
async def generate_fixes(audit_id: str) -> FixPackResponse:
    try:
        rs, pack = await pipeline.build_fix_pack(_audit(audit_id), _fact_sheet(audit_id))
    except RuntimeError as e:
        raise HTTPException(503, str(e)) from e
    return FixPackResponse(reasons=rs, fix_pack=pack)


@app.get("/api/audits/{audit_id}/fixes", response_model=Optional[FixPack])
def get_fixes(audit_id: str) -> Optional[FixPack]:
    return pipeline.load(audit_id, "fix_pack", FixPack)


@app.post("/api/audits/{audit_id}/fixes/{fix_id}/approve", response_model=FixPack)
def approve_fix(audit_id: str, fix_id: str, body: Approve) -> FixPack:
    pack = pipeline.load(audit_id, "fix_pack", FixPack)
    if pack is None:
        raise HTTPException(404, "generate the fix pack first")
    fix = next((f for f in pack.fixes if f.id == fix_id), None)
    if fix is None:
        raise HTTPException(404, "unknown fix")
    if body.approved and not (fix.verifier_passed and fix.guard_passed):
        raise HTTPException(409, "fix failed the Claim Verifier or Integrity Guard and cannot be approved (FR-38)")
    fix.approved = body.approved
    pipeline.save(audit_id, "fix_pack", pack)
    return pack


@app.post("/api/audits/{audit_id}/verify", response_model=Job)
async def start_verify(audit_id: str) -> Job:
    before = _audit(audit_id)
    pack = pipeline.load(audit_id, "fix_pack", FixPack)
    if pack is None or not pack.fixes or not all(f.approved for f in pack.fixes):
        raise HTTPException(409, "approve every fix before Verify")
    fs = _fact_sheet(audit_id)

    async def work(cb) -> str:
        after, _ = await pipeline.verify(before, pack, cb, fs)
        return after.audit_id
    return _start_job("verify", work)


@app.get("/api/audits/{audit_id}/verify", response_model=Optional[VerifyResult])
def get_verify(audit_id: str) -> Optional[VerifyResult]:
    return pipeline.load(audit_id, "verify", VerifyResult)


@app.get("/api/audits/{audit_id}/export")
def export(audit_id: str) -> Response:
    """FR-13.4 JSON report download."""
    _audit(audit_id)
    return Response(pipeline.export_json(audit_id), media_type="application/json",
                    headers={"Content-Disposition": f'attachment; filename="agentrank-{audit_id}.json"'})


def _dashboard_audit() -> Optional[AuditResult]:
    """Newest COMPLETED before-audit. A run cut short (PARTIAL/FAILED, e.g. a provider rate limit) is shown only
    when no completed audit exists, so one bad run does not hide the last good results."""
    files = sorted(pipeline.RESULTS.glob("before-*/audit.json"), key=lambda p: p.stat().st_mtime, reverse=True)
    newest: Optional[AuditResult] = None
    for f in files:
        a = AuditResult.model_validate_json(f.read_text(encoding="utf-8"))
        if a.status == "COMPLETED":
            return a
        newest = newest or a
    return newest


@app.get("/api/state", response_model=State)
def state() -> State:
    """Latest saved results for the dashboard (Demo Mode loads instantly from data/results/)."""
    before = _dashboard_audit()
    if before is None:
        return State()
    v = pipeline.load(before.audit_id, "verify", VerifyResult)
    after = pipeline.load(v.audit_after_id, "audit", AuditResult) if v else None
    return State(audit_before=before, audit_after=after, reasons=pipeline.load_reasons(before.audit_id),
                 fix_pack=pipeline.load(before.audit_id, "fix_pack", FixPack),
                 fact_sheet=pipeline.load(before.audit_id, "fact_sheet", FactSheet), verify=v)


@app.post("/api/guard/scan", response_model=GuardReport)
def guard_scan(body: GuardScan) -> GuardReport:
    """Integrity Guard playground."""
    try:
        fw = importlib.import_module("src.firewall")
    except ImportError as e:
        raise HTTPException(503, "src/firewall.py not available") from e
    return fw.scan_text(body.text, context=body.context)


class LiveCheckRequest(BaseModel):
    url: str


@app.post("/api/live/check")
async def live_check(body: LiveCheckRequest):
    """Passive live check of a public URL (robots.txt, one fetch, structured data, firewall). Never bypasses bot
    protection and never runs Search/Choose/Act on third-party sites."""
    from src.live import LiveCheckResult, live_check as run_live
    try:
        result: LiveCheckResult = await run_live(body.url)
    except ValueError as e:
        raise HTTPException(400, str(e)) from e
    return result


@app.get("/api/mock/state", response_model=State)
def mock_state() -> State:
    """FAKE data for UI development only. The UI must show a MOCK DATA banner when using it."""
    b, a = mock.mock_audit("before"), mock.mock_audit("after")
    return State(audit_before=b, audit_after=a, reasons=mock.mock_reasons(), fix_pack=mock.mock_fix_pack(),
                 fact_sheet=mock.mock_fact_sheet(), verify=mock.mock_verify())


@app.get("/api/openapi-schemas")
def schemas() -> dict[str, Any]:
    """JSON Schemas of every model, for generating TypeScript types (npx openapi-typescript)."""
    return json.loads(json.dumps(app.openapi().get("components", {}).get("schemas", {})))
