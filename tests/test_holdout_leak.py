"""AT-H: no verification-split task text ever reaches diagnosis reasons or Fix-pack prompts."""
from src import diagnosis, factsheet, fixpack, gateway, mock
from src.schemas import FactSheet, LLMResponse
from src.tasks import load_tasks, load_template

LEAK_MARK = "ZXQ held-out marker"


def _verification_strings() -> list[str]:
    out = [LEAK_MARK]
    for t in load_tasks("clinic"):
        if t.split == "verification":
            out += [t.persona] + [c for c in t.constraints if len(c) > 12]
    return out


async def test_held_out_text_never_reaches_reasons_or_prompts(monkeypatch):
    prompts: list[str] = []

    async def capture(slot, system, user, **kw):
        prompts.append(system + "\n" + user)
        return LLMResponse(text="{}", parsed={"claims": []}, provider=slot, model_id="fake")

    monkeypatch.setattr(gateway, "chat_json", capture)
    audit = mock.mock_audit("before")
    held_out = _verification_strings()
    # plant held-out text where a careless implementation could pick it up: verification-run rejections
    for run in audit.choose_verification.runs:
        if run.decision and run.decision.rejections:
            run.decision.rejections[0].reasons = [f"{LEAK_MARK}: {held_out[1]}"]
    reasons = diagnosis.diagnose(audit)
    fs = FactSheet(site_id="customer")
    for f in factsheet.load_owner_facts():
        fs = factsheet.add_fact(fs, f["attribute"], str(f["value"]), f.get("unit"), "owner", "")
    await fixpack.generate_fix_pack(audit, reasons, fs, load_template("clinic"), audit.sites[0])

    assert prompts, "the LLM fixes should have been requested"
    reason_text = " ".join(q for r in reasons for q in r.examples + [r.label])
    for s in held_out:
        assert s not in reason_text
        assert not any(s in p for p in prompts), f"held-out text leaked into a prompt: {s[:40]}"
    # and the diagnosis-split quotes do reach the choose-copy prompt (the fix is about real rejections)
    diag_quotes = {q for r in reasons if r.stage == "choose" for q in r.examples}
    assert any(q in p for q in diag_quotes for p in prompts)
