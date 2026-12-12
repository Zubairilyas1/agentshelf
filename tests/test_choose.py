import re
from collections import Counter

import pytest

from src import choose, gateway
from src.mock import mock_sites, mock_tasks
from src.schemas import Extraction, LLMResponse


@pytest.mark.parametrize("n", range(3, 11))
def test_latin_square_balanced(n):  # AT-7
    sq = choose.latin_square(n)
    for slot in range(n):
        assert Counter(row[slot] for row in sq) == Counter(range(n))
    for row in sq:
        assert sorted(row) == list(range(n))


def _ext(sites):
    return {s.id: [Extraction(site_id=s.id, url=f"{s.base_url}/", mode="rendered",
                              text=f"{s.name}. Open Saturday. Visit {s.base_url}/book.html")] for s in sites}


def _fake(prompts, choose_customer=True, bad_first=False):
    calls = Counter()

    async def fake(slot, system, user, **kw):
        prompts.append(system + user)
        calls[user] += 1
        if bad_first and calls[user] == 1:
            return LLMResponse(text="nope", parsed=None, provider=slot, model_id="fake")
        ids = re.findall(r"^\[(O\d+)\]$", user, re.M)
        # customer card is the one with the customer's name
        cust = next(i for i in ids if f"[{i}]\nLab Dental Care" in user)
        pick = cust if choose_customer else next(i for i in ids if i != cust)
        return LLMResponse(text="{}", parsed={"chosen_id": pick, "confidence": 0.9,
                                              "rejections": [{"id": i, "reasons": ["x"]} for i in ids if i != pick]},
                           provider=slot, model_id="fake")
    return fake


async def test_run_choose_counts_and_no_customer_marker(monkeypatch):  # AT-8
    prompts = []
    monkeypatch.setattr(gateway, "chat_json", _fake(prompts))
    sites = mock_sites()
    res = await choose.run_choose("a1", sites, _ext(sites), mock_tasks(), "diagnosis", "before", ["groq", "gemini"])
    assert len(res.runs) == 6 * 5 * 2 and all(r.valid for r in res.runs)
    assert res.awr == 1.0 and res.pooled.denominator == 60 and abs(res.fair_share - 0.2) < 1e-9
    for p in prompts:
        low = p.lower()
        assert "customer" not in low and "127.0.0.1" not in p and "comp-" not in low and "your site" not in low
    # each site appears in each slot equally often per task x model
    for slot_idx in range(5):
        assert Counter(r.shelf_order[slot_idx] for r in res.runs) == Counter({s.id: 12 for s in sites})


async def test_retry_then_valid_and_deterministic_ids(monkeypatch):  # FR-6.5
    prompts = []
    monkeypatch.setattr(gateway, "chat_json", _fake(prompts, choose_customer=False, bad_first=True))
    sites = mock_sites()
    res = await choose.run_choose("a2", sites, _ext(sites), mock_tasks(), "verification", "after", ["groq"])
    assert all(r.valid and r.attempts == 2 for r in res.runs) and res.awr == 0.0
    res2 = await choose.run_choose("a2", sites, _ext(sites), mock_tasks(), "verification", "after", ["groq"])
    assert [r.id_map for r in res.runs] == [r.id_map for r in res2.runs]


async def test_invalid_after_retries_excluded(monkeypatch):
    async def junk(slot, system, user, **kw):
        return LLMResponse(text="x", parsed={"chosen_id": "Z9", "confidence": 0.5}, provider=slot, model_id="f")
    monkeypatch.setattr(gateway, "chat_json", junk)
    sites = mock_sites()
    res = await choose.run_choose("a3", sites, _ext(sites), mock_tasks(), "diagnosis", "before", ["groq"])
    assert all(not r.valid and r.attempts == 3 for r in res.runs)
    assert res.per_model[0].n_invalid == 30 and res.pooled.denominator == 0


def test_card_includes_jsonld_without_urls():
    html = ('<html><script type="application/ld+json">{"@context":"https://schema.org","@type":"Dentist",'
            '"name":"Lab Dental Care","url":"http://127.0.0.1:8802/","priceRange":"PKR 2500",'
            '"openingHours":["Sa 10:00-14:00"]}</script></html>')
    from src.mock import mock_sites
    site = mock_sites()[0]
    card = choose.build_option_card(site, [
        Extraction(site_id="customer", url="http://127.0.0.1:8802/", mode="raw", text="Lab Dental Care", html=html),
        Extraction(site_id="customer", url="http://127.0.0.1:8802/", mode="rendered", text="Lab Dental Care home")])
    assert "Structured data: Dentist" in card and "Sa 10:00-14:00" in card and "PKR 2500" in card
    assert "127.0.0.1" not in card and "customer" not in card.lower()
