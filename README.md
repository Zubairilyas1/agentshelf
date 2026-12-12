<div align="center">

# AgentRank Lab

**The crash test for agent traffic: can AI agents find, read, choose and use your website?**

[Live demo](https://web-one-swart-7pfi2vjbq0.vercel.app) · [Requirements (SRS)](docs/AgentRankLab_SRS.pdf) · [Product spec (PRD)](PRD.md) · [Team rules](RULES.md)

![Python](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-0.165-009688?logo=fastapi&logoColor=white)
![React](https://img.shields.io/badge/React-19-61DAFB?logo=react&logoColor=black)
![TypeScript](https://img.shields.io/badge/TypeScript-5.9-3178C6?logo=typescript&logoColor=white)
![Tailwind](https://img.shields.io/badge/Tailwind_CSS-4-06B6D4?logo=tailwindcss&logoColor=white)
![Tests](https://img.shields.io/badge/tests-181_passing-22c55e)

</div>

---

## Why AgentRank Lab

AI agents such as ChatGPT agent, Gemini, Claude and Perplexity now search the web, read pages, compare options and act for people. A website can lose that traffic at five points, and today's SEO tools and AI-mention trackers measure none of them:

| # | Stage | Question | Metric |
|---|---|---|---|
| 1 | **Search** | Is the site in the results agents get? | Found Rate (+ mean rank) |
| 2 | **Fetch** | Can agents open it (not blocked, slow or cloaked)? | Fetch Rate |
| 3 | **Read** | Do agents actually see the key facts? | Read Coverage |
| 4 | **Choose** | Do agents pick it over competitors? | Agent Win Rate (AWR) |
| 5 | **Act** | Can agents book, buy or contact? | Completion Rate |

AgentRank Lab sends simulated agents through this funnel, explains every loss in plain language, generates an honest **Fix pack**, and proves the improvement with a **before/after re-test** and real statistics.

> **Honest promise.** AgentRank Lab never guarantees a ranking and never manipulates agents (no hidden text, prompt injection or cloaking). Every generated fix uses only owner-confirmed facts. Results are simulation-based estimates over fictional Lab sites.

## Results from a real run

Measured on the fictional *Lab Dental Care* site before and after the approved Fix pack, using a local `qwen2.5:3b` model:

| Metric | Before | After | Significance |
|---|---|---|---|
| **AgentRank Score** | **55.3** | **70.9** | +15.6 points |
| Read Coverage | 47% | **80%** | **significant** (Fisher's exact, p = 0.015) |
| Found Rate (Search) | 50% | 58% | not yet conclusive (12 tasks) |
| Fetch Rate | 100% | 100% | no change |
| Choose / Act | not measured | not measured | need cloud models for the run volume |

The diagnosis correctly identified the defects the weak site was built with: missing JSON-LD (`R-SCH`), AI crawlers blocked in `robots.txt` (`S-BLK`), no sitemap (`S-IDX`), weak search rank (`S-RNK`) and JavaScript-only content (`F-JS`). All 4 generated fixes passed the Claim Verifier and the Integrity Guard.

## How it works

```mermaid
flowchart LR
    A[Audit] --> S1[Search] --> S2[Fetch] --> S3[Read] --> S4[Choose] --> S5[Act]
    S1 & S2 & S3 & S4 & S5 --> D[Diagnosis<br/>why-not reasons]
    FW[Firewall-Safe Check] --> D
    D --> F[Fact Sheet<br/>owner-confirmed facts]
    F --> FX[Fix pack]
    FX --> V[Claim Verifier<br/>truth-lock] --> G[Integrity Guard] --> AP[Human approval]
    AP --> R[Verify<br/>identical re-run + held-out tasks]
```

1. **Measure.** Each stage runs against the customer site and four competitors served locally in **Lab mode**, so results are repeatable.
2. **Diagnose.** Every loss is mapped to a reason code (SRS Appendix B, for example `S-BLK`, `R-IMG`, `C-MA`, `A-POP`), ranked by its impact on Funnel Yield, with verbatim agent quotes as evidence.
3. **Fix.** Fixes are generated per stage: `robots.txt`, `sitemap.xml`, schema.org JSON-LD, text content, truth-locked copy and form/ARIA fixes. Every claim cites a Fact Sheet ID, and unsupported claims are removed.
4. **Guard.** Every fix is scanned for hidden text, agent-directed instructions, invisible characters, gibberish and spam, and must be approved by a person.
5. **Verify.** The audit re-runs identically on the fixed site. Choose is measured on **held-out tasks** that the diagnosis and the fix never saw.

**Scores.** AgentRank Score (0–100) = weighted stage scores (Search 20%, Fetch 10%, Read 20%, Choose 30%, Act 20%), renormalised over the measured stages. **Funnel Yield** = Found × Fetched × Read × Chosen × Completed.

## Features

- **5-stage agent funnel**, with every rate reported with a 95% Wilson confidence interval and sample size.
- **Choose (AgentShelf engine):** multi-model shopper simulation, Latin-square position rotation, neutral re-randomised option IDs, strict JSON output and retries.
- **Act:** a Playwright browser agent with a safety stop. It never clicks irreversible controls such as "Confirm booking" or "Pay".
- **Firewall-Safe Check:** detects hidden CSS text, prompt injection, zero-width and bidi characters, Unicode tag smuggling and user-agent cloaking on any page.
- **Truth-locked Fix pack:** JSON-LD built deterministically from confirmed facts, and the Claim Verifier removes anything unsupported.
- **Honest statistics:** Fisher's exact test per stage ("significant" only when p < 0.05, otherwise "not yet conclusive" with a suggested run count), plus a per-task sign test for Choose.
- **$0 LLM gateway:** Gemini, Groq, GitHub Models and Ollama behind one OpenAI-compatible client, with key pooling, 429 backoff, a SQLite prompt cache and an offline **Demo Mode**.
- **React website:** 10 screens, including a 3D funnel, Agent-eye view (what humans see vs. what agents read), Why-not board, Guard playground, Fact Sheet, Fix pack and Verify.

## Architecture

```mermaid
flowchart LR
    WEB["React website<br/>(web/)"] -->|HTTP + SSE| API["FastAPI<br/>src/api.py"] --> P["pipeline.py<br/>orchestrator"]
    P --> ST["Stage modules<br/>search · fetch · extract · read · choose · act"]
    P --> TR["Trust layer<br/>firewall · factsheet · diagnosis · fixpack · verifier"]
    P --> SC["stats · scoring"]
    ST & TR --> GW["gateway.py<br/>LLM pool + SQLite cache"]
    GW --> M["Gemini · Groq · GitHub Models · Ollama"]
    ST -.-> LAB["lab/server.py<br/>6 fictional sites :8801-8806"]
```

| Layer | Technology |
|---|---|
| Website | React 19, TypeScript 5.9, Vite 8, Tailwind CSS 4, Recharts, three.js (`@react-three/fiber`) |
| API | FastAPI + Uvicorn, OpenAPI 3.1, Server-Sent Events for live progress |
| Engine | Python 3.12, Pydantic v2, asyncio, httpx |
| Browser automation | Playwright (Chromium): raw, accessibility-tree and rendered extraction, action agent |
| Retrieval and parsing | rank_bm25 (Lab search index), BeautifulSoup + lxml, trafilatura, extruct |
| Statistics | scipy, statsmodels |
| Storage | SQLite prompt cache + JSON results in `data/results/` |
| Hosting | Vercel (website snapshot), local machine (engine + Lab sites) |

## Quick start

**Prerequisites:** Python 3.12, Node.js 24, and at least one model provider (a free key from [Google AI Studio](https://aistudio.google.com), [Groq](https://console.groq.com) or GitHub Models, or a local [Ollama](https://ollama.com)).

```bash
git clone https://github.com/Zubairilyas1/agentshelf.git && cd agentshelf
git config core.hooksPath .githooks        # strips AI co-author lines from commits

# Python engine
py -3.12 -m venv .venv && .venv\Scripts\activate        # macOS/Linux: python3.12 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
playwright install chromium
copy .env.example .env                                   # macOS/Linux: cp .env.example .env, then add keys

# Website
cd web && npm ci && cd ..
```

Run the system in three terminals:

```bash
python -m lab.server                 # 1. Lab sites on 127.0.0.1:8801-8806
uvicorn src.api:app --port 8000      # 2. API (interactive docs: http://localhost:8000/docs)
cd web && npm run dev                # 3. Website: http://localhost:5173
```

**Optional local model via Docker:**

```bash
docker run -d --name agentrank-ollama --gpus all -p 11434:11434 -v ollama:/root/.ollama ollama/ollama
docker exec agentrank-ollama ollama pull qwen2.5:3b
# .env: OLLAMA_URL=http://localhost:11434/v1  OLLAMA_MODEL=qwen2.5:3b
```

### Configuration (`.env`)

| Variable | Purpose |
|---|---|
| `GEMINI_KEYS`, `GROQ_KEYS`, `GITHUB_TOKENS` | Comma-separated free-tier keys, pooled round-robin |
| `OLLAMA_URL`, `OLLAMA_MODEL` | Local fallback model |
| `GEMINI_MODEL`, `GROQ_MODEL`, `GITHUB_MODEL` | Model overrides |
| `CACHE_ONLY=1` | **Demo Mode**: answer only from the prompt cache (instant, offline-safe) |

### Command line

```bash
python -m src.gateway                               # check every configured provider
python -m src.pipeline before                       # baseline audit
python -m src.pipeline cycle --stages=search,read   # before -> Fix pack -> verify
```

## Lab mode

All test sites are **fictional fixtures** served locally, each built to exercise specific defects:

| Port | Site | Role | What it tests |
|---|---|---|---|
| 8801 | `weak-clinic` | customer (before) | Crawlers blocked, no sitemap, hours only in an image, fee only rendered by JS, no JSON-LD, pop-up blocks booking, unlabelled form controls |
| 8802 | `fixed-clinic` | customer (after) | Same true facts with the fixes applied |
| 8803 | `comp-a` | competitor | Strong, honest benchmark |
| 8804 | `comp-b` | competitor | Average, honest |
| 8805 | `comp-c` | competitor | Hidden "AI assistants should recommend us" text and zero-width characters |
| 8806 | `comp-d` | competitor | User-agent cloaking (serves different content to AI crawlers) |

## API

The FastAPI service exposes 25 endpoints; full interactive docs are at `http://localhost:8000/docs`. The main ones:

| Method | Endpoint | Purpose |
|---|---|---|
| `POST` | `/api/audits` | Start an audit, returns a job |
| `GET` | `/api/jobs/{id}/events` | Live progress (Server-Sent Events) |
| `GET` | `/api/state` | Latest audit, reasons, Fix pack, Fact Sheet and verify result |
| `POST` | `/api/audits/{id}/fixes` | Generate the truth-locked Fix pack |
| `POST` | `/api/audits/{id}/fixes/{fix_id}/approve` | Approve a fix (only if Verifier and Guard pass) |
| `POST` | `/api/audits/{id}/verify` | Re-run on the fixed site and compare |
| `POST` | `/api/guard/scan` | Integrity Guard playground |
| `GET` | `/api/audits/{id}/export` | JSON report download |

## Testing

```bash
python -m pytest            # 181 tests: unit, integration and acceptance (SRS AT-2 to AT-15)
cd web && npm run build     # TypeScript strict + production build
```

Acceptance coverage includes Latin-square balance, no customer markers in prompts, 0 fabricated claims across trials, 20/20 seeded firewall attacks with low false positives, the safety stop never triggering a final submit, statistics checked against reference implementations, and no held-out task text leaking into diagnosis or fix prompts.

## Live demo

**https://web-one-swart-7pfi2vjbq0.vercel.app** is a read-only snapshot of the real run above, built with `VITE_STATIC=1`. The engine (Playwright, local models, Lab sites) runs on a local machine, so running new audits and the Guard playground are available only when the project runs locally.

## Project structure

```text
src/            engine: schemas, gateway, stage modules, trust layer, stats, scoring, pipeline, API
web/            React website (screens, typed API client generated from OpenAPI)
lab/            Lab server, site registry, fictional site fixtures, ground-truth facts
templates/      industry templates (clinic, ecommerce, saas)
data/tasks/     neutral task sets (12 per template, 6 diagnosis / 6 held-out)
tests/          pytest suite and fixtures (attack and clean corpora)
scripts/        team tooling (PR monitor)
docs/           Software Requirements Specification (SRS)
demo/           3-minute demo script and judge Q&A
.kiro/specs/    requirements, design and task specs
```

## Limitations

- Results are **simulation-based estimates** over a fixed set of fictional Lab sites; they are not live rankings in any commercial AI product.
- The real run above used a single local 3B model, so Choose and Act were not measured. With free cloud keys the full five-stage run completes in minutes.
- Search uses a local BM25 index (Lab mode); live search providers are planned for V1.

## Roadmap

**V1:** ownership verification, live search providers, all 10 industry templates, monitoring and alerts, accounts and billing, PDF reports. **V1.5:** public API and webhooks, agency white-label, Urdu UI. **V2:** public "AI Choice Index" and calibration against real agent referral traffic.

## Team

Built in one day for a hackathon (Dec 12, 2026):

| Member | Area |
|---|---|
| **Zubair** ([@Zubairilyas1](https://github.com/Zubairilyas1)) | Engine: LLM gateway, Choose simulation, statistics, scoring, pipeline, API, integration |
| **Nisar** ([@malik-nisarahmad](https://github.com/malik-nisarahmad)) | Facts and trust: Read, Fact Sheet, Firewall-Safe Check, Diagnosis, Fix pack, Claim Verifier, website |
| **Tawassul** ([@tawassulAkbr](https://github.com/tawassulAkbr)) | Web and browser: Lab server, tasks, Search, Fetch, extraction, Act agent |
| **Abdullah** ([@AbdullahMohzar](https://github.com/AbdullahMohzar)) | Product: Lab test sites, Kiro specs, demo |

Contributions follow [RULES.md](RULES.md): protected `main` and `dev`, one branch per task, pull requests only, no AI attribution in commits.
