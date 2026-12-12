# AgentRank Lab

The crash-test for agent traffic: can AI agents find, read, choose and use your website?

Hackathon build — Dec 12, 2026. Team: Zubair, Nisar, Tawassul, Abdullah.

## Start here
1. Read `RULES.md` (stack + rules), then `PRD.md` (v2.0), then `WORK_DIVISION.md` (v2). Full requirements: `docs/AgentRankLab_SRS.pdf`.
2. Paste the prompt from `WORK_DIVISION.md` §9 into your agent with your name.
3. Git: `main` and `dev` are protected. Branch `<member>/<task>` from `dev`, open a PR into `dev`. See `WORK_DIVISION.md` §8.

## Setup (after scaffold is merged)
```bash
pip install -r requirements.txt && playwright install chromium
cp .env.example .env   # add your free-tier keys (never commit)
python -m lab.server   # Lab sites on ports 8801-8806
streamlit run app.py
```
