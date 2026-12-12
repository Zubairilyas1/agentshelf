"""FR-9.1 - FR-9.4: Diagnosis (Appendix B taxonomy, impact ranking, held-out rule, C-PR never auto-fixed)."""
import pytest

from src import diagnosis, mock
from src.schemas import (ActionRun, ActionStep, ChoiceDecision, ChoiceRun, Finding, FirewallResult, Rejection,
                         ReasonCode)


@pytest.mark.parametrize("text,code,attrs", [
    ("Saturday hours not stated", "C-MA", ["saturday_hours"]),
    ("Consultation fee not listed", "C-MA", ["consultation_fee"]),
    ("Pricing is unclear", "C-PV", ["consultation_fee"]),
    ("No cancellation policy", "C-PW", ["cancellation_policy"]),
    ("Comp A is cheaper", "C-PR", []),
    ("Over the stated budget", "C-PR", []),
    ("Closed on Saturday", "C-FIT", []),
    ("Insurance information missing", "C-MA", ["insurance_accepted"]),
    ("Vague marketing copy", "C-TR", []),
    ("Does not mention emergency care", "C-MA", ["services"]),
    ("Seems less suitable overall", "C-FIT", []),
])
def test_classify_choice_reason(text, code, attrs):
    assert diagnosis.classify_choice_reason(text) == (code, attrs)


def test_taxonomy_covers_every_reason_code():
    codes = set(ReasonCode.__args__)  # type: ignore[attr-defined]
    assert set(diagnosis.TAXONOMY) == codes


def test_diagnose_weak_mock_audit_maps_every_stage_and_sorts_by_impact():
    audit = mock.mock_audit("before")
    audit.read.flagged[0].evidence = "[saturday_hours] likely only inside an image: hours.svg"
    reasons = diagnosis.diagnose(audit)
    codes = {r.code for r in reasons}
    assert {"S-BLK", "S-IDX", "S-RNK", "F-JS", "R-IMG", "R-HID", "R-SCH", "A-POP"} <= codes
    assert any(c.startswith("C-") for c in codes)
    assert [r.impact for r in reasons] == sorted((r.impact for r in reasons), reverse=True)
    by = {r.code: r for r in reasons}
    assert by["R-IMG"].missing_attributes == ["saturday_hours"] and by["R-IMG"].fix_kind == "content"
    assert by["A-POP"].count == 6 and by["A-POP"].share == 1.0 and by["A-POP"].fix_kind == "form"
    assert by["S-BLK"].examples[0].startswith("GPTBot disallowed")
    assert all(len(r.examples) <= 2 and 0 <= r.share <= 1 and r.impact >= 0 for r in reasons)
    assert all(r.auto_fixable == (r.code != "C-PR") for r in reasons)


def test_choice_reasons_only_from_diagnosis_runs():
    audit = mock.mock_audit("before")
    for run in audit.choose_verification.runs:  # plant text that must never surface
        if run.decision and run.decision.rejections:
            run.decision.rejections[0].reasons = ["HELD-OUT verification reason"]
    reasons = diagnosis.diagnose(audit)
    assert not any("HELD-OUT" in q for r in reasons for q in r.examples)
    with pytest.raises(ValueError):
        diagnosis._choose(audit.choose_verification)


def _lost_run(i: int, reasons: list[str], model: str = "groq") -> ChoiceRun:
    id_map = {"O1": "comp-a", "O2": "customer"}
    return ChoiceRun(id=f"r{i}", audit_id="a", model=model, model_id="m", task_id="T01", split="diagnosis",
                     phase="before", rotation=0, seed=0, temperature=0.7, shelf_order=["comp-a", "customer"],
                     id_map=id_map, customer_slot=2, chosen_site_id="comp-a", chosen_slot=1, valid=True,
                     decision=ChoiceDecision(chosen_id="O1", confidence=0.8,
                                             rejections=[Rejection(id="O2", reasons=reasons)]))


def test_choose_counts_runs_not_reason_lines_and_picks_top_quotes():
    audit = mock.mock_audit("before")
    cd = audit.choose_diagnosis
    cd.runs = [_lost_run(0, ["Saturday hours not stated", "Fee not listed"]),
               _lost_run(1, ["Saturday hours not stated"], "gemini"), _lost_run(2, ["Comp A is cheaper"])]
    reasons = {r.code: r for r in diagnosis._choose(cd)}
    assert reasons["C-MA"].count == 2 and reasons["C-MA"].share == pytest.approx(2 / 3, abs=1e-3)
    assert reasons["C-MA"].examples[0] == "Saturday hours not stated"
    assert reasons["C-MA"].missing_attributes == ["saturday_hours", "consultation_fee"]
    assert reasons["C-MA"].models == ["gemini", "groq"]
    assert reasons["C-PR"].auto_fixable is False and reasons["C-PR"].fix_kind is None


def test_customer_firewall_finding_is_x_inj_and_competitors_are_not():
    audit = mock.mock_audit("before")
    assert "X-INJ" not in {r.code for r in diagnosis.diagnose(audit)}  # mock findings are competitors only
    audit.firewall = FirewallResult(findings=[Finding(id="F", site_id="customer", rule="hidden_text",
                                                      severity="high", evidence="hidden promo")],
                                    by_site={"customer": 1})
    reasons = diagnosis.diagnose(audit)
    x = next(r for r in reasons if r.code == "X-INJ")
    assert x.stage == "all" and x.impact == 1.0 == reasons[0].impact and x.examples == ["hidden_text: hidden promo"]


def test_low_severity_customer_note_is_not_x_inj():
    audit = mock.mock_audit("before")
    audit.firewall = FirewallResult(findings=[Finding(id="F", site_id="customer", rule="spam", severity="low",
                                                      evidence="'pkr' appears 6 times")], by_site={"customer": 1})
    assert "X-INJ" not in {r.code for r in diagnosis.diagnose(audit)}


def test_act_examples_quote_the_failing_step():
    audit = mock.mock_audit("before")
    audit.act.runs = [ActionRun(id="x", audit_id="a", site_id="customer", goal_id="book", task_id="T01",
                                model="groq", model_id="m", phase="before", trial=0, success=False,
                                failure_class="unlabeled_control",
                                steps=[ActionStep(n=1, action="click", error="no accessible name for slot picker")])]
    r = next(r for r in diagnosis.diagnose(audit) if r.code == "A-CTL")
    assert "no accessible name" in r.examples[0] and r.share == 1.0


def test_diagnose_tolerates_unmeasured_stages():
    audit = mock.mock_audit("before")
    audit.search = audit.fetch = audit.read = audit.choose_diagnosis = audit.act = audit.firewall = None
    assert diagnosis.diagnose(audit) == []


def test_resolved_ignores_choice_codes():
    before = diagnosis.diagnose(mock.mock_audit("before"))
    after = diagnosis.diagnose(mock.mock_audit("after"))
    res = diagnosis.resolved(before, after)
    assert {"S-BLK", "S-IDX", "R-IMG", "R-SCH", "A-POP"} <= set(res)
    assert not any(c.startswith("C-") for c in res) and res == sorted(res)
