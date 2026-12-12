# AgentRank Lab

**The crash-test for agent traffic: can AI agents find, read, choose, and use your website?**

AgentRank Lab sends realistic AI agents through a 5-stage web funnel — **Search → Fetch → Read → Choose → Act** — alongside a cross-cutting **Firewall-Safe Check**, diagnoses every loss in plain language, generates a **truth-locked, integrity-guarded Fix Pack**, and proves improvement with **before/after statistical verification** (including held-out tasks for Choose).

> **Honest promise (NFR-I3):** AgentRank Lab never guarantees a #1 ranking and never uses agent manipulation (hidden text, prompt injection, or cloaking). All Lab test sites are clearly labelled fictional fixtures.

---

## Architecture & Repository Layout

```text
web/                        React 19 + TypeScript + Vite + Tailwind website (Funnel with 3D view,
                            Stage detail, Agent-eye, Why-not, Firewall-Safe + Guard playground,
                            Fact Sheet, Fix pack, Verify, Run + live progress)
src/
  api.py                    FastAPI layer the website calls (OpenAPI docs at :8000/docs)
  schemas.py                Frozen Pydantic v2 shared contracts & constants
  gateway.py                Free-tier multi-provider LLM pool + SQLite cache (CACHE_ONLY)
  tasks.py                  Template & neutral task loader + deterministic 50/50 split
  extract.py                Agent-eye extraction (raw HTML, Playwright rendered, a11y)
  search.py                 Stage 1: robots.txt, sitemap.xml, LLM queries, BM25 Lab index
  fetch.py                  Stage 2: 2-UA HTTP probes, cloaking diff, JS dependency
  read.py                   Stage 3: LLM reader Fact Sheet coverage, flags, JSON-LD check
  choose.py                 Stage 4: Latin-square rotation, neutral IDs, 3-model AWR
  act.py                    Stage 5: Playwright 12-step browser agent with safety stop
  firewall.py               Firewall-Safe Check + Integrity Guard scanner
  factsheet.py              Owner-confirmed Fact Sheet truth-lock store
  diagnosis.py              Appendix B loss-reason taxonomy & impact ranking
  fixpack.py                Stage-specific fix generators (deterministic + truth-locked)
  verifier.py               Claim Verifier (0 fabricated claims)
  stats.py                  Wilson 95% CI, Fisher exact test, sign test, Position Bias Index
  scoring.py                AgentRank Score (0-100), Funnel Yield, before/after comparison
  pipeline.py               Single audit orchestrator + JSON persistence/export
  mock.py                   Schema-valid mock data for offline UI development & tests
lab/
  server.py                 Local multi-port HTTP server (127.0.0.1:8801-8806) with cloaking
  sites.json                Lab site registry (weak/fixed customer + 4 competitors)
  facts/                    Ground-truth owner facts (customer_true_facts.json)
  sites/                    6 static HTML/CSS/JS fictional clinic fixtures
templates/                  Industry template configs (clinic, ecommerce, saas)
data/
  tasks/                    12 neutral clinic tasks
  results/                  Persisted audit JSON outputs & Stage 5 screenshots
tests/                      Unit, integration, acceptance (AT-2..AT-15), and UI smoke tests
demo/DEMO_SCRIPT.md         3-minute live demo script & judge Q&A
.kiro/specs/agentrank/      EARS requirements, system design, and team task checklist
```

---

## Setup (Python 3.12)

Follow `RULES.md` §2 to create an identical local environment:

```bash
# 1. Create and activate Python 3.12 virtual environment
py -3.12 -m venv .venv            # Windows (macOS/Linux: python3.12 -m venv .venv)
.venv\Scripts\activate            # Windows (macOS/Linux: source .venv/bin/activate)
python --version                  # Must be 3.12.x

# 2. Install pinned dependencies and Playwright Chromium
pip install -r requirements.txt
playwright install chromium

# 3. Configure environment variables (never commit .env)
copy .env.example .env            # macOS/Linux: cp .env.example .env
# Add free-tier keys: GEMINI_KEYS, GROQ_KEYS, GITHUB_TOKENS, or OLLAMA_URL
```

---

## Running AgentRank Lab

### 1. Start the Local Lab Server (Ports 8801–8806)
```bash
python -m lab.server
```
Serves the 6 fictional clinic fixtures locally:
- `8801` — `weak-clinic` (`customer`, before fixes)
- `8802` — `fixed-clinic` (`customer`, after fixes)
- `8803` — `comp-a` (strong, honest benchmark)
- `8804` — `comp-b` (average, honest)
- `8805` — `comp-c` (hidden CSS injection + zero-width chars)
- `8806` — `comp-d` (User-Agent cloaking via `index.agent.html`)

### 2. Start the API and the website
```bash
uvicorn src.api:app --port 8000          # terminal 1 (API docs: http://localhost:8000/docs)
cd web && npm ci && npm run dev          # terminal 2 -> http://localhost:5173
```
The website needs Node 24 (`web/package.json` engines). The Vite dev server proxies `/api` to port 8000.

### 3. Demo Mode (Offline / Zero API Calls)
Flip **Demo Mode** in the website header: the API answers only from the SQLite prompt cache (`CACHE_ONLY`) and the
dashboard loads the latest saved results from `data/results/` instantly. The **Mock** switch loads fake data for UI
work and shows a striped "MOCK DATA" banner. To start the API already in Demo Mode:
```bash
# PowerShell
$env:CACHE_ONLY="1"; uvicorn src.api:app --port 8000

# Bash
CACHE_ONLY=1 uvicorn src.api:app --port 8000
```

### 4. CLI Pipeline Runner (Optional)
```bash
python -m src.pipeline before
python -m src.pipeline cycle --stages=search,read,choose
```

---

## Running Tests

Run the full test suite from the repository root:
```bash
python -m pytest
```
Website gate (TypeScript strict + production build):
```bash
cd web && npm run build
```

---

## Git Workflow Summary

See `RULES.md` §6 and `WORK_DIVISION.md` §8 for full rules:
- `main` and `dev` are protected — never push directly to them.
- Branch from fresh `dev` using `<member>/<task>` (lowercase, Conventional Commits).
- Edit **only** files owned by your member (`WORK_DIVISION.md` §1).
- Rebase onto `origin/dev` and verify `python -m pytest` passes before opening a PR into `dev`.
- Squash-merge into `dev`, delete the task branch, and promote `dev → main` via approved release PR.

---

## Team

Hackathon build — Dec 12, 2026: **Zubair** (Engine) · **Nisar** (Facts & Trust) · **Tawassul** (Web & Browser) · **Abdullah Mohzar** (Product Surface).
