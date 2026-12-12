from __future__ import annotations

import re
from pathlib import Path

from bs4 import BeautifulSoup

from src import tasks
from src.mock import mock_sites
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
