from src.schemas import (AgentRankScore, ChoiceDecision, ChoiceRun, Fact, FactSheet, Rate, Site, Task,
                         DEFAULT_WEIGHTS)


def test_core_models_construct():
    r = Rate(numerator=3, denominator=30, rate=0.1, ci_low=0.03, ci_high=0.26)
    assert r.preliminary is False
    s = Site(id="customer", role="customer", name="Lab Dental Care", base_url="http://127.0.0.1:8801")
    assert s.verified and s.lab
    fs = FactSheet(site_id="customer", facts=[
        Fact(id="F1", site_id="customer", attribute="saturday_hours", value="10:00-14:00", source="owner",
             status="confirmed")])
    assert [f.id for f in fs.confirmed()] == ["F1"]
    t = Task(id="T01", template="clinic", persona="p", need="saturday_visit", constraints=["open Saturday"])
    assert t.split is None
    d = ChoiceDecision(chosen_id="O1", confidence=0.8)
    run = ChoiceRun(id="r", audit_id="a", model="groq", model_id="m", task_id="T01", split="diagnosis",
                    phase="before", rotation=0, seed=0, temperature=0.7, shelf_order=["customer"],
                    id_map={"O1": "customer"}, customer_slot=1, chosen_site_id="customer", decision=d, valid=True)
    assert run.won
    assert abs(sum(DEFAULT_WEIGHTS.values()) - 1.0) < 1e-9
    AgentRankScore(stage_scores={"search": 50.0, "act": None}, weights_used={"search": 1.0}, score=50.0,
                   funnel_yield=0.5, stage_rates={"search": r, "act": None})
