import json
import sys
import types

import pytest

from src import gateway, mock, pipeline
from src.schemas import Extraction, LLMResponse
from src.stats import rate


@pytest.fixture
def lab(tmp_path, monkeypatch):
    sj = tmp_path / "sites.json"
    sj.write_text(json.dumps([
        {"id": "customer", "role": "customer", "name": "Lab Dental Care", "folder": "weak-clinic", "port": 8801},
        {"id": "customer", "role": "customer", "name": "Lab Dental Care", "folder": "fixed-clinic", "port": 8802,
         "variant": "after"},
        *[{"id": f"comp-{c}", "role": "competitor", "name": f"Comp {c.upper()}", "folder": f"comp-{c}",
           "port": 8803 + i} for i, c in enumerate("abcd")]]))
    monkeypatch.setattr(pipeline, "SITES_JSON", sj)
    monkeypatch.setattr(pipeline, "RESULTS", tmp_path / "results")
    monkeypatch.setattr(gateway, "available_slots", lambda: ["gemini", "groq", "github"])

    def fake_mod(name, **fns):
        m = types.ModuleType(name)
        for k, v in fns.items():
            setattr(m, k, v)
        monkeypatch.setitem(sys.modules, name, m)

    async def extract_site(site, ua=None):
        good = site.id != "customer" or site.base_url.endswith("8802")
        return [Extraction(site_id=site.id, url=site.base_url + "/", mode="rendered",
                           text=f"{site.name}. {'Open Saturday 10-14. Fee PKR 2500.' if good else 'World-class care.'}")]

    async def run_search(sites, tasks, pages, k=3):
        s = mock.mock_audit("after" if any(x.base_url.endswith("8802") for x in sites) else "before").search
        return s

    async def run_read(site, ex, fs):
        return mock.mock_audit("after" if site.base_url.endswith("8802") else "before").read

    fake_mod("src.tasks", load_template=lambda t: mock.mock_template(), load_tasks=lambda t: mock.mock_tasks())
    fake_mod("src.extract", extract_site=extract_site)
    fake_mod("src.search", run_search=run_search)
    fake_mod("src.read", run_read=run_read)
    fake_mod("src.firewall", run_firewall=lambda ex, fetch: mock.mock_audit().firewall)
    fake_mod("lab.server", ensure_running=lambda: None)
    fake_mod("src.factsheet", load_owner_facts=lambda *a: [], add_fact=None)
    # simulate "not merged yet" for fetch + act regardless of what dev contains
    monkeypatch.setitem(sys.modules, "src.fetch", None)
    monkeypatch.setitem(sys.modules, "src.act", None)

    async def chat_json(slot, system, user, **kw):
        import re
        ids = re.findall(r"^\[(O\d+)\]$", user, re.M)
        pick = next((i for i in ids if "Open Saturday" in user.split(f"[{i}]\n")[1].split("\n")[0]
                     and "Lab Dental" in user.split(f"[{i}]\n")[1].split("\n")[0]), ids[0])
        return LLMResponse(text="{}", parsed={"chosen_id": pick, "confidence": 0.8}, provider=slot, model_id="f")
    monkeypatch.setattr(gateway, "chat_json", chat_json)
    return tmp_path


async def test_full_cycle_partial_when_modules_missing(lab):
    events = []
    before = await pipeline.run_audit("before", progress_cb=events.append)
    assert before.status == "PARTIAL"  # fetch + act modules not merged
    assert any("fetch: not measured" in n for n in before.notes) and before.fetch is None
    assert before.choose_diagnosis and before.choose_verification and before.search and before.read
    assert before.score.stage_scores["fetch"] is None and before.score.score > 0
    assert pipeline.load(before.audit_id, "audit", type(before)).audit_id == before.audit_id
    assert events and pipeline.latest("audit", type(before)).audit_id == before.audit_id

    pack = mock.mock_fix_pack()
    with pytest.raises(ValueError):
        await pipeline.verify(before, pack)
    for f in pack.fixes:
        f.approved = True
    after, v = await pipeline.verify(before, pack)
    assert after.customer_url.endswith("8802") and after.choose_diagnosis is None
    assert {c.stage for c in v.comparisons} == {"search", "read", "choose"}
    assert v.score_after > v.score_before
    assert after.choose_verification.awr > before.choose_verification.awr


def test_estimate_cost():
    calls, usd = pipeline.estimate_cost(mock.mock_tasks(), ["gemini", "groq", "github"])
    assert usd == 0.0 and calls == 12 + 20 + 12 * 5 * 3 + 12 * 2 * 3


async def test_export_json(lab):
    a = await pipeline.run_audit("before", stages=["search", "read"])
    doc = json.loads(pipeline.export_json(a.audit_id))
    assert doc["audit"]["audit_id"] == a.audit_id and "methodology" in doc


def _multi_sites(tmp_path, monkeypatch):
    entries = []
    for tpl, base in (("clinic", 8801), ("ecommerce", 8811)):
        entries += [
            {"id": "customer", "role": "customer", "name": f"{tpl} shop", "folder": f"{tpl}-weak", "port": base,
             "template": tpl},
            {"id": "customer", "role": "customer", "name": f"{tpl} shop", "folder": f"{tpl}-fixed", "port": base + 1,
             "template": tpl, "variant": "after"},
            *[{"id": f"comp-{c}", "role": "competitor", "name": f"{tpl} {c}", "folder": f"{tpl}-{c}",
               "port": base + 2 + i, "template": tpl} for i, c in enumerate("ab")]]
    sj = tmp_path / "sites.json"
    sj.write_text(json.dumps(entries))
    monkeypatch.setattr(pipeline, "SITES_JSON", sj)


def test_template_selection_filters_sites_and_validates(tmp_path, monkeypatch):  # issue #43
    _multi_sites(tmp_path, monkeypatch)
    assert pipeline.available_templates() == ["clinic", "ecommerce"]

    def tpl(t):
        x = mock.mock_template()
        x.id = t
        return x

    def tasks(t):
        out = mock.mock_tasks()
        for k in out:
            k.template = t
        return out
    m = types.ModuleType("src.tasks")
    m.load_template, m.load_tasks = tpl, tasks
    monkeypatch.setitem(sys.modules, "src.tasks", m)
    sites, template, ts = pipeline.load_lab("after", "ecommerce")
    assert template.id == "ecommerce" and {s.template for s in sites} == {"ecommerce"}
    assert next(s for s in sites if s.role == "customer").base_url.endswith("8812")
    assert len(pipeline.load_lab("before", "clinic")[0]) == 3
    with pytest.raises(ValueError):
        pipeline.load_lab("before", "saas")          # no sites registered
    m.load_tasks = lambda t: mock.mock_tasks()        # tasks say clinic -> mismatch
    with pytest.raises(ValueError):
        pipeline.load_lab("before", "ecommerce")
    assert pipeline.owner_facts_path("ecommerce").name == "ecommerce_true_facts.json"


def test_registered_lab_sites_have_unique_ports_and_folders():  # issue #41
    from pathlib import Path
    root = Path(pipeline.__file__).resolve().parents[1]
    entries = json.loads((root / "lab" / "sites.json").read_text(encoding="utf-8"))
    assert len({e["port"] for e in entries}) == len(entries)
    for e in entries:
        assert (root / "lab" / "sites" / e["folder"] / "index.html").is_file(), e["folder"]
    assert pipeline.available_templates() == ["clinic", "ecommerce", "saas"]
    for template in ("clinic", "ecommerce", "saas"):
        for phase in ("before", "after"):
            sites = pipeline.load_sites(phase, template)
            assert sum(s.role == "customer" for s in sites) == 1 and len(sites) >= 3
