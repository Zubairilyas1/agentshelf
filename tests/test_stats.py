from scipy.stats import fisher_exact
from statsmodels.stats.proportion import proportion_confint

from src.schemas import ChoiceRun
from src.stats import fisher_p, position_bias_index, rate, sign_test, suggested_runs


def test_wilson_matches_statsmodels():
    r = rate(3, 36)
    lo, hi = proportion_confint(3, 36, method="wilson")
    assert abs(r.ci_low - lo) < 1e-12 and abs(r.ci_high - hi) < 1e-12
    assert r.preliminary is False and rate(3, 12).preliminary is True
    assert rate(0, 0).denominator == 0


def test_fisher_matches_scipy():
    assert abs(fisher_p(3, 36, 16, 36) - fisher_exact([[3, 33], [16, 20]])[1]) < 1e-12
    assert fisher_p(0, 0, 1, 2) == 1.0


def test_sign_test():
    imp, worse, p = sign_test({"a": 0.0, "b": 0.1, "c": 0.2, "d": 0.5}, {"a": 0.5, "b": 0.6, "c": 0.2, "d": 0.4})
    assert (imp, worse) == (2, 1) and 0 < p <= 1


def _run(slot: int) -> ChoiceRun:
    return ChoiceRun(id="x", audit_id="a", model="groq", model_id="m", task_id="T", split="diagnosis", phase="before",
                     rotation=0, seed=0, temperature=0.7, shelf_order=[], id_map={}, customer_slot=1,
                     chosen_site_id="comp-a", chosen_slot=slot, valid=True)


def test_position_bias():
    runs = [_run(1), _run(1), _run(5), _run(3)]
    assert position_bias_index(runs, 5) == (2 - 1) / 4


def test_suggested_runs_reasonable():
    n = suggested_runs(0.1, 0.4)
    assert 20 < n < 60
