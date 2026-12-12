from src import mock, scoring
from src.stats import rate


def test_score_matches_hand_computed():  # AT-15
    a = mock.mock_audit("before")
    s = scoring.agentrank_score(a)
    found, mr = a.search.found.rate, a.search.mean_rank
    exp = {"search": 100 * found * (3 - mr + 1) / 3, "fetch": 100 * a.fetch.fetch.rate,
           "read": 100 * a.read.coverage.rate,
           "choose": min(100, 50 * a.choose_verification.awr / 0.2), "act": 100 * a.act.completion.rate}
    w = {"search": .2, "fetch": .1, "read": .2, "choose": .3, "act": .2}
    assert abs(s.score - round(sum(w[k] * exp[k] for k in w), 1)) < 1e-9
    y = found * a.fetch.fetch.rate * a.read.coverage.rate * a.choose_verification.pooled.rate * a.act.completion.rate
    assert abs(s.funnel_yield - y) < 1e-12


def test_renormalises_over_measured_stages():  # D12
    a = mock.mock_audit("before")
    a.fetch, a.act = None, None
    s = scoring.agentrank_score(a)
    assert s.stage_scores["fetch"] is None and s.stage_scores["act"] is None
    assert abs(sum(s.weights_used.values()) - 1) < 1e-9 and abs(s.weights_used["choose"] - 0.3 / 0.7) < 1e-9


def test_compare_labels_and_held_out():
    v = scoring.compare(mock.mock_audit("before"), mock.mock_audit("after"))
    st = {c.stage: c for c in v.comparisons}
    assert st["choose"].held_out and not st["read"].held_out
    for c in v.comparisons:
        assert c.label == ("significant" if c.p_value < 0.05 else "not yet conclusive")
        if not c.significant:
            assert c.suggested_runs
    assert v.choose_tasks_total == 6 and v.score_after > v.score_before
