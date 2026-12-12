# AgentRank Lab — Team Rules (read before writing any code)

Everyone (and every AI agent) follows these rules exactly, so we never break each other's work. If a rule blocks you, ask in team chat; don't work around it.

Order of authority: **RULES.md (how we build) → WORK_DIVISION.md (who builds what) → SRS (requirements) → PRD (summary).**

---

## 1. Tech stack (fixed, no substitutes)

| Area | Use | Do NOT use |
|---|---|---|
| Language | **Python 3.12.x** (3.12.10 is the reference) | Python 3.13/3.11, Node/TypeScript for app code |
| UI | **Streamlit** (`app.py`) + Plotly charts | React, Vite, Next.js, Flask, Gradio, Dash |
| Backend | Plain Python modules in `src/`, called directly by `app.py` via `src/pipeline.py` | FastAPI/Django servers (FastAPI is P2 only, owned by Zubair) |
| Data models | **Pydantic v2** models from `src/schemas.py` | dataclasses/TypedDicts/dicts across module boundaries, Pydantic v1 syntax (`.dict()`, `parse_obj`) |
| Async | `asyncio` + `httpx.AsyncClient` | `requests`, `aiohttp`, threads for I/O (exception: `lab/server.py`) |
| LLM calls | **only** `src.gateway.chat_json(...)` | `openai`, `google-genai`, `groq`, `litellm`, `langchain` SDKs, or raw HTTP to providers |
| Browser | **Playwright (Chromium)**, async API | Selenium, Puppeteer, `requests-html` |
| HTML parsing | BeautifulSoup4 + lxml; trafilatura for main-text; extruct for JSON-LD | regex-only HTML parsing |
| Search index | `rank_bm25` | Elasticsearch, vector DBs, embeddings APIs |
| Stats | `src/stats.py` (scipy + statsmodels inside) | re-implementing Wilson/Fisher elsewhere |
| Storage | SQLite (`agentshelf.db`, gateway only) + JSON files in `data/results/` (pipeline only) | Postgres, Redis, Mongo, pickle files |
| Lab websites | Static HTML + CSS + vanilla JS in `lab/sites/<id>/` | React/npm/build steps for Lab sites, external CDNs or web fonts |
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

# 4. Check
python -m pytest                  # all green on fresh dev
```

- **Always install from `requirements.txt`.** Versions are pinned with `==`. Never `pip install` a package without it being in `requirements.txt`.
- **Adding or changing a dependency:** ask Zubair in chat. He adds it pinned in a `chore(deps)` PR. After it merges, everyone runs `pip install -r requirements.txt` again.
- Never commit `.venv/`, `.env`, `agentshelf.db` or `__pycache__/` (already in `.gitignore`).

## 3. Repository layout (don't create new top-level folders)

```
app.py                      Streamlit UI (Abdullah)
src/                        all Python logic; one module per owner (see WORK_DIVISION §1)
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
4. **Async:** I/O functions (HTTP, Playwright, LLM) are `async def`. Never call `asyncio.run()` inside `src/`; only `app.py` and tests start event loops.
5. **No global state across event loops:** create `httpx.AsyncClient` / Playwright browsers inside the async function (or with `async with`). Streamlit calls `asyncio.run` many times.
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

## 7. Definition of done (every PR)

- [ ] Only your owned files changed
- [ ] Uses `src/schemas.py` models; no new dependency without a `chore(deps)` PR
- [ ] Type hints, no `print()` in `src/`, no secrets
- [ ] Your tests added or updated and `python -m pytest` green on top of the latest `dev`
- [ ] Works when called from `pipeline.py` with mock data (`src/mock.py`) if the real dependency isn't merged yet
- [ ] PR description lists the SRS/AT IDs covered
