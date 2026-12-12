"""AgentRank Score, Funnel Yield and before/after comparison (FR-13.1 - FR-13.3, FR-12.2 - FR-12.3)."""
from __future__ import annotations

from typing import Optional

from src.schemas import DEFAULT_WEIGHTS, AgentRankScore, AuditResult, Rate, StageComparison, VerifyResult
from src.stats import fisher_p, sign_test, suggested_runs

STAGES = ["search", "fetch", "read", "choose", "act"]


def stage_rates(audit: AuditResult) -> dict[str, Optional[Rate]]:
    cv = audit.choose_verification
    return {
        "search": audit.search.found if audit.search else None,
        "fetch": audit.fetch.fetch if audit.fetch else None,
        "read": audit.read.coverage if audit.read else None,
        "choose": cv.pooled if cv and cv.pooled.denominator > 0 else None,
        "act": audit.act.completion if audit.act and audit.act.completion.denominator > 0 else None,
    }


def stage_scores(audit: AuditResult) -> dict[str, Optional[float]]:
    """0-100 per stage; None = not measured (D12)."""
    out: dict[str, Optional[float]] = {s: None for s in STAGES}
    if audit.search:
        k = audit.search.k
        mr = audit.search.mean_rank
        rank_factor = (k - mr + 1) / k if mr is not None else 0.0
        out["search"] = 100 * audit.search.found.rate * max(0.0, min(1.0, rank_factor))
    if audit.fetch:
        out["fetch"] = 100 * audit.fetch.fetch.rate
    if audit.read:
        out["read"] = 100 * audit.read.coverage.rate
    cv = audit.choose_verification
    if cv and cv.pooled.denominator > 0 and cv.fair_share > 0:
        out["choose"] = min(100.0, 50 * cv.awr / cv.fair_share)
    if audit.act and audit.act.completion.denominator > 0:
        out["act"] = 100 * audit.act.completion.rate
    return out


def agentrank_score(audit: AuditResult, weights: Optional[dict[str, float]] = None) -> AgentRankScore:
    weights = weights or DEFAULT_WEIGHTS
    scores = stage_scores(audit)
    rates = stage_rates(audit)
    measured = [s for s in STAGES if scores[s] is not None]
    wsum = sum(weights.get(s, 0.0) for s in measured)
    used = {s: weights.get(s, 0.0) / wsum for s in measured} if wsum > 0 else {}
    total = sum(used[s] * scores[s] for s in measured) if used else 0.0
    y = 1.0 if measured else 0.0
    for s in measured:
        y *= rates[s].rate if rates[s] else 1.0
    return AgentRankScore(stage_scores=scores, weights_used=used, score=round(total, 1), funnel_yield=y,
                          stage_rates=rates)


def _comparison(stage: str, b: Rate, a: Rate, held_out: bool = False) -> StageComparison:
    p = fisher_p(b.numerator, b.denominator, a.numerator, a.denominator)
    sig = p < 0.05
    return StageComparison(stage=stage, before=b, after=a, delta_pp=round(100 * (a.rate - b.rate), 1),
                           p_value=p, significant=sig, label="significant" if sig else "not yet conclusive",
                           suggested_runs=None if sig else suggested_runs(b.rate, a.rate), held_out=held_out)


def compare(before: AuditResult, after: AuditResult) -> VerifyResult:
    """Stage-by-stage before vs after. Choose uses the held-out verification split. resolved_codes: filled by pipeline."""
    rb, ra = stage_rates(before), stage_rates(after)
    comps = [_comparison(s, rb[s], ra[s], held_out=(s == "choose")) for s in STAGES
             if rb[s] is not None and ra[s] is not None]
    sb = before.score or agentrank_score(before)
    sa = after.score or agentrank_score(after)
    imp = worse = 0
    sp = 1.0
    total = 0
    if before.choose_verification and after.choose_verification:
        pb, pa = before.choose_verification.per_task_awr, after.choose_verification.per_task_awr
        imp, worse, sp = sign_test(pb, pa)
        total = len(set(pb) & set(pa))
    return VerifyResult(audit_before_id=before.audit_id, audit_after_id=after.audit_id, comparisons=comps,
                        score_before=sb.score, score_after=sa.score, yield_before=sb.funnel_yield,
                        yield_after=sa.funnel_yield, choose_tasks_improved=imp, choose_tasks_worse=worse,
                        choose_tasks_total=total, choose_sign_test_p=sp)
