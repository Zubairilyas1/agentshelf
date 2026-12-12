# AgentRank Lab — Team Task Checklist

**Checkpoints:** CP1 14:30 · CP2 15:45 · Feature Freeze 16:45 · Demo 17:30 PKT  
**Priority Order:** P0 → P1 → P2 (update checkboxes via PR at each checkpoint)

---

## Zubair — Engine (Contracts, Gateway, Choose, Stats, Scoring, Pipeline)

### P0
- [x] `src/schemas.py`, `requirements.txt`, `pyproject.toml`, `conftest.py`, `.env.example`, `.gitignore` (`zubair/scaffold`, PR #2)
- [x] `src/gateway.py` + SQLite cache + `CACHE_ONLY` Demo Mode + `tests/test_gateway.py` (AT-G, PR #3)
- [x] `src/stats.py` + `src/mock.py` + `tests/test_stats.py` (AT-14, PR #4)
- [x] `src/choose.py` + `tests/test_choose.py` (AT-7, AT-8, PR #5)
- [x] `RULES.md` + pinned dependencies (`chore/rules`, PR #6)
- [x] `src/scoring.py` + `tests/test_scoring.py` (AT-15, PR #7)
- [x] `src/pipeline.py` + `tests/test_pipeline.py` (PR #8)

### P1 / Integration
- [ ] Integration check at CP1 (14:30) and CP2 (15:45)
- [ ] Full real before → fix → after live run + commit `data/results/` and `demo_cache.db` (by 16:30)
- [ ] `dev → main` release PR at CP2 (15:45) and Feature Freeze (16:45)

### P2
- [ ] Optional FastAPI wrapper

---

## Nisar — Facts & Trust (Read, Fact Sheet, Firewall, Diagnosis, Fix Pack, Verifier)

### P0
- [ ] `src/firewall.py` + `tests/fixtures/attacks.json` (20 cases) + `tests/fixtures/clean.json` (≥15 cases) + `tests/test_firewall.py` (AT-11, AT-13)
- [ ] `src/factsheet.py` (prefill, load_owner_facts, confirm, add_fact, delete_fact, fact_requests)
- [ ] `src/read.py` (raw + rendered Read Coverage, flags, JSON-LD validation) + `tests/test_read.py` (AT-5, AT-6)
- [ ] `src/diagnosis.py` (Appendix B taxonomy, impact ranking, diagnosis-split-only enforcement)
- [ ] `src/verifier.py` (Claim Verifier, truth-lock checks)
- [ ] `src/fixpack.py` (robots, sitemap, deterministic JSON-LD, content, choose_copy) + `tests/test_fabrication.py` (AT-12) + `tests/test_holdout_leak.py` (AT-H)

### P1
- [ ] `a11y` extraction mode support in `src/read.py`
- [ ] `form_fix` (ARIA/labels/dismissible overlay) in `src/fixpack.py`
- [ ] `cloaking_findings` from Fetch `ua_diff_urls` in `src/firewall.py` (AT-4)

### P2
- [ ] Optional `llms.txt` fix generator

---

## Tawassul — Web & Browser (Lab Server, Templates, Tasks, Extract, Search, Fetch, Act)

### P0
- [ ] `lab/server.py` (serves 8801–8806 from `lab/sites.json`, cloaking `<page>.agent.html`, `ensure_running()`)
- [ ] `templates/clinic.json`, `templates/ecommerce.json`, `templates/saas.json`
- [ ] `data/tasks/clinic.json` (12 neutral tasks) + `src/tasks.py` + `tests/test_tasks.py` (AT-T)
- [ ] `src/extract.py` (raw + rendered extraction via httpx + Playwright)
- [ ] `src/search.py` (robots, sitemap, LLM query derivation, BM25 Lab index, Found Rate) + `tests/test_search.py` (AT-2, AT-3)

### P1
- [ ] `a11y` aria-snapshot extraction in `src/extract.py`
- [ ] `src/fetch.py` (2-UA probes, cloaking diff, JS dependency) + `tests/test_fetch.py` (AT-4)
- [ ] `src/act.py` (Playwright 12-step agent loop, safety stop, failure classes, screenshots) + `tests/test_act.py` (AT-9, AT-10)

### P2
- [ ] Runnable `ecommerce` + `saas` templates

---

## Abdullah Mohzar — Product Surface (Kiro Specs, Lab Sites, UI, Demo & Docs)

### P0
- [x] `.kiro/specs/agentrank/requirements.md`, `design.md`, `tasks.md` (`abdullah/kiro-specs`)
- [ ] `lab/sites.json` + `lab/facts/customer_true_facts.json` + 6 Lab site skeletons (`abdullah/lab-sites`)
- [ ] Complete 6 Lab sites (`weak-clinic`, `fixed-clinic`, `comp-a`, `comp-b`, `comp-c`, `comp-d`) with all seeded defects, SVG hours, JS fee, JSON-LD, overlay/dropdown/review flow, hidden injection, cloaking
- [ ] `app.py` (all 10 SRS tabs + sidebar + honesty footer, Mock Mode + Pipeline wiring) (`abdullah/ui-p0`)
- [ ] `tests/test_app_smoke.py` (Streamlit `AppTest` smoke test in Mock Mode)

### P1
- [ ] Stage 5 Act replay tab with screenshots & Agent-eye side-by-side polish
- [ ] `demo/DEMO_SCRIPT.md` (3-min script with real numbers from `data/results/`, two endings, 5 judge Q&As)
- [ ] `README.md` (complete setup, `.env`, Lab server, Streamlit, Demo Mode, tests, git workflow)
- [ ] Full `pytest` gate on `dev` (16:15)
- [ ] Backup demo video recorded in Demo Mode (by 17:00)

### P2
- [ ] Lab sites for `ecommerce` and `saas` (only if all P0 + P1 green after 16:00)
