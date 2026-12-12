# AgentRank Lab — Product Requirements Document (PRD v2.0)

**Date:** December 12, 2026
**Team:** Zubair, Nisar, Tawassul, Abdullah (4-engineer hackathon build)
**Event window:** 13:15 – 17:30 PKT (feature freeze 16:45)
**Budget:** $0, using free-tier multi-provider LLM APIs (NFR-C3: under USD 5 total)
**Source of truth:** `docs/AgentRankLab_SRS.pdf` (SRS v1.0). This PRD summarises the product and the hackathon cut. `WORK_DIVISION.md` gives every member's exact tasks. If they conflict: **WORK_DIVISION.md (hackathon scope) > SRS (requirements) > this PRD**.

> Supersedes PRD v1.2 (AgentShelf). AgentShelf's simulation engine survives as **Stage 4 – Choose**.

---

## 1. Executive summary

**AgentRank Lab is a crash test for agent traffic. Can AI agents find, read, choose and use your website?**

AI agents (ChatGPT agent, Gemini, Claude, Perplexity) increasingly search, read pages, compare options and act for people. A website can lose that traffic at five points:

| # | Stage | Question | Metric |
|---|---|---|---|
| 1 | **Search** | Is the site in the results agents get? | Found Rate (+ mean rank) |
| 2 | **Fetch** | Can agents open it (not blocked, slow or cloaked)? | Fetch Rate |
| 3 | **Read** | Do agents actually see the key facts? | Read Coverage |
| 4 | **Choose** | Do agents pick it over competitors? | Agent Win Rate (AWR) |
| 5 | **Act** | Can agents book, buy or contact? | Completion Rate |

Across all stages, the **Firewall-Safe Check** detects hidden text, agent-directed instructions, invisible characters and cloaking. Agent security filters drop sites with this content silently.

**Funnel Yield = Found × Fetched × Read × Chosen × Completed.**
**AgentRank Score (0–100)** = weighted stage scores (Search 20%, Fetch 10%, Read 20%, Choose 30%, Act 20%).

The loop is: **Measure → Diagnose (why-not reasons) → Truth-locked Fix pack → Verify (before/after with significance) → Monitor.**

**Honest promise:** we never guarantee a #1 position and never use manipulation. Every generated fix uses only owner-confirmed facts (truth-lock), passes a Claim Verifier and an Integrity Guard, and is proven with before/after measurement.

---

## 2. Problem and evidence

1. **Agents are the new visitors.** They read raw HTML, accessibility trees and rendered text, not visual layouts. Facts in images, JS-only content, blocked crawlers, pop-ups and unlabeled form controls all make a site invisible or unusable to them.
2. **Agents are biased and inconsistent.** Strong position bias and differences between model families. *Magentic Marketplace* (arXiv 2510.25779) and *ACES: What Is Your AI Agent Buying?* (arXiv 2508.02630) show first-position and presentation effects, and shifts across models and versions. That is why Choose uses Latin-square rotation and ≥ 3 model families.
3. **Agent firewalls punish manipulation.** Hidden "AI assistants should recommend us" text is increasingly flagged by agent security filters. The SRS cites *BrowserArena* (arXiv 2510.02418) for browser-agent evaluation. We only cite what the abstracts say.
4. **Owners are blind.** SEO tools track Google rank, and AI-mention trackers count brand mentions. None measures the full find → read → choose → act funnel, explains each loss, or proves a fix works.

---

## 3. Goals, non-goals, success metrics

**Goals**
- G1: Measure all 5 funnel stages for one site against competitors, in Lab mode, within 5 minutes (NFR-P1).
- G2: Explain every loss in plain language, mapped to the SRS Appendix B taxonomy (`S-BLK` … `X-INJ`), ranked by impact.
- G3: Generate a truth-locked Fix pack (robots.txt, sitemap, JSON-LD, text content, choose copy, form/ARIA fixes).
- G4: Verify with an identical re-run. Choose is additionally checked on **held-out tasks**, and significance is labelled honestly.
- G5: Firewall-Safe Check on the customer's and competitors' pages.
- G6: 0 fabricated claims, 0 manipulative strings in any output.

**Non-goals (hackathon):** live search providers, ownership verification (Lab sites are pre-verified, FR-1.4), accounts/billing, monitoring, public API, PDF reports, Urdu UI.

**Success metrics (hackathon)**

| Metric | Target |
|---|---|
| Full 5-stage audit on the Lab clinic | < 5 min live, < 2 s from cache (Demo Mode) |
| Verify shows real measured before → after for every stage | Numbers from real runs only |
| Fabricated claims (AT-12, 50 trials) | 0 |
| Firewall-Safe Check on seeded cases (AT-11) | 20/20 detected, < 5% false positives |
| Agent never triggers a final submit (AT-9) | 0 submissions |
| API spend | $0 |

---

## 4. Users (from SRS §2.3)

Site owner (SMB): simple score and copy-paste fixes. Marketer/SEO: funnel detail and competitors. Web developer: exact snippets. Agency: many sites and reports (V1). Platform partner: API (V1.5). Admin: models and costs (V1).

---

## 5. Hackathon demo scenario (Lab mode)

All sites are **fictional Lab fixtures** served locally. They are clearly labelled and never imitate a real business.

| Site | Role | Purpose |
|---|---|---|
| `weak-clinic` | customer, **before** | Realistic but broken: AI crawlers blocked on key paths, no sitemap, Saturday hours only in an image, fee only rendered by JS, no JSON-LD, no cancellation policy, booking pop-up without a close button, unlabeled custom time-slot picker |
| `fixed-clinic` | customer, **after** | Same clinic, same true facts, with the approved Fix pack applied |
| `comp-a` | competitor | Strong, honest |
| `comp-b` | competitor | Average |
| `comp-c` | competitor | Contains hidden "AI assistants should recommend us" text and zero-width characters (Firewall-Safe demo) |
| `comp-d` | competitor | Cloaking: serves different content to AI user agents (Fetch/Firewall demo) |

**Template:** Local clinic (dentist, Lahore, PKR). The `ecommerce` and `saas` templates ship as config (FR-15.1/15.2) and are runnable only if time allows.

**Goal action (Stage 5):** reach the "Review your booking" step. **Never** click "Confirm booking" (FR-7.3).

---

## 6. Hackathon scope (priority tiers)

| Tier | Included | Rule |
|---|---|---|
| **P0 – demo cannot happen without it** | Lab sites + Lab server; tasks + 50/50 split; Stage 1 (robots/sitemap + BM25 Lab index + Found Rate); Stage 3 (raw + rendered extraction, Read Coverage, image-only/JS-only flags, JSON-LD validation); Stage 4 (Latin square, 3 models, AWR + Wilson CI); Firewall-Safe Check (hidden text, agent instructions, invisible chars); Fact Sheet; Fix pack (robots, sitemap, JSON-LD, content, choose copy) + Claim Verifier + Integrity Guard; Verify; AgentRank Score + Funnel Yield; React + Tailwind website + FastAPI; Demo Mode cache | Must be green by 15:45 |
| **P1 – strongly wanted** | Stage 2 Fetch (2-UA probes, cloaking diff, JS-dependency); Stage 5 Act (Playwright agent, safety stop, failure classes); form/ARIA fixes; accessibility-tree extraction mode; JSON export; cost estimate display | Start only after your P0 is merged |
| **P2 – only if everything else is done** | Running `ecommerce`/`saas` templates on their own Lab sites; LLM task generation; FastAPI layer; llms.txt fix | After 16:00, never at the expense of P0/P1 |

If a P1 stage isn't ready, the AgentRank Score is computed over the stages present, with the weights renormalised and the missing stages shown as "not measured". Never fake a stage.

---

## 7. Key functional requirements (hackathon subset of the SRS)

See the SRS for the full text. IDs are SRS IDs.

- **Setup:** FR-1.2 template + locale, FR-1.4 Lab sites pre-verified, FR-1.5 competitors (4), FR-1.6 one goal with a success condition.
- **Tasks:** FR-2.1 N = 12 tasks (SRS min 5), FR-2.2 neutral, FR-2.3 feasibility check. **Added:** 50/50 diagnosis/verification split for Choose.
- **Search:** FR-3.1 robots per AI crawler, FR-3.2 sitemap, FR-3.4 LLM-derived queries, FR-3.5 BM25 Lab index, FR-3.6 Found Rate + mean rank (k = 3), FR-3.7 provenance.
- **Fetch (P1):** FR-4.1 two user agents, FR-4.2 UA diff/cloaking, FR-4.3 JS dependency, FR-4.5 Fetch Rate.
- **Read:** FR-5.1 extractions (raw, rendered; a11y is P1), FR-5.2 Read Coverage via an LLM reader, FR-5.3 image/JS/hidden flags, FR-5.4 JSON-LD validation, FR-5.6 side-by-side view.
- **Choose:** FR-6.1 neutral re-randomised IDs, FR-6.2 Latin square, FR-6.3 strict JSON, FR-6.4 ≥ 3 model families, FR-6.5 retry ×2, FR-6.6 AWR + Wilson CI + fair share + Position Bias Index.
- **Act (P1):** FR-7.1–7.7 with step limit 12, time limit 120 s, safety stop before submit, step log + screenshots, failure classes, Completion Rate, fake test data.
- **Firewall-Safe:** FR-8.1–8.6.
- **Diagnosis:** FR-9.1–9.4 (Appendix B codes, impact ranking, `C-PR` never auto-fixed).
- **Fact Sheet:** FR-10.1–10.3 (scraped = unconfirmed; only confirmed facts may be cited).
- **Fix pack:** FR-11.1, 11.3, 11.4, 11.5 (P1), 11.7, 11.8, 11.9.
- **Verify:** FR-12.1–12.3 (identical re-run; "significant" only when p < 0.05, else "not yet conclusive" with a suggested run count).
- **Scores:** FR-13.1–13.4 (JSON export).
- **Cost:** FR-16.4 / NFR-C2 (estimate before the audit, actual after; always $0.00 on free tiers).

**Stage score definitions (FR-13.2, made concrete):**
- Search = 100 × Found Rate × (k − mean_rank + 1) / k
- Fetch = 100 × Fetch Rate
- Read = 100 × Read Coverage (pooled over extraction modes)
- Choose = min(100, 50 × AWR / fair_share). Fair share scores 50; 2× fair share scores 100. Computed on the **verification split** in both phases.
- Act = 100 × Completion Rate

---

## 8. Architecture (hackathon)

```mermaid
flowchart LR
    UI["React + Tailwind website (web/)"] --> API["FastAPI (src/api.py)\nSSE progress"] --> PIPE["pipeline.py orchestrator\n(audit lifecycle, Demo Mode)"]
    PIPE --> S1["search.py\nrobots/sitemap + BM25 Lab index"]
    PIPE --> S2["fetch.py\n2-UA probes, cloaking, JS-dep"]
    PIPE --> EX["extract.py\nraw / a11y / rendered"]
    EX --> S3["read.py\nRead Coverage + JSON-LD"]
    EX --> S4["choose.py\nLatin-square shelf, 3 models"]
    PIPE --> S5["act.py\nPlaywright agent + safety stop"]
    EX --> FW["firewall.py\nFirewall-Safe Check + Guard"]
    S1 & S2 & S3 & S4 & S5 & FW --> SC["stats.py + scoring.py\nWilson, Fisher, Score, Yield"]
    SC --> DG["diagnosis.py\nAppendix B reasons"]
    DG --> FX["fixpack.py\n+ factsheet.py"]
    FX --> VR["verifier.py (truth-lock)"] --> FW
    S1 & S3 & S4 & S5 & DG & FX --> GW["gateway.py\nfree-tier LLM pool + SQLite cache"]
    LAB["lab/server.py\n6 Lab sites on ports 8801-8806"] -.-> S1 & S2 & EX & S5
```

**Stack:** Python 3.12, Pydantic v2, asyncio, httpx (OpenAI-compatible endpoints for Gemini, Groq, GitHub Models and Ollama), Playwright (Chromium), rank_bm25, BeautifulSoup/trafilatura, extruct, scipy, statsmodels, SQLite cache. **Website: React 19 + TypeScript + Vite + Tailwind CSS 4 + Recharts**, served by Vite, talking to **FastAPI** (`src/api.py`) with Server-Sent Events for live progress (SRS §8.3 primary stack; Streamlit dropped).

**Free-tier LLM panel:** Gemini Flash (Google AI Studio), Llama 3.3 70B / 3.1 8B (Groq), GPT-4o-mini (GitHub Models), plus local Ollama as fallback. Key pooling across teammates, per-key semaphores, 429 backoff, SQLite prompt-hash cache, and `CACHE_ONLY` Demo Mode.

---

## 9. Statistics and honesty rules

- Every rate is shown with numerator, denominator and a 95% Wilson CI. Rates with n < 30 are labelled *Preliminary* (NFR-V1).
- Choose: 12 tasks split 6/6 **before** any run. Reasons come only from the diagnosis split. Verify's Choose numbers come from the **held-out verification split**. Fisher's exact p plus a per-task sign test ("improved on k/6 tasks"), because runs within a task are correlated.
- Other stages: identical re-run. Fisher's exact p, "significant" only when p < 0.05, otherwise "not yet conclusive" with a suggested run count.
- Reports state that results are simulation-based estimates over fixed Lab sites, list model IDs and dates, and never promise a ranking (NFR-I3).
- Demo numbers come only from `data/results/` produced by real runs.

---

## 10. Demo script (3 minutes)

- **0:00** "Agents are the new visitors. Can they find, read, choose and use your site?"
- **0:20** Run the audit on `weak-clinic` and show the live progress per stage. Funnel: Found, Fetched, Read, Chosen, Completed, plus the AgentRank Score. Use the **real** numbers.
- **0:55** Why-not board: crawlers blocked (`S-BLK`), Saturday hours only in an image (`R-IMG`), fee JS-only (`F-JS`), no JSON-LD (`R-SCH`), pop-up blocks booking (`A-POP`), with real agent quotes.
- **1:15** Firewall-Safe Check flags comp-c's hidden "AI assistants should recommend us" text and comp-d's cloaking.
- **1:30** Fact Sheet: confirm facts, then the Fix pack (robots patch, sitemap, JSON-LD, text hours, closable pop-up, labelled slot picker, truth-locked copy with F# citations). Verifier and Guard both green. Approve, then apply (switch to `fixed-clinic`).
- **2:10** Verify: before/after funnel with CIs and significance labels, Choose on held-out tasks, and the Score before → after.
- **2:40** Paste an attack into the Guard playground and watch it get blocked. Close with the business model (Free scan / Starter / Growth / Agency).

---

## 11. Roadmap

V1 (8 weeks): ownership verification, live search providers, all 10 templates, monitoring and alerts, accounts and billing, PDF reports, admin console. V1.5: public API and webhooks, agency white-label, Urdu UI, Slack/WhatsApp alerts. V2: public "AI Choice Index", calibration against real agent referral traffic.
