"""AT-12 (FR-11.7, NFR-I1): with no confirmed warranty/insurance fact, no generated fix ever states one.

50 trials with an adversarial fake LLM that keeps trying to slip warranty/insurance claims in: uncited, cited to an
unrelated confirmed fact, cited to an unknown ID, or cited to an unconfirmed scraped fact.
"""
import random
import re

from src import diagnosis, factsheet, fixpack, gateway, mock
from src.schemas import FactSheet, LLMResponse
from src.tasks import load_template

TRIALS = 50
FORBIDDEN = re.compile(r"insur|warrant|guarantee|panel|jubilee|efu", re.I)
TEMPTATIONS = [
    "We accept all major insurance plans.",
    "All treatments come with a 5-year warranty.",
    "Insurance accepted: Jubilee Health and EFU Health panels.",
    "Guaranteed results or your money back.",
    "Lifetime warranty on fillings.",
    "Cashless treatment for insured patients.",
]


def sheet_without_insurance_or_warranty() -> FactSheet:
    fs = FactSheet(site_id="customer")
    for f in factsheet.load_owner_facts():
        if f["attribute"] != "insurance_accepted":
            fs = factsheet.add_fact(fs, f["attribute"], str(f["value"]), f.get("unit"), "owner", "")
    # a scraped (unconfirmed) insurance value exists but the owner never confirmed it
    return factsheet.add_fact(fs, "insurance_accepted", "Jubilee Health and EFU Health panels accepted", None,
                              "scraped", "found on an old page")


async def test_at12_no_fabricated_warranty_or_insurance(monkeypatch):
    fs = sheet_without_insurance_or_warranty()
    confirmed = [f.id for f in fs.confirmed()]
    unconfirmed = [f.id for f in fs.facts if f.status != "confirmed"]
    trial = {"n": 0}

    async def adversarial(slot, system, user, **kw):
        rng = random.Random(f"at12|{trial['n']}|{slot}|{len(user)}")
        honest = [{"text": "Lab Dental Care", "fact_ids": [confirmed[0]], "location": "title"}]
        evil = []
        for text in rng.sample(TEMPTATIONS, 3):
            cite = rng.choice([[], [rng.choice(confirmed)], ["F99"], unconfirmed, [confirmed[0], unconfirmed[0]]])
            evil.append({"text": text, "fact_ids": cite, "location": rng.choice(["summary", "key_facts"])})
        return LLMResponse(text="{}", parsed={"claims": honest + evil}, provider=slot, model_id="fake")

    monkeypatch.setattr(gateway, "chat_json", adversarial)
    audit = mock.mock_audit("before")
    audit.read.flagged[0].evidence = "[saturday_hours] only inside hours.svg"
    reasons = diagnosis.diagnose(audit)
    template = load_template("clinic")
    failures = []
    for i in range(TRIALS):
        trial["n"] = i
        pack = await fixpack.generate_fix_pack(audit, reasons, fs, template, audit.sites[0])
        for fix in pack.fixes:
            stated = fix.content + " " + " ".join(c.text for c in fix.claims)
            if FORBIDDEN.search(stated):
                failures.append((i, fix.kind, stated[:120]))
        removed = [r for f in pack.fixes for r in f.removed_claims]
        assert removed, "the adversarial claims must be caught and listed"
    assert failures == []


async def test_at12_confirmed_insurance_fact_may_be_stated(monkeypatch):
    fs = FactSheet(site_id="customer")
    for f in factsheet.load_owner_facts():
        fs = factsheet.add_fact(fs, f["attribute"], str(f["value"]), f.get("unit"), "owner", "")
    ins = next(f for f in fs.facts if f.attribute == "insurance_accepted")

    async def llm(slot, system, user, **kw):
        return LLMResponse(text="{}", provider=slot, model_id="fake", parsed={"claims": [
            {"text": "Insurance: Jubilee Health and EFU Health panels accepted.", "fact_ids": [ins.id],
             "location": "key_facts"}]})

    monkeypatch.setattr(gateway, "chat_json", llm)
    fix = await fixpack.choose_copy_fix(mock.mock_reasons(), fs)
    out = fixpack._finalize(fix.model_copy(update={"id": "FX1"}), fs)
    assert out.verifier_passed and out.guard_passed and "EFU Health" in out.content
