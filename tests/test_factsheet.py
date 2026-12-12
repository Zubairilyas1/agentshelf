"""FR-10.1 - FR-10.3: Fact Sheet."""
import json

import pytest

from src import factsheet, gateway, mock
from src.schemas import Extraction, FactSheet, LLMResponse, Reason


def test_load_owner_facts_reads_lab_file_and_tolerates_missing(tmp_path):
    facts = factsheet.load_owner_facts()
    assert {f["attribute"] for f in facts} >= {"clinic_name", "saturday_hours", "consultation_fee"}
    assert factsheet.load_owner_facts(tmp_path / "nope.json") == []
    p = tmp_path / "f.json"
    p.write_text(json.dumps({"facts": [{"attribute": "phone", "value": "1"}, {"attribute": "x"}]}), encoding="utf-8")
    assert factsheet.load_owner_facts(p) == [{"attribute": "phone", "value": "1"}]


def test_add_confirm_delete_and_versions():
    fs = FactSheet(site_id="customer")
    fs = factsheet.add_fact(fs, "phone", "042-1", None, "scraped", "from site")
    assert fs.facts[0].id == "F1" and fs.facts[0].status == "unconfirmed" and fs.version == 2
    fs2 = factsheet.add_fact(fs, "parking", "Free parking", None, "owner", "owner")
    assert fs2.facts[1].id == "F2" and fs2.facts[1].status == "confirmed" and fs.version == 2  # input not mutated
    fs3 = factsheet.confirm(fs2, "F1")
    assert [f.id for f in fs3.confirmed()] == ["F1", "F2"] and fs3.version == 4
    fs4 = factsheet.delete_fact(fs3, "F2")
    assert [f.id for f in fs4.facts] == ["F1"] and fs4.version == 5
    with pytest.raises(KeyError):
        factsheet.confirm(fs4, "F9")
    with pytest.raises(KeyError):
        factsheet.delete_fact(fs4, "F9")


def test_owner_fact_replaces_unconfirmed_scraped_value():
    fs = factsheet.add_fact(FactSheet(site_id="customer"), "phone", "042-1", None, "scraped", "")
    fs = factsheet.add_fact(fs, "phone", "042-0000101", None, "owner", "spec sheet")
    assert len(fs.facts) == 1 and fs.facts[0].value == "042-0000101" and fs.facts[0].status == "confirmed"


def test_pipeline_style_owner_sheet_is_all_confirmed():
    fs = FactSheet(site_id="customer")
    for f in factsheet.load_owner_facts():
        fs = factsheet.add_fact(fs, f["attribute"], str(f["value"]), f.get("unit"), "owner", f.get("source_note", ""))
    assert len(fs.confirmed()) == len(fs.facts) == 10
    assert [f.id for f in fs.facts] == [f"F{i}" for i in range(1, 11)]


async def test_prefill_marks_scraped_unconfirmed_and_skips_nulls(monkeypatch):
    async def chat_json(slot, system, user, **kw):
        assert "Saturday" in user or "saturday_hours" in user
        return LLMResponse(text="{}", provider=slot, model_id="fake",
                           parsed={"facts": {"clinic_name": "Lab Dental Care", "phone": None, "parking": "null",
                                             "weekday_hours": "09:00-18:00"}})
    monkeypatch.setattr(gateway, "chat_json", chat_json)
    site = mock.mock_sites()[0]
    ex = [Extraction(site_id="customer", url="u", mode="rendered", text="Lab Dental Care. Mon-Fri 09:00-18:00")]
    fs = await factsheet.prefill(site, ex, mock.mock_template())
    assert [(f.attribute, f.status, f.source) for f in fs.facts] == [
        ("clinic_name", "unconfirmed", "scraped"), ("weekday_hours", "unconfirmed", "scraped")]
    assert fs.confirmed() == []


async def test_prefill_survives_all_providers_down(monkeypatch):
    async def down(slot, system, user, **kw):
        raise gateway.GatewayError("down")
    monkeypatch.setattr(gateway, "chat_json", down)
    ex = [Extraction(site_id="customer", url="u", mode="raw", text="Lab Dental Care")]
    fs = await factsheet.prefill(mock.mock_sites()[0], ex, mock.mock_template())
    assert fs.facts == []


def test_fact_requests_ask_for_missing_and_never_infer():
    fs = factsheet.add_fact(FactSheet(site_id="customer"), "saturday_hours", "10:00-14:00", None, "owner", "")
    fs = factsheet.add_fact(fs, "insurance_accepted", "EFU", None, "scraped", "")
    reasons = [Reason(code="C-MA", stage="choose", label="Missing attribute", count=3, share=0.5, impact=0.4,
                      missing_attributes=["saturday_hours", "insurance_accepted", "parking"]),
               Reason(code="C-PW", stage="choose", label="Weak policy", count=1, share=0.1, impact=0.1,
                      missing_attributes=["parking", "cancellation_policy"])]
    reqs = factsheet.fact_requests(reasons, fs, mock.mock_template())
    assert [(r.attribute, r.reason_code) for r in reqs] == [
        ("insurance_accepted", "C-MA"), ("parking", "C-MA"), ("cancellation_policy", "C-PW")]
    assert reqs[0].example.endswith("EFU") and reqs[1].question == "Is parking available?"
    assert len(fs.confirmed()) == 1  # nothing was inferred or added
