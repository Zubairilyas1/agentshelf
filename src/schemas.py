"""AgentRank Lab shared contracts. FROZEN at 13:35. Only Zubair edits (via PR); others request changes in team chat."""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Literal, Optional

from pydantic import BaseModel, Field

# ---------------- Enums ----------------
Stage = Literal["search", "fetch", "read", "choose", "act"]
Phase = Literal["before", "after"]
Split = Literal["diagnosis", "verification"]
ModelSlot = Literal["gemini", "groq", "github", "ollama"]
SiteRole = Literal["customer", "competitor"]
TemplateId = Literal["clinic", "ecommerce", "saas"]
FactSource = Literal["scraped", "owner", "document"]
FactStatus = Literal["unconfirmed", "confirmed"]
ExtractionMode = Literal["raw", "a11y", "rendered"]
ReasonCode = Literal[
    "S-BLK", "S-IDX", "S-RNK", "F-ERR", "F-JS", "F-WALL", "R-IMG", "R-HID", "R-SCH",
    "C-MA", "C-PV", "C-PW", "C-FIT", "C-TR", "C-PR", "A-POP", "A-CTL", "A-VAL", "A-CAP", "X-INJ",
]
FindingRule = Literal["hidden_text", "agent_instruction", "invisible_chars", "suspicious_html",
                      "cloaking", "gibberish", "spam"]
Severity = Literal["high", "medium", "low"]          # high = blocks export of generated content
FailureClass = Literal["popup_overlay", "unlabeled_control", "validation_error", "captcha_login",
                       "dead_end", "timeout", "other"]
FixKind = Literal["robots", "sitemap", "jsonld", "content", "choose_copy", "form", "llms_txt"]
AuditStatus = Literal["DRAFT", "QUEUED", "RUNNING", "SCORING", "PARTIAL", "COMPLETED", "FAILED", "CANCELLED"]

AI_CRAWLERS: list[str] = ["GPTBot", "OAI-SearchBot", "ChatGPT-User", "ClaudeBot", "Claude-User",
                          "PerplexityBot", "Google-Extended", "CCBot"]
LAB_AGENT_UA = "Mozilla/5.0 AppleWebKit/537.36 (KHTML, like Gecko; compatible; GPTBot/1.2; +https://openai.com/gptbot)"
BROWSER_UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
              "(KHTML, like Gecko) Chrome/131.0 Safari/537.36")
DEFAULT_WEIGHTS: dict[str, float] = {"search": 0.20, "fetch": 0.10, "read": 0.20, "choose": 0.30, "act": 0.20}


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Rate(BaseModel):
    numerator: int
    denominator: int
    rate: float
    ci_low: float
    ci_high: float
    preliminary: bool = False                 # denominator < 30


# ---------------- Setup ----------------
class Goal(BaseModel):
    id: str                                   # "book"
    name: str                                 # "Reach booking review step"
    start_path: str                           # "/book.html"
    success_text: Optional[str] = None        # "Review your booking"
    success_url_pattern: Optional[str] = None
    forbidden_text: list[str] = Field(default_factory=lambda: ["confirm booking", "pay now", "place order", "submit payment"])


class Site(BaseModel):
    id: str                                   # "customer", "comp-a" .. "comp-d"
    role: SiteRole
    name: str
    base_url: str                             # "http://127.0.0.1:8801"
    template: TemplateId = "clinic"
    locale: str = "en-PK"
    verified: bool = True                     # Lab sites are pre-verified (FR-1.4)
    lab: bool = True
    goals: list[Goal] = Field(default_factory=list)


class FactField(BaseModel):
    attribute: str                            # snake_case, e.g. "saturday_hours"
    question: str                             # "What are the clinic's Saturday opening hours?"
    unit: Optional[str] = None
    required: bool = True


class Template(BaseModel):
    id: TemplateId
    name: str
    jsonld_type: str                          # "Dentist" / "Product" / "SoftwareApplication"
    fact_schema: list[FactField]
    task_hint: str                            # one paragraph used by the optional LLM task generator
    weights: dict[str, float] = Field(default_factory=lambda: dict(DEFAULT_WEIGHTS))
    goal_presets: list[Goal] = Field(default_factory=list)


class Fact(BaseModel):
    id: str                                   # "F1"
    site_id: str
    attribute: str
    value: str
    unit: Optional[str] = None
    source: FactSource
    status: FactStatus = "unconfirmed"        # only "confirmed" may be cited (SRS 6.3)
    source_note: str = ""
    version: int = 1


class FactSheet(BaseModel):
    site_id: str
    version: int = 1
    facts: list[Fact] = Field(default_factory=list)

    def by_id(self) -> dict[str, Fact]:
        return {f.id: f for f in self.facts}

    def confirmed(self) -> list[Fact]:
        return [f for f in self.facts if f.status == "confirmed"]


class FactRequest(BaseModel):
    attribute: str
    reason_code: ReasonCode
    question: str
    example: str = ""


class Task(BaseModel):
    id: str                                   # "T01".."T12"
    template: TemplateId
    persona: str
    need: str                                 # stratification key
    constraints: list[str]
    budget: Optional[float] = None
    currency: str = "PKR"
    locale: str = "en-PK"
    split: Optional[Split] = None
    satisfiable_by: list[str] = Field(default_factory=list)   # site ids, checked by hand (FR-2.3)


# ---------------- Stage 1: Search ----------------
class CrawlAccess(BaseModel):
    site_id: str
    robots_present: bool
    allowed_home: dict[str, bool]             # crawler -> "/" allowed
    blocked_paths: dict[str, list[str]]       # crawler -> disallowed paths that exist on the site
    sitemap_present: bool
    sitemap_valid: bool
    sitemap_url_count: int = 0
    sitemap_fresh: bool = False               # any lastmod within 90 days


class SearchHit(BaseModel):
    rank: int                                 # 1-based
    url: str
    site_id: str
    title: str = ""
    snippet: str = ""
    score: float = 0.0


class SearchQueryResult(BaseModel):
    task_id: str
    query: str
    provider: str = "lab-bm25"
    locale: str = "en-PK"
    captured_at: datetime = Field(default_factory=utcnow)
    hits: list[SearchHit]


class SearchStageResult(BaseModel):
    site_id: str                              # customer
    k: int = 3
    found: Rate                               # tasks where customer in top-k for >= 1 query
    mean_rank: Optional[float] = None         # best rank per found task, averaged
    per_task_found: dict[str, bool]
    queries: list[SearchQueryResult]
    crawl: list[CrawlAccess]                  # all sites


# ---------------- Stage 2: Fetch ----------------
class FetchProbe(BaseModel):
    site_id: str
    url: str
    ua_label: Literal["browser", "agent"]
    status: int                               # 0 = network error
    redirects: int = 0
    ttfb_ms: int = 0
    total_ms: int = 0
    challenge: bool = False
    text_len: int = 0
    content_hash: str = ""
    error: Optional[str] = None


class FetchStageResult(BaseModel):
    site_id: str                              # customer
    fetch: Rate                               # agent-UA probes of customer pages that succeeded
    probes: list[FetchProbe]                  # all sites
    ua_diff_urls: list[str] = Field(default_factory=list)          # possible cloaking (FR-4.2)
    js_dependency: dict[str, float] = Field(default_factory=dict)  # url -> share of rendered text missing from raw


# ---------------- Stage 3: Read ----------------
class Extraction(BaseModel):
    site_id: str
    url: str
    mode: ExtractionMode
    text: str
    html: str = ""                            # raw HTML (mode "raw" only), used by firewall + read flags
    captured_at: datetime = Field(default_factory=utcnow)


class ReadCheck(BaseModel):
    site_id: str
    fact_id: str
    mode: ExtractionMode
    answered_correctly: bool
    answer: str


class FlaggedFact(BaseModel):
    fact_id: str
    reason: Literal["image_only", "js_only", "hidden", "missing"]
    evidence: str


class JsonLdReport(BaseModel):
    site_id: str
    present: bool
    valid: bool
    types: list[str] = Field(default_factory=list)
    missing_props: list[str] = Field(default_factory=list)
    conflicts: list[str] = Field(default_factory=list)   # JSON-LD value disagrees with visible text


class ReadStageResult(BaseModel):
    site_id: str
    coverage: Rate                            # pooled over modes
    coverage_by_mode: dict[str, Rate]
    checks: list[ReadCheck]
    flagged: list[FlaggedFact]
    jsonld: JsonLdReport


# ---------------- Stage 4: Choose ----------------
class Rejection(BaseModel):
    id: str                                   # neutral "O1".."On"
    reasons: list[str]


class ChoiceDecision(BaseModel):
    chosen_id: str                            # neutral id
    shortlist: list[str] = Field(default_factory=list)
    rejections: list[Rejection] = Field(default_factory=list)
    decisive_factors: list[str] = Field(default_factory=list)
    confidence: float = Field(ge=0.0, le=1.0)


class ChoiceRun(BaseModel):
    id: str
    audit_id: str
    model: ModelSlot
    model_id: str
    task_id: str
    split: Split
    phase: Phase
    rotation: int
    seed: int
    temperature: float
    shelf_order: list[str]                    # real site ids, slot 1 first
    id_map: dict[str, str]                    # neutral -> real site id
    customer_slot: int                        # 1-based
    chosen_site_id: Optional[str] = None
    chosen_slot: Optional[int] = None
    decision: Optional[ChoiceDecision] = None
    valid: bool = False
    attempts: int = 1
    latency_ms: int = 0
    cached: bool = False
    error: Optional[str] = None

    @property
    def won(self) -> bool:
        return self.valid and self.chosen_site_id == "customer"


class ModelScore(BaseModel):
    model: ModelSlot
    model_id: str
    rate: Rate                                # wins / valid
    n_invalid: int = 0


class ChooseStageResult(BaseModel):
    split: Split
    phase: Phase
    n_options: int
    per_model: list[ModelScore]
    awr: float                                # macro-average across models
    pooled: Rate
    fair_share: float
    position_bias_index: float                # P(chosen at slot 1) - P(chosen at slot n), all valid runs
    wins_by_site: dict[str, int]
    per_task_awr: dict[str, float]
    runs: list[ChoiceRun]


# ---------------- Stage 5: Act ----------------
class ActionStep(BaseModel):
    n: int
    action: Literal["click", "type", "select", "scroll", "back", "done", "stop"]
    target: str = ""                          # element index/name from the snapshot
    value: Optional[str] = None
    rationale: str = ""
    url: str = ""
    screenshot_path: Optional[str] = None
    error: Optional[str] = None


class ActionRun(BaseModel):
    id: str
    audit_id: str
    site_id: str
    goal_id: str
    task_id: str
    model: ModelSlot
    model_id: str
    phase: Phase
    trial: int
    steps: list[ActionStep]
    success: bool
    safety_stopped: bool = False              # stopped before a forbidden (irreversible) control
    failure_class: Optional[FailureClass] = None
    duration_ms: int = 0


class ActStageResult(BaseModel):
    site_id: str
    goal_id: str
    completion: Rate
    per_model: dict[str, Rate]
    failures: dict[str, int]                  # failure_class -> count
    runs: list[ActionRun]


# ---------------- Firewall-Safe Check / Integrity Guard ----------------
class Finding(BaseModel):
    id: str
    site_id: str                              # "generated" for fix-pack output
    url: str = ""
    rule: FindingRule
    severity: Severity
    evidence: str                             # escaped snippet: invisible chars shown as ​
    selector: str = ""
    recommendation: str = ""


class GuardReport(BaseModel):
    passed: bool                              # False if any high-severity finding
    findings: list[Finding] = Field(default_factory=list)


class FirewallResult(BaseModel):
    findings: list[Finding]
    by_site: dict[str, int]


# ---------------- Diagnosis ----------------
class Reason(BaseModel):
    code: ReasonCode
    stage: Stage | Literal["all"]
    label: str
    count: int
    share: float                              # share of affected runs/checks in its stage
    models: list[str] = Field(default_factory=list)
    examples: list[str] = Field(default_factory=list, max_length=2)   # verbatim quotes / evidence
    impact: float                             # stage drop x share (FR-9.3); sort key
    missing_attributes: list[str] = Field(default_factory=list)
    auto_fixable: bool = True                 # C-PR is False (FR-9.4)
    fix_kind: Optional[FixKind] = None


# ---------------- Fix pack ----------------
class Claim(BaseModel):
    text: str
    fact_ids: list[str] = Field(default_factory=list)
    location: str = ""                        # "title", "hours_block", "summary", ...


class UnsupportedClaim(BaseModel):
    claim: Claim
    reason: str


class Fix(BaseModel):
    id: str
    audit_id: str
    stage: Stage
    kind: FixKind
    title: str
    explanation: str                          # plain-language why
    content: str                              # code/text to copy
    filename: Optional[str] = None            # "robots.txt", "sitemap.xml", "jsonld.json", ...
    claims: list[Claim] = Field(default_factory=list)
    resolves: list[ReasonCode] = Field(default_factory=list)
    removed_claims: list[UnsupportedClaim] = Field(default_factory=list)
    verifier_passed: bool = False
    guard_passed: bool = False
    guard_findings: list[Finding] = Field(default_factory=list)
    approved: bool = False
    applied: bool = False


class FixPack(BaseModel):
    audit_id: str
    site_id: str
    fact_sheet_version: int
    fixes: list[Fix]
    created_at: datetime = Field(default_factory=utcnow)


# ---------------- Scores, audit, verify ----------------
class AgentRankScore(BaseModel):
    stage_scores: dict[str, Optional[float]]  # None = not measured
    weights_used: dict[str, float]            # renormalised over measured stages
    score: float                              # 0-100
    funnel_yield: float                       # product of measured stage rates
    stage_rates: dict[str, Optional[Rate]]


class AuditResult(BaseModel):
    audit_id: str
    phase: Phase
    status: AuditStatus
    template: TemplateId
    customer_url: str
    sites: list[Site]
    task_ids: list[str]
    models: list[str]
    search: Optional[SearchStageResult] = None
    fetch: Optional[FetchStageResult] = None
    read: Optional[ReadStageResult] = None
    choose_diagnosis: Optional[ChooseStageResult] = None      # before-phase only
    choose_verification: Optional[ChooseStageResult] = None   # both phases; used for score
    act: Optional[ActStageResult] = None
    firewall: Optional[FirewallResult] = None
    score: Optional[AgentRankScore] = None
    cost_estimate_usd: float = 0.0
    cost_actual_usd: float = 0.0
    llm_calls: int = 0
    cache_hits: int = 0
    notes: list[str] = Field(default_factory=list)            # e.g. "groq failed: degraded to 2 models"
    started_at: datetime = Field(default_factory=utcnow)
    finished_at: Optional[datetime] = None


class StageComparison(BaseModel):
    stage: Stage
    before: Rate
    after: Rate
    delta_pp: float
    p_value: float
    significant: bool
    label: Literal["significant", "not yet conclusive"]
    suggested_runs: Optional[int] = None
    held_out: bool = False                    # True for choose


class VerifyResult(BaseModel):
    audit_before_id: str
    audit_after_id: str
    comparisons: list[StageComparison]
    score_before: float
    score_after: float
    yield_before: float
    yield_after: float
    resolved_codes: list[ReasonCode] = Field(default_factory=list)
    choose_tasks_improved: int = 0
    choose_tasks_worse: int = 0
    choose_tasks_total: int = 0
    choose_sign_test_p: float = 1.0


# ---------------- Runtime ----------------
class Progress(BaseModel):
    stage: str
    done: int
    total: int
    cache_hits: int = 0
    invalid: int = 0
    current: str = ""
    provider_status: dict[str, str] = Field(default_factory=dict)


class LLMResponse(BaseModel):
    text: str
    parsed: Optional[dict] = None
    provider: ModelSlot
    model_id: str
    cached: bool = False
    latency_ms: int = 0
    attempts: int = 1
