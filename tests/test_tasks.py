from __future__ import annotations

import re
from pathlib import Path

from bs4 import BeautifulSoup

from src import tasks
from src.mock import mock_sites
from src.pipeline import load_lab
from src.schemas import Task


def test_templates_and_clinic_tasks() -> None:
    assert [tasks.load_template(name).id for name in ("clinic", "ecommerce", "saas")] == [
        "clinic", "ecommerce", "saas"]
    clinic = tasks.load_tasks("clinic")
    assert len(clinic) == 12
    assert tasks.validate_tasks(clinic, mock_sites()) == []
    assert len(tasks.get_split(clinic, "diagnosis")) == 6
    assert len(tasks.get_split(clinic, "verification")) == 6
    assert all("Lab Dental Care" not in task.persona for task in clinic)


def test_split_is_deterministic_and_rejects_unsatisfiable_task() -> None:
    original = [task.model_copy(update={"split": None}) for task in tasks.load_tasks("clinic")]
    first = tasks.split_tasks(original)
    assert [task.split for task in first] == [task.split for task in tasks.split_tasks(original)]
    assert all(task.split is None for task in original)
    bad = first.copy()
    bad[0] = Task.model_validate({**bad[0].model_dump(), "satisfiable_by": ["absent"]})
    assert any("no participating site" in issue for issue in tasks.validate_tasks(bad, mock_sites()))


def test_whitening_tasks_fit_declared_competitor_price() -> None:
    root = Path(__file__).resolve().parents[1]
    html = (root / "lab" / "sites" / "comp-a" / "fees.html").read_text(encoding="utf-8")
    text = BeautifulSoup(html, "lxml").get_text(" ", strip=True)
    match = re.search(r"Teeth Whitening:\s*PKR\s*([\d,]+)", text, re.IGNORECASE)
    assert match is not None
    whitening_price = int(match.group(1).replace(",", ""))
    for task in tasks.load_tasks("clinic"):
        if task.need == "cosmetic" and "comp-a" in task.satisfiable_by:
            assert task.budget is None or task.budget >= whitening_price, task.id


def test_p2_task_sets_cover_six_needs_with_a_sealed_half() -> None:
    for template_id in ("ecommerce", "saas"):
        loaded = tasks.load_tasks(template_id)
        assert len(loaded) == 12
        assert {task.need for task in loaded} == set(tasks.NEEDS[template_id])
        for need in tasks.NEEDS[template_id]:
            pair = [task for task in loaded if task.need == need]
            assert {task.split for task in pair} == {"diagnosis", "verification"}
        assert all(task.template == template_id for task in loaded)
        assert all(task.satisfiable_by for task in loaded)


def test_task_validation_rejects_wrong_template_need() -> None:
    clinic = tasks.load_tasks("clinic")
    bad = clinic.copy()
    bad[0] = bad[0].model_copy(update={"need": "unexpected"})
    assert "Tasks must cover the six template needs" in tasks.validate_tasks(bad, mock_sites())


def test_p2_tasks_load_with_registered_lab_sites() -> None:
    for template_id in ("ecommerce", "saas"):
        for phase in ("before", "after"):
            sites, template, loaded = load_lab(phase, template_id)
            assert template.id == template_id
            assert len([site for site in sites if site.role == "customer"]) == 1
            assert len(sites) == 3
            assert tasks.validate_tasks(loaded, sites) == []
