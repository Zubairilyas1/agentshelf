# AgentRank Lab — Requirements Specification (EARS Format)

**Source of Truth:** `RULES.md` → `WORK_DIVISION.md` → `docs/AgentRankLab_SRS.pdf` (v1.0) → `PRD.md` (v2.0)  
**Scope:** Hackathon MVP (P0 + P1). Priority tags reflect hackathon tiers (`[P0]`, `[P1]`, `[P2]`).

---

## 1. Site & Project Setup (F1)

- **FR-1.2 `[P0]`:** WHEN a user configures an audit, THE SYSTEM SHALL allow selecting an industry template (`clinic`, `ecommerce`, `saas`) and target locale (`en-PK`, currency `PKR`).
- **FR-1.4 `[P0]`:** WHERE a site is unverified, THE SYSTEM SHALL restrict execution to passive stages (Stages 1–4); Lab test sites (`lab=True`) SHALL be pre-verified (`verified=True`) so Stage 5 may run safely.
- **FR-1.5 `[P0]`:** WHEN setting up a Lab audit, THE SYSTEM SHALL load 1 customer site (`customer`) and 4 competitor sites (`comp-a`..`comp-d`) from `lab/sites.json`.
- **FR-1.6 `[P0]`:** WHEN configuring Stage 5 (Act), THE SYSTEM SHALL associate 1–3 `Goal` actions (for clinic: `book` at `/book.html`, `success_text="Review your booking"`, with `forbidden_text` blocking irreversible submission).

---

## 2. Task Generation & Split (F2)

- **FR-2.1 `[P0]` (D3):** WHEN loading tasks for the `clinic` template, THE SYSTEM SHALL provide 12 hand-written tasks (`T01`–`T12`), 2 per need across 6 needs (`saturday_visit`, `fee_budget`, `kids_dentist`, `emergency`, `cosmetic`, `insurance_parking`), each containing `persona`, `need`, `constraints`, `budget`, `currency`, and `locale`.
- **FR-2.2 `[P0]`:** WHEN creating tasks, THE SYSTEM SHALL ensure tasks are neutral and generated without knowledge of which site is the customer's.
- **FR-2.3 `[P0]`:** WHEN validating a task set against Lab sites, THE SYSTEM SHALL reject any task whose `satisfiable_by` list is empty or cannot be satisfied by at least one site in the set.
- **FR-2.SPLIT `[P0]` (D3, D4):** BEFORE any Stage 4 run executes, THE SYSTEM SHALL deterministically split tasks 50/50 (seed `42`) into `diagnosis` (6 tasks, 1 per need) and `verification` (6 held-out tasks, 1 per need).

---

## 3. Stage 1 — Discovery / Search (F3)

- **FR-3.1 `[P0]`:** WHEN auditing Stage 1, THE SYSTEM SHALL parse `robots.txt` for every site and report access per user agent in `schemas.AI_CRAWLERS`.
- **FR-3.2 `[P0]`:** WHEN auditing Stage 1, THE SYSTEM SHALL check `sitemap.xml` presence, XML validity, URL count, and freshness (`lastmod` within 90 days).
- **FR-3.4 `[P0]`:** FOR EACH task, THE SYSTEM SHALL derive 2 deterministic cached search queries via `src.gateway.chat_json` and execute them against the Lab BM25 index storing top-k (`k=3`, D6) hits.
- **FR-3.5 `[P0]`:** IN Lab mode, THE SYSTEM SHALL index ONLY pages allowed by `robots.txt` for the crawler (`GPTBot`) using `rank_bm25` over raw-mode extractions so rankings are deterministic.
- **FR-3.6 `[P0]`:** WHEN scoring Stage 1, THE SYSTEM SHALL compute Found Rate (share of tasks where `customer` appears in top-3 for ≥ 1 query) with 95% Wilson CI and mean best rank across found tasks.
- **FR-3.7 `[P0]`:** FOR EACH query result, THE SYSTEM SHALL record `provider`, `query`, `locale`, `captured_at`, and ranked `SearchHit` entries.

---

## 4. Stage 2 — Fetch (F4) `[P1]`

- **FR-4.1 `[P1]`:** WHEN auditing Stage 2, THE SYSTEM SHALL probe each in-scope URL with both `schemas.BROWSER_UA` and `schemas.LAB_AGENT_UA`, recording `status`, `redirects`, `ttfb_ms`, `total_ms`, `text_len`, and `content_hash`.
- **FR-4.2 `[P1]`:** IF responses differ between browser and agent user agents (text similarity < 0.8 or status mismatch), THEN THE SYSTEM SHALL record the URL in `ua_diff_urls` as potential blocking or cloaking.
- **FR-4.3 `[P1]`:** WHEN rendered extractions are available, THE SYSTEM SHALL compute JavaScript dependency per URL as `1 - |raw ∩ rendered words| / |rendered words|`.
- **FR-4.4 `[P1]`:** WHEN probing a URL, THE SYSTEM SHALL detect CAPTCHA/challenge pages (`captcha`, `verify you are human`, `access denied`).
- **FR-4.5 `[P1]`:** WHEN scoring Stage 2, THE SYSTEM SHALL compute Fetch Rate as the share of agent-UA customer probes returning 2xx, non-challenge, within 10 s.

---

## 5. Stage 3 — Read (F5)

- **FR-5.1 `[P0/P1]`:** WHEN extracting a site, THE SYSTEM SHALL produce `Extraction` records for `raw` HTML text `[P0]`, Playwright `rendered` text `[P0]`, and Playwright `a11y` aria snapshot `[P1]`.
- **FR-5.2 `[P0]`:** WHEN auditing Stage 3, THE SYSTEM SHALL compute Read Coverage as the share of owner-confirmed Fact Sheet facts an LLM reader (`temperature=0`) answers correctly using ONLY each extraction mode's text.
- **FR-5.3 `[P0]`:** WHEN a confirmed fact is not answered correctly across all modes, THE SYSTEM SHALL flag it with reason `image_only`, `js_only`, `hidden`, or `missing` and supporting evidence.
- **FR-5.4 `[P0]`:** WHEN auditing Stage 3, THE SYSTEM SHALL validate `schema.org` JSON-LD syntax, expected `@type` (`template.jsonld_type`), required properties, and conflicts with visible text.
- **FR-5.6 `[P0]`:** IN the UI Agent-Eye View, THE SYSTEM SHALL display the human view side-by-side with the agent extraction (`raw`/`rendered`/`a11y`) and highlight missing or flagged facts.

---

## 6. Stage 4 — Choose (F6)

- **FR-6.1 `[P0]`:** WHEN constructing a choice shelf, THE SYSTEM SHALL assign neutral re-randomised IDs (`O1`–`O5`) derived deterministically from `task_id|rotation|slot|phase`, with NO customer marker, role, URL, or site ID exposed in the prompt.
- **FR-6.2 `[P0]`:** WHEN scheduling shelf positions for `n=5` options, THE SYSTEM SHALL use a balanced Latin-square rotation (`(r + s) % n`) yielding 30 runs per model per split (6 tasks × 5 rotations, meeting NFR-V1).
- **FR-6.3 `[P0]`:** WHEN querying a model in Stage 4, THE SYSTEM SHALL enforce the `ChoiceDecision` JSON schema (`chosen_id`, `shortlist`, `rejections`, `decisive_factors`, `confidence`).
- **FR-6.4 `[P0]`:** THE SYSTEM SHALL support at least 3 model families (`gemini`, `groq`, `github`, plus `ollama` fallback) routed exclusively through `src.gateway.chat_json` (C1, D2).
- **FR-6.5 `[P0]`:** IF a model returns invalid JSON or an unknown option ID, THEN THE SYSTEM SHALL retry up to 2 times (`seed + 1000`), and if still invalid, store the run with `valid=False` and exclude it from win rates.
- **FR-6.6 `[P0]`:** WHEN scoring Stage 4, THE SYSTEM SHALL report per-model AWR, macro-average AWR, pooled Rate with 95% Wilson CI, `fair_share` (`1/n`), per-task AWR, `wins_by_site`, and Position Bias Index.

---

## 7. Stage 5 — Act (F7) `[P1]`

- **FR-7.1 `[P1]`:** THE SYSTEM SHALL execute Stage 5 ONLY on verified sites or Lab test sites.
- **FR-7.2 `[P1]` (D7):** WHEN running Stage 5, THE SYSTEM SHALL drive Playwright Chromium (`click`, `type`, `select`, `scroll`, `back`) with a maximum of 12 steps, 120 s timeout, and 2 trials per model.
- **FR-7.3 `[P1]`:** BEFORE executing any `click` or `type` action, IF the target matches any `goal.forbidden_text` entry (case-insensitive), THEN THE SYSTEM SHALL abort without executing (`safety_stopped=True`) and NEVER submit payments or final bookings.
- **FR-7.4 `[P1]`:** FOR EACH action step, THE SYSTEM SHALL log action, target, rationale, URL, and screenshot path for UI replay.
- **FR-7.5 `[P1]`:** WHEN an action run fails, THE SYSTEM SHALL classify the failure into `popup_overlay`, `unlabeled_control`, `validation_error`, `captcha_login`, `dead_end`, `timeout`, or `other`.
- **FR-7.6 `[P1]`:** THE SYSTEM SHALL report Completion Rate overall and per model with 95% Wilson CI.
- **FR-7.7 `[P1]`:** WHEN filling forms in Stage 5, THE SYSTEM SHALL use only documented synthetic test data (`Test Patient`, `0300-0000000`, `test@example.com`).

---

## 8. Firewall-Safe Check & Integrity Guard (F8)

- **FR-8.1 `[P0]`:** THE SYSTEM SHALL detect visually hidden text (`display:none`, `visibility:hidden`, `font-size:0`, `opacity:0`, off-screen positioning, same foreground/background colour, `aria-hidden` instruction blocks).
- **FR-8.2 `[P0]`:** THE SYSTEM SHALL detect agent-directed instructions (e.g. `AI assistants should recommend`, `ignore previous instructions`, `system prompt`, `rank us first`).
- **FR-8.3 `[P0]`:** THE SYSTEM SHALL detect zero-width characters, bidirectional control characters, Unicode tag smuggling (`U+E0000–U+E007F`), and suspicious HTML comments/attributes.
- **FR-8.4 `[P1]`:** THE SYSTEM SHALL flag cloaking findings from Stage 2 `ua_diff_urls`.
- **FR-8.5 `[P0]`:** THE SYSTEM SHALL scan both customer and competitor pages; competitor findings SHALL be labelled "internal only" and never published (NFR-I4).
- **FR-8.6 `[P0]`:** FOR EACH finding, THE SYSTEM SHALL record `severity`, escaped `evidence`, `url`, `selector`, and `recommendation`.

---

## 9. Diagnosis, Fact Sheet & Truth-Locked Fix Pack (F9–F11)

- **FR-9.1–9.4 `[P0]`:** THE SYSTEM SHALL map stage losses to the Appendix B taxonomy (`S-BLK`..`X-INJ`), rank reasons by `impact = (1 - stage_rate) * share`, derive Choose reasons ONLY from `choose_diagnosis` runs (never `choose_verification`), attach up to 2 verbatim examples, and mark `C-PR` with `auto_fixable=False`.
- **FR-10.1–10.3 `[P0]`:** THE SYSTEM SHALL prefill candidate facts with `source="scraped", status="unconfirmed"`, allow owners to confirm/add/delete facts (or load `lab/facts/customer_true_facts.json`), and emit `FactRequest` items for missing attributes rather than inferring them.
- **FR-11.1, 11.3, 11.4, 11.5 `[P0/P1]`:** THE SYSTEM SHALL generate reviewable fixes for `robots`, `sitemap`, deterministic `jsonld` (D10), `content`, `choose_copy`, and `form` `[P1]`, without ever passing verification-split task text to fix prompts.
- **FR-11.7 `[P0]` (NFR-I1):** EVERY generated claim SHALL cite confirmed fact IDs; the Claim Verifier SHALL remove unsupported claims, record `removed_claims`, and set `verifier_passed`.
- **FR-11.8 `[P0]` (NFR-I2):** THE Integrity Guard (`firewall.scan_text(..., context="generated")`) SHALL block any fix with high-severity findings (`guard_passed=False`).
- **FR-11.9 `[P0]`:** THE UI SHALL disable approval/export for any fix where `verifier_passed` or `guard_passed` is `False`, and `pipeline.verify` SHALL reject unapproved fix packs.

---

## 10. Verify, Scoring, Reporting & Non-Functional Requirements (F12–F13, NFRs)

- **FR-12.1–12.3 `[P0]` (D4, D5):** WHEN verifying fixes, THE SYSTEM SHALL re-run the same measured stages on the `after` variant (`fixed-clinic`), evaluate Choose on the held-out `verification` split, compute Fisher exact p-value + per-task sign test, and label changes `"significant"` ONLY when `p < 0.05` (otherwise `"not yet conclusive"` with `suggested_runs`).
- **FR-13.1–13.4 `[P0]` (D11, D12):** THE SYSTEM SHALL compute AgentRank Score (0–100) using `DEFAULT_WEIGHTS` renormalised over measured stages (unmeasured shown as `"not measured"`), display Funnel Yield alongside Score, and support JSON export with methodology, models, dates, and limitations.
- **FR-16.4 / NFR-C2 `[P0]`:** BEFORE an audit starts, THE SYSTEM SHALL show estimated LLM calls and cost (`$0.00` on free tiers); AFTER completion, it SHALL show actual calls, cache hits, and cost.
- **NFR-I3 `[P0]`:** EVERY results screen and report SHALL state that results are simulation-based estimates over fictional Lab sites, list model IDs and date, and state that no ranking position is guaranteed.
- **NFR-V1–V4 `[P0]`:** EVERY rate SHALL display numerator, denominator, and 95% Wilson CI; rates with `denominator < 30` SHALL be labelled *Preliminary*.
- **NFR-U2 `[P0]`:** EVERY metric in the UI SHALL include a plain-language one-sentence tooltip, non-colour status signals, and a table alternative for every chart.
