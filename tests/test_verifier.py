"""FR-11.7 / NFR-I1: Claim Verifier (truth-lock)."""
import pytest

from src import factsheet, verifier
from src.schemas import Claim, FactSheet, Fix


def sheet() -> FactSheet:
    fs = FactSheet(site_id="customer")
    for f in factsheet.load_owner_facts():
        if f["attribute"] != "insurance_accepted":
            fs = factsheet.add_fact(fs, f["attribute"], str(f["value"]), f.get("unit"), "owner", "")
    fs = factsheet.add_fact(fs, "insurance_accepted", "All major insurers", None, "scraped", "unconfirmed")
    return fs


FS = sheet()
IDS = {f.attribute: f.id for f in FS.facts}


@pytest.mark.parametrize("text,attrs", [
    ("Open Saturday 10:00-14:00.", ["saturday_hours"]),
    ("Open on Saturdays from 10am to 2pm.", ["saturday_hours"]),
    ("Consultation fee: PKR 2,500.", ["consultation_fee"]),
    ("Free cancellation up to 24 hours before your appointment.", ["cancellation_policy"]),
    ("Free dedicated parking for patients.", ["parking"]),
    ("Lab Dental Care offers kids dentistry and emergency dental care.", ["clinic_name", "services"]),
    ("Gentle, friendly dental care in Lahore.", []),
    ("Call 042-0000101 to book.", ["phone"]),
])
def test_supported_claims(text, attrs):
    assert verifier.check_claim(Claim(text=text, fact_ids=[IDS[a] for a in attrs]), FS) is None


@pytest.mark.parametrize("text,attrs,why", [
    ("Consultation fee: PKR 2,000.", ["consultation_fee"], "numbers"),
    ("Open Saturday 09:00-15:00.", ["saturday_hours"], "numbers"),
    ("Open until 8pm on weekdays.", ["weekday_hours"], "numbers"),
    ("Consultation fee is affordable.", [], "fee"),
    ("We accept all major insurance.", [], "insurance"),
    ("Insurance: All major insurers.", ["insurance_accepted"], "unconfirmed"),
    ("Every filling has a lifetime warranty.", ["services"], "warranty"),
    ("The best dental clinic in Lahore.", ["clinic_name"], "superlative"),
    ("Rated 5 stars by our patients.", [], "numbers"),
    ("Open 7 days a week.", [], "numbers"),
    ("See F99.", ["F99"], "unknown"),
])
def test_unsupported_claims(text, attrs, why):
    ids = [IDS.get(a, a) for a in attrs]
    reason = verifier.check_claim(Claim(text=text, fact_ids=ids), FS)
    assert reason is not None and why in reason


def test_numbers_in_normalises_times_prices_and_phones():
    assert verifier.numbers_in("PKR 2,500 from 10am-2pm") == {"2500", "10:00", "14:00"}
    assert verifier.numbers_in("042-0000101") == verifier.numbers_in("Phone 042-0000101")


def test_verify_fix_removes_unsupported_claims_and_their_text():
    good = Claim(text="Open Saturday 10:00-14:00.", fact_ids=[IDS["saturday_hours"]])
    bad = Claim(text="Accepts all major insurance.", fact_ids=[])
    fix = Fix(id="FX1", audit_id="a", stage="choose", kind="choose_copy", title="t", explanation="e",
              content=f"{good.text} {bad.text}", claims=[good, bad])
    out = verifier.verify_fix(fix, FS)
    assert out.verifier_passed and out.claims == [good] and "insurance" not in out.content.lower()
    assert out.removed_claims[0].claim == bad and "insurance" in out.removed_claims[0].reason
    assert fix.claims == [good, bad]  # input not mutated


def test_verify_fix_fails_when_nothing_supported_remains():
    fix = Fix(id="FX1", audit_id="a", stage="choose", kind="choose_copy", title="t", explanation="e",
              content="Best clinic, guaranteed.", claims=[Claim(text="Best clinic, guaranteed.")])
    out = verifier.verify_fix(fix, FS)
    assert not out.verifier_passed and out.content == "" and len(out.removed_claims) == 1


def test_deterministic_fix_without_claims_passes():
    fix = Fix(id="FX1", audit_id="a", stage="search", kind="robots", title="t", explanation="e",
              content="User-agent: *\nAllow: /\n")
    assert verifier.verify_fix(fix, FS).verifier_passed
