"""AT-5, AT-6 and FR-5.4: Stage 3 Read coverage, fact flags and JSON-LD validation (fake LLM reader)."""
import re
from pathlib import Path

import pytest
from bs4 import BeautifulSoup

from src import factsheet, gateway, read
from src.schemas import Extraction, FactSheet, LLMResponse, Site
from src.tasks import load_template

ROOT = Path(__file__).resolve().parents[1]
SITES = ROOT / "lab" / "sites"
WEAK, FIXED = "http://127.0.0.1:8801", "http://127.0.0.1:8802"
CUSTOMER = Site(id="customer", role="customer", name="Lab Dental Care", base_url=WEAK)


def owner_sheet() -> FactSheet:
    fs = FactSheet(site_id="customer")
    for f in factsheet.load_owner_facts():
        fs = factsheet.add_fact(fs, f["attribute"], str(f["value"]), f.get("unit"), "owner", f.get("source_note", ""))
    return fs


@pytest.fixture
def fake_reader(monkeypatch):
    """Answers with the fact value only if the page text in the prompt states it; otherwise UNKNOWN."""
    fs = owner_sheet()
    template = load_template("clinic")
    by_question = {f.question: next(x for x in fs.facts if x.attribute == f.attribute).value
                   for f in template.fact_schema}
    calls = []

    async def chat_json(slot, system, user, **kw):
        calls.append((slot, system, user))
        question = re.search(r"^Question: (.*)$", user, re.M).group(1)
        page = user.split("Page text:\n", 1)[1]
        value = by_question.get(question)
        answer = value if value and read.value_matches(page, value) else "UNKNOWN"
        return LLMResponse(text="{}", parsed={"answer": answer}, provider=slot, model_id="fake")

    monkeypatch.setattr(gateway, "chat_json", chat_json)
    return calls


def _raw(site_id: str, base: str, path: Path) -> Extraction:
    html = path.read_text(encoding="utf-8")
    soup = BeautifulSoup(html, "lxml")
    for el in soup(["script", "style", "noscript"]):
        el.decompose()
    for img in soup.find_all("img"):
        img.replace_with(img.get("alt", ""))
    return Extraction(site_id=site_id, url=f"{base}/{path.name}", mode="raw", text=soup.get_text(" ", strip=True),
                      html=html)


def lab_extractions(folder: str, base: str, js_text: dict[str, str] | None = None) -> list[Extraction]:
    """Raw extraction from the real Lab files; 'rendered' = raw text plus what the page's JavaScript adds."""
    out = []
    for p in sorted((SITES / folder).glob("*.html")):
        if p.name.endswith(".agent.html"):
            continue
        raw = _raw("customer", base, p)
        out.append(raw)
        out.append(Extraction(site_id="customer", url=raw.url, mode="rendered",
                              text=raw.text + " " + (js_text or {}).get(p.name, "")))
    return out


WEAK_JS = {"fees.html": "Standard Consultation Fee: PKR 2,500"}
needs_lab = pytest.mark.skipif(not (SITES / "weak-clinic").is_dir(), reason="Lab sites not merged")


# ---------------- matching helpers ----------------
@pytest.mark.parametrize("text,value", [
    ("Fee is PKR 2,500 per visit", "2500"), ("Open 10am - 2pm on Saturday", "10:00-14:00"),
    ("Saturday: 10:00 – 14:00", "10:00-14:00"),
    ("We take Jubilee Health and EFU Health panels", "Jubilee Health and EFU Health panels accepted"),
])
def test_value_matches_positive(text, value):
    assert read.value_matches(text, value)


@pytest.mark.parametrize("text,value", [("UNKNOWN", "2500"), ("Fee is PKR 3,500", "2500"),
                                        ("Open 09:00-18:00", "10:00-14:00"), ("", "x")])
def test_value_matches_negative(text, value):
    assert not read.value_matches(text, value)


# ---------------- AT-6 ----------------
async def test_at6_full_coverage_on_fully_exposed_fixture(fake_reader):
    fs = owner_sheet()
    text = " ".join(f"{f.attribute}: {f.value} {f.unit or ''}" for f in fs.facts)
    ex = [Extraction(site_id="customer", url=f"{FIXED}/", mode=m, text=text, html=f"<p>{text}</p>")
          for m in ("raw", "rendered")]
    res = await read.run_read(CUSTOMER, ex, fs)
    assert res.coverage.rate == 1.0 and res.coverage.denominator == 20
    assert set(res.coverage_by_mode) == {"raw", "rendered"} and not res.flagged


async def test_at6_partial_coverage_on_degraded_fixture(fake_reader):
    fs = owner_sheet()
    keep = {"clinic_name", "address", "phone", "weekday_hours"}
    text = " ".join(f"{f.value}" for f in fs.facts if f.attribute in keep)
    ex = [Extraction(site_id="customer", url=f"{WEAK}/", mode=m, text=text, html=f"<p>{text}</p>")
          for m in ("raw", "rendered")]
    res = await read.run_read(CUSTOMER, ex, fs)
    assert (res.coverage.numerator, res.coverage.denominator) == (8, 20) and res.coverage.rate == 0.4
    assert res.coverage.preliminary  # n < 30
    assert {f.reason for f in res.flagged} == {"missing"} and len(res.flagged) == 6


# ---------------- AT-5 ----------------
@needs_lab
async def test_at5_weak_clinic_js_only_and_image_only_flagged(fake_reader):
    fs = owner_sheet()
    ids = {f.attribute: f.id for f in fs.facts}
    res = await read.run_read(CUSTOMER, lab_extractions("weak-clinic", WEAK, WEAK_JS), fs)
    flags = {f.fact_id: f for f in res.flagged}
    assert flags[ids["consultation_fee"]].reason == "js_only"
    assert flags[ids["saturday_hours"]].reason == "image_only" and "hours.svg" in flags[ids["saturday_hours"]].evidence
    assert flags[ids["saturday_hours"]].evidence.startswith("[saturday_hours]")
    assert res.coverage.rate < 1.0
    assert res.coverage_by_mode["rendered"].numerator > res.coverage_by_mode["raw"].numerator


@needs_lab
async def test_fixed_clinic_reads_better_than_weak(fake_reader):
    fs = owner_sheet()
    weak = await read.run_read(CUSTOMER, lab_extractions("weak-clinic", WEAK, WEAK_JS), fs)
    fixed = await read.run_read(CUSTOMER.model_copy(update={"base_url": FIXED}),
                                lab_extractions("fixed-clinic", FIXED), fs)
    assert fixed.coverage.rate > weak.coverage.rate
    assert not any(f.reason in ("js_only", "image_only") for f in fixed.flagged)


def test_hidden_flag_when_value_only_in_raw_html():
    fs = owner_sheet()
    parking = next(f for f in fs.facts if f.attribute == "parking")
    ex = [Extraction(site_id="customer", url="u", mode="raw", text=parking.value, html=f"<p>{parking.value}</p>"),
          Extraction(site_id="customer", url="u", mode="rendered", text="Welcome")]
    flags = read.flag_facts(fs, ex, [])
    assert next(f for f in flags if f.fact_id == parking.id).reason == "hidden"


# ---------------- reader failures ----------------
async def test_reader_failure_excludes_checks_never_counts_as_miss(monkeypatch):
    async def flaky(slot, system, user, **kw):
        if "phone" in user:
            raise gateway.GatewayError("down")
        return LLMResponse(text="{}", parsed={"answer": "UNKNOWN"}, provider=slot, model_id="fake")
    monkeypatch.setattr(gateway, "chat_json", flaky)
    fs = owner_sheet()
    ex = [Extraction(site_id="customer", url="u", mode="raw", text="Lab Dental Care", html="<p>x</p>")]
    res = await read.run_read(CUSTOMER, ex, fs)
    assert res.coverage.denominator == 9  # the phone check is excluded, not counted as wrong


async def test_all_readers_down_raises(monkeypatch):
    async def down(slot, system, user, **kw):
        raise gateway.GatewayError("down")
    monkeypatch.setattr(gateway, "chat_json", down)
    ex = [Extraction(site_id="customer", url="u", mode="raw", text="Lab Dental Care")]
    with pytest.raises(RuntimeError):
        await read.run_read(CUSTOMER, ex, owner_sheet())


async def test_only_confirmed_facts_are_checked(fake_reader):
    fs = factsheet.add_fact(FactSheet(site_id="customer"), "phone", "042-0000101", None, "scraped", "")
    ex = [Extraction(site_id="customer", url="u", mode="raw", text="042-0000101")]
    res = await read.run_read(CUSTOMER, ex, fs)
    assert res.checks == [] and res.coverage.denominator == 0 and not fake_reader


# ---------------- JSON-LD (FR-5.4) ----------------
@needs_lab
def test_jsonld_missing_on_weak_clinic():
    rep = read.validate_jsonld(CUSTOMER, lab_extractions("weak-clinic", WEAK, WEAK_JS), load_template("clinic"))
    assert not rep.present and not rep.valid and "openingHoursSpecification" in rep.missing_props


@needs_lab
def test_jsonld_valid_on_fixed_clinic():
    rep = read.validate_jsonld(CUSTOMER, lab_extractions("fixed-clinic", FIXED), load_template("clinic"))
    assert rep.present and rep.valid and "Dentist" in rep.types and rep.missing_props == [] and rep.conflicts == []


def test_jsonld_invalid_syntax_and_conflicts():
    t = load_template("clinic")
    broken = Extraction(site_id="customer", url="u", mode="raw", text="",
                        html='<script type="application/ld+json">{"@type": "Dentist", </script>')
    rep = read.validate_jsonld(CUSTOMER, [broken], t)
    assert rep.present and not rep.valid
    html = ('<script type="application/ld+json">{"@context":"https://schema.org","@type":"Dentist",'
            '"name":"Lab Dental Care","telephone":"042-9999999","priceRange":"PKR 2,500",'
            '"address":"12 Lab Road","openingHoursSpecification":[]}</script><p>Lab Dental Care 12 Lab Road '
            "042-0000101 PKR 2,500</p>")
    ok = Extraction(site_id="customer", url="u", mode="raw", text="Lab Dental Care 12 Lab Road 042-0000101 PKR 2,500",
                    html=html)
    rep = read.validate_jsonld(CUSTOMER, [ok], t)
    assert rep.present and not rep.valid and rep.missing_props == ["openingHoursSpecification"]
    assert any("telephone" in c for c in rep.conflicts)
