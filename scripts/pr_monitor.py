"""PR monitor: auto-review, approve and squash-merge teammate PRs into `dev` when they are safe.

Run on Zubair's machine:  python scripts/pr_monitor.py            (loops, polls every 60 s)
                          python scripts/pr_monitor.py --once     (single pass)

A PR is merged only if ALL hold:
  1. base branch is `dev` (dev -> main releases stay manual), PR is open and not a draft
  2. every changed file is owned by the PR author (WORK_DIVISION.md §1)
  3. the PR merges cleanly onto the latest `dev`, and `python -m pytest` passes on the merged result
Otherwise it leaves ONE comment per head commit explaining why, and waits for a new push.

The squash commit message is written by this script (PR title + PR number, no body), so AI co-author
trailers or "Generated with ..." lines in teammates' commits never reach `dev` (RULES.md §6).
"""
from __future__ import annotations

import fnmatch
import json
import subprocess
import sys
import tempfile
import time
from pathlib import Path

REPO = "Zubairilyas1/agentshelf"
ROOT = Path(__file__).resolve().parents[1]
STATE = ROOT / ".pr_monitor_state.json"
POLL_S = 60

SHARED_OK = ["data/results/**"]  # never expected in PRs, but harmless
OWNERS: dict[str, list[str]] = {
    "zubairilyas1": ["src/schemas.py", "src/mock.py", "src/gateway.py", "src/choose.py", "src/stats.py",
                     "src/scoring.py", "src/pipeline.py", "src/api.py", "src/__init__.py", "requirements.txt", "pyproject.toml",
                     "conftest.py", ".env.example", ".gitignore", ".gitattributes", ".python-version",
                     "RULES.md", "WORK_DIVISION.md", "PRD.md", "scripts/**", ".githooks/**", ".github/**",
                     "tests/__init__.py", "tests/test_schemas.py", "tests/test_mock.py", "tests/test_stats.py",
                     "tests/test_choose.py", "tests/test_scoring.py", "tests/test_pipeline.py",
                     "tests/test_gateway.py", "tests/test_api.py", "data/results/.gitkeep", "demo_cache.db"],
    "malik-nisarahmad": ["src/read.py", "src/factsheet.py", "src/diagnosis.py", "src/fixpack.py",
                         "src/verifier.py", "src/firewall.py", "tests/fixtures/attacks.json",
                         "tests/fixtures/clean.json", "tests/test_read.py", "tests/test_fabrication.py",
                         "tests/test_holdout_leak.py", "tests/test_firewall.py", "tests/test_diagnosis.py",
                         "tests/test_verifier.py", "tests/test_factsheet.py", "tests/test_fixpack.py", "docs/**",
                         "web/**"],
    "tawassulakbr": ["lab/server.py", "lab/__init__.py", "templates/*", "data/tasks/*", "src/tasks.py",
                     "src/search.py", "src/fetch.py", "src/extract.py", "src/act.py", "tests/test_search.py",
                     "tests/test_fetch.py", "tests/test_act.py", "tests/test_tasks.py", "tests/test_extract.py",
                     "tests/fixtures/lab/**"],
    "abdullahmohzar": ["lab/sites/**", "lab/sites.json", "lab/facts/**", "web/**", ".kiro/**", "demo/**", "README.md"],
}
ME = "zubairilyas1"


def sh(*args: str, cwd: Path | None = None, check: bool = True) -> str:
    r = subprocess.run(list(args), cwd=cwd or ROOT, capture_output=True, text=True, encoding="utf-8",
                       errors="replace")
    if check and r.returncode != 0:
        raise RuntimeError(f"{' '.join(args)} failed:\n{r.stdout}\n{r.stderr}")
    return r.stdout


def log(msg: str) -> None:
    print(f"[{time.strftime('%H:%M:%S')}] {msg}", flush=True)


def load_state() -> dict:
    return json.loads(STATE.read_text(encoding="utf-8")) if STATE.exists() else {}


def save_state(s: dict) -> None:
    STATE.write_text(json.dumps(s, indent=2), encoding="utf-8")


def owned(author: str, path: str) -> bool:
    pats = OWNERS.get(author.lower(), []) + SHARED_OK
    return any(fnmatch.fnmatch(path, p) or (p.endswith("/**") and path.startswith(p[:-2])) for p in pats)


def comment_once(state: dict, num: int, sha: str, body: str) -> None:
    key = f"{num}:{sha}"
    if state.get(key) == "commented":
        return
    sh("gh", "pr", "comment", str(num), "--repo", REPO, "--body", f"**PR monitor** (head `{sha[:7]}`): {body}")
    state[key] = "commented"
    save_state(state)
    log(f"#{num}: commented: {body.splitlines()[0][:100]}")


def test_merged(num: int, head_ref: str) -> tuple[bool, str]:
    """Merge PR head onto latest origin/dev in a throwaway worktree and run pytest there."""
    sh("git", "fetch", "-q", "origin", "dev", f"pull/{num}/head:refs/remotes/pr/{num}")
    with tempfile.TemporaryDirectory(prefix=f"pr{num}-") as tmp:
        wt = Path(tmp) / "wt"
        sh("git", "worktree", "add", "-q", "--detach", str(wt), "origin/dev")
        try:
            m = subprocess.run(["git", "merge", "--no-edit", "-q", f"refs/remotes/pr/{num}"], cwd=wt,
                               capture_output=True, text=True)
            if m.returncode != 0:
                return False, "Merge conflict with latest `dev`. Run `git fetch && git rebase origin/dev`, " \
                              "fix conflicts, then `git push --force-with-lease`."
            t = subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", "-x"], cwd=wt,
                               capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=900)
            tail = "\n".join((t.stdout + t.stderr).strip().splitlines()[-25:])
            return t.returncode == 0, tail
        finally:
            sh("git", "worktree", "remove", "--force", str(wt), check=False)


def process(pr: dict, state: dict) -> None:
    num, sha, author = pr["number"], pr["headRefOid"], pr["author"]["login"]
    if pr["isDraft"] or pr["baseRefName"] != "dev":
        return
    if state.get(f"{num}:{sha}") in ("commented", "merged"):
        return
    files = [f["path"] for f in pr["files"]]
    foreign = [f for f in files if not owned(author, f)]
    if foreign:
        comment_once(state, num, sha, "Not merged: these files are not owned by "
                     f"@{author} (WORK_DIVISION.md §1):\n" + "\n".join(f"- `{f}`" for f in foreign)
                     + "\nAsk the owner to change them in their own PR, or ask Zubair to update ownership.")
        return
    log(f"#{num} ({author}) {pr['title']!r}: testing on latest dev ...")
    ok, out = test_merged(num, pr["headRefName"])
    if not ok:
        comment_once(state, num, sha, "Not merged: tests fail on top of latest `dev`.\n```\n" + out + "\n```")
        return
    if author.lower() != ME:
        sh("gh", "pr", "review", str(num), "--repo", REPO, "--approve",
           "--body", "PR monitor: ownership OK, merges cleanly, full test suite green on latest dev.")
    sh("gh", "pr", "merge", str(num), "--repo", REPO, "--squash", "--delete-branch",
       "--subject", f"{pr['title']} (#{num})", "--body", "", check=False)
    state[f"{num}:{sha}"] = "merged"
    save_state(state)
    log(f"#{num}: approved + merged")


def once() -> None:
    state = load_state()
    prs = json.loads(sh("gh", "pr", "list", "--repo", REPO, "--state", "open", "--base", "dev", "--json",
                        "number,title,headRefName,headRefOid,baseRefName,isDraft,author,files"))
    for pr in sorted(prs, key=lambda p: p["number"]):
        try:
            process(pr, state)
        except Exception as e:  # noqa: BLE001 - keep the monitor alive
            log(f"#{pr['number']}: error {type(e).__name__}: {str(e)[:300]}")


if __name__ == "__main__":
    log(f"PR monitor watching {REPO} (base: dev, every {POLL_S}s)")
    while True:
        try:
            once()
        except Exception as e:  # noqa: BLE001 - network blips must not kill the monitor
            log(f"poll failed, retrying next cycle: {type(e).__name__}: {str(e)[:200]}")
        if "--once" in sys.argv:
            break
        time.sleep(POLL_S)
