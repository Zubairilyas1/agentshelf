# AgentRank Lab — Team Rules (read before writing any code)

Everyone (and every AI agent) follows these rules exactly, so we never break each other's work. If a rule blocks you, ask in team chat; don't work around it.

Order of authority: **RULES.md (how we build) → WORK_DIVISION.md (who builds what) → SRS (requirements) → PRD (summary).**

---

## 1. Tech stack (fixed, no substitutes)

| Area | Use | Do NOT use |
|---|---|---|
| Language | **Python 3.12.x** backend (3.12.10 reference); **TypeScript** frontend in `web/` only | Python 3.13/3.11; JavaScript files without types |
| UI (website) | **React 19 + TypeScript 5.9 + Vite 8 + Tailwind CSS 4 + Recharts 3** in `web/`; Node **24.x**; exact versions locked in `web/package.json` + `package-lock.json` | **Streamlit (banned)**, Next.js, Gradio, Dash, Bootstrap/MUI/other CSS kits, axios, other chart libs |
| Backend API | **FastAPI** in `src/api.py` (Zubair) over `src/pipeline.py`; run with `uvicorn src.api:app --port 8000` | Flask, Django, a second API server, calling `src/*` modules from the frontend any other way |
| Data models | **Pydantic v2** models from `src/schemas.py` | dataclasses/TypedDicts/dicts across module boundaries, Pydantic v1 syntax (`.dict()`, `parse_obj`) |
| Async | `asyncio` + `httpx.AsyncClient` | `requests`, `aiohttp`, threads for I/O (exception: `lab/server.py`) |
| LLM calls | **only** `src.gateway.chat_json(...)` | `openai`, `google-genai`, `groq`, `litellm`, `langchain` SDKs, or raw HTTP to providers |
| Browser | **Playwright (Chromium)**, async API | Selenium, Puppeteer, `requests-html` |
| HTML parsing | BeautifulSoup4 + lxml; trafilatura for main-text; extruct for JSON-LD | regex-only HTML parsing |
| Search index | `rank_bm25` | Elasticsearch, vector DBs, embeddings APIs |
| Stats | `src/stats.py` (scipy + statsmodels inside) | re-implementing Wilson/Fisher elsewhere |
| Storage | SQLite (`agentshelf.db`, gateway only) + JSON files in `data/results/` (pipeline only) | Postgres, Redis, Mongo, pickle files |
| Lab websites | Static HTML + CSS + vanilla JS in `lab/sites/<id>/` (these are fixtures, not our app) | React/npm/build steps for Lab sites, external CDNs or web fonts |
| Frontend data | `web/src/api/client.ts` + generated `web/src/api/schema.d.ts` (`npm run gen:types`) | hand-written duplicate types, calling URLs not in `src/api.py`, hard-coded result numbers |
| Tests | `pytest` + `pytest-asyncio` (auto mode) + `respx` for HTTP mocks | unittest classes, real network calls in tests |

## 2. Environment setup (identical on every machine)

```bash
# 0. Once per clone: commit hook that strips AI co-author lines
git config core.hooksPath .githooks

# 1. Python 3.12 virtual env in the repo root (name it exactly .venv)
py -3.12 -m venv .venv            # Windows   (macOS/Linux: python3.12 -m venv .venv)
.venv\Scripts\activate            # Windows   (macOS/Linux: source .venv/bin/activate)
python --version                  # must print 3.12.x

# 2. Exact pinned dependencies + browser
pip install -r requirements.txt
playwright install chromium

# 3. Secrets
copy .env.example .env            # macOS/Linux: cp .env.example .env ; then paste keys (from team DM)

# 4. Frontend (Node 24.x)
cd web && npm ci && cd ..         # npm ci = exact lockfile versions; never `npm install <pkg>` without a deps PR

# 5. Run (3 terminals)
python -m lab.server              # Lab sites 8801-8806
uvicorn src.api:app --port 8000   # API (docs: http://localhost:8000/docs)
cd web && npm run dev             # website: http://localhost:5173

# 6. Check
python -m pytest && cd web && npm run build
```

- **Always install from `requirements.txt`.** Versions are pinned with `==`. Never `pip install` a package without it being in `requirements.txt`.
- **Adding or changing a dependency:** ask Zubair in chat. He adds it pinned in a `chore(deps)` PR (Python: `requirements.txt`; web: `web/package.json` + lockfile with `save-exact`). After it merges, everyone re-runs `pip install -r requirements.txt` and `cd web && npm ci`.
- `web/.npmrc` enforces exact versions and Node 24. Never commit `web/node_modules/` or `web/dist/`.
- Never commit `.venv/`, `.env`, `agentshelf.db` or `__pycache__/` (already in `.gitignore`).

## 3. Repository layout (don't create new top-level folders)

```
web/                        React + Tailwind website (Abdullah); web/src/api/ is the typed API client
src/                        all Python logic; one module per owner (see WORK_DIVISION §1)
  api.py                    FastAPI layer for the website (Zubair)
  schemas.py                shared contract (Zubair only)
lab/server.py               Lab web server (Tawassul)
lab/sites/<id>/             Lab websites (Abdullah)
lab/sites.json              Lab site registry (Abdullah)
lab/facts/                  owner "truth" facts (Abdullah)
templates/*.json            industry templates (Tawassul)
data/tasks/*.json           task sets (Tawassul)
data/results/               pipeline outputs (written by src/pipeline.py only)
tests/                      tests; tests/fixtures/ for fixture files
scripts/                    team tooling, e.g. pr_monitor.py (Zubair)
.githooks/                  git hooks, e.g. commit-msg attribution stripper (Zubair)
docs/                       SRS and other documents
.kiro/specs/agentrank/      Kiro specs (Abdullah)
```

## 4. Code rules

1. **Imports:** absolute from the repo root, for example `from src.schemas import Site` and `from src import gateway`. Run everything from the repo root (`python -m pytest`, `streamlit run app.py`, `python -m lab.server`). No relative imports (`from .x`), no `sys.path` hacks in modules.
2. **Shared models:** every object passed between modules is a model from `src/schemas.py`. Never redefine or subclass them in your module. Need a new field? Ask Zubair (schema PR); don't add it locally.
3. **Type hints** on every function signature. `from __future__ import annotations` at the top of every module.
4. **Async:** I/O functions (HTTP, Playwright, LLM) are `async def`. Never call `asyncio.run()` inside `src/` modules; only `src/api.py` (FastAPI's loop), `__main__` CLIs and tests run event loops.
5. **No global state across event loops:** create `httpx.AsyncClient` / Playwright browsers inside the async function (or with `async with`). CLIs and tests call `asyncio.run` many times.
6. **LLM calls:** `await gateway.chat_json(slot, system, user, temperature=..., max_tokens=..., seed=...)`. Always handle `parsed is None` (invalid JSON) and `gateway.GatewayError`. Prompts must be deterministic (no timestamps or random text) so the cache works.
7. **Determinism:** use `random.Random(<string seed>)`, never the global `random`. Sort dict keys and lists before output when order matters.
8. **Errors:** a stage must never crash the audit. Catch, record the reason in the result (`error` / `notes`), and continue. No bare `except:`; catch specific exceptions or `Exception` with logging.
9. **Logging:** `logger = logging.getLogger(__name__)`. No `print()` in `src/` (fine in scripts and tests).
10. **Paths:** `pathlib.Path` relative to the repo root (`Path(__file__).resolve().parents[1]`), never absolute `C:\...` or `/home/...` paths.
11. **Encoding:** always `open(..., encoding="utf-8")`. JSON files written with `json.dump(..., ensure_ascii=False, indent=2)`.
12. **Style:** PEP 8, 4-space indents, max line length 120, snake_case functions, PascalCase classes, UPPER_CASE constants. Keep functions small; no dead code or commented-out blocks in PRs.
13. **No secrets in code**, logs, tests or screenshots. Read keys only through `src/gateway.py`.
14. **Honesty:** no invented facts in Lab sites, fixtures or prompts; no hard-coded "demo numbers". Results come from runs.

## 5. Fixed values (use these exact constants and ports)

| What | Value |
|---|---|
| App ports | API **8000**, website **5173** |
| Lab ports | weak-clinic **8801**, fixed-clinic **8802**, comp-a **8803**, comp-b **8804**, comp-c **8805**, comp-d **8806** (host `127.0.0.1`) |
| Site ids | `customer`, `comp-a`, `comp-b`, `comp-c`, `comp-d` |
| Template ids | `clinic`, `ecommerce`, `saas` |
| Model slots | `gemini`, `groq`, `github`, `ollama` (model names come from `.env` via the gateway) |
| User agents | `schemas.LAB_AGENT_UA` (agent) and `schemas.BROWSER_UA` (browser): never your own strings |
| AI crawler list | `schemas.AI_CRAWLERS` |
| Score weights | `schemas.DEFAULT_WEIGHTS` |
| Tasks | 12 per template, split 6 diagnosis / 6 verification, seed 42 |
| Choose | 5 options, Latin square, temperature 0.7, max_tokens 400 |
| Search top-k | 3 |
| Act limits | 12 steps, 120 s, 2 trials per model |
| Currency / locale | PKR / `en-PK` |
| Env vars | `GEMINI_KEYS`, `GROQ_KEYS`, `GITHUB_TOKENS`, `OLLAMA_URL`, `*_MODEL`, `CACHE_ONLY`, `AGENTRANK_DB` (see `.env.example`) |

## 6. Git rules (summary; details in WORK_DIVISION §8)

- `main` and `dev` are **protected**. Never push to them. Every change goes through a PR into `dev`. Only `dev → main` PRs target `main`.
- One branch per task: `<member>/<task>` (lowercase) from the **latest** `dev`. Sub-task: `<member>/<task>-<sub>`.
- **Only change files you own** (WORK_DIVISION §1). `requirements.txt`, `pyproject.toml`, `conftest.py`, `.gitignore`, `.gitattributes`, `.env.example` and `src/schemas.py` are Zubair's.
- Before opening a PR: `git fetch && git rebase origin/dev`, then `python -m pytest`. Must be green.
- **No AI attribution, ever:** no `Co-Authored-By: Claude/…`, no "Generated with Claude Code/Codex/…" lines in commits, PR titles or PR descriptions. Every commit's author is the human member. Enable the hook once per clone: `git config core.hooksPath .githooks` (it strips these lines automatically). Tell your agent this rule explicitly.
- Conventional Commits: `feat(area): ...`, `fix(area): ...`, `test(area): ...`, `docs: ...`, `chore(deps): ...`.
- Squash-merge, delete the branch, then start the next task from fresh `dev`.
- **PR monitor:** Zubair's machine runs `scripts/pr_monitor.py`. It auto-approves and squash-merges your PR into `dev` once (1) it isn't a draft, (2) it only touches your owned files, and (3) the full test suite passes on top of the latest `dev`. Otherwise it comments once with the reason; push a fix and it retries. Draft PRs are ignored: click "Ready for review" when done.
- Line endings are normalised by `.gitattributes` (LF in the repo). Don't change that file or reformat other people's files.

## 7. Frontend rules (web/)

1. Function components + hooks only; TypeScript strict; no `any` (use generated types from `src/api/client.ts`).
2. All data comes from `api.*` in `web/src/api/client.ts`. Long jobs (audit, verify) use `followJob()` (SSE). Never fake numbers; mock data only via `api.mockState()` with a visible **MOCK DATA** banner.
3. Styling: Tailwind utility classes only (no CSS frameworks, no inline style objects except for chart sizes). Charts: Recharts. Every chart has a table alternative (SRS §3.1).
4. Show CI, n and the "Simulation-based estimates over fictional Lab sites; no ranking guaranteed" footer on results views (NFR-I3).
5. If `src/api.py` changes: `npm run gen:types` (backend running) and commit the updated `schema.d.ts` in the same PR.

## 8. Definition of done (every PR)

- [ ] Only your owned files changed
- [ ] Uses `src/schemas.py` models; no new dependency without a `chore(deps)` PR
- [ ] Type hints, no `print()` in `src/`, no secrets
- [ ] Your tests added or updated and `python -m pytest` green on top of the latest `dev` (web PRs: `npm run build` green too)
- [ ] Works when called from `pipeline.py` with mock data (`src/mock.py`) if the real dependency isn't merged yet
- [ ] PR description lists the SRS/AT IDs covered
