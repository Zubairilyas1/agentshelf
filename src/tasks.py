"""Load template configuration and neutral, stratified Lab tasks."""
from __future__ import annotations

import json
import random
from collections import Counter, defaultdict
from pathlib import Path

from src.schemas import Site, Split, Task, Template, TemplateId

ROOT = Path(__file__).resolve().parents[1]
NEEDS = {
    "clinic": ("saturday_visit", "fee_budget", "kids_dentist", "emergency", "cosmetic", "insurance_parking"),
    "ecommerce": ("price", "material", "size", "delivery", "returns", "checkout"),
    "saas": ("pricing", "trial", "features", "integrations", "support", "cancellation"),
}


def load_template(tid: TemplateId) -> Template:
    path = ROOT / "templates" / f"{tid}.json"
    return Template.model_validate_json(path.read_text(encoding="utf-8"))


def load_tasks(tid: TemplateId) -> list[Task]:
    path = ROOT / "data" / "tasks" / f"{tid}.json"
    tasks = [Task.model_validate(x) for x in json.loads(path.read_text(encoding="utf-8"))]
    if any(task.split is None for task in tasks):
        tasks = split_tasks(tasks)
    return tasks


def split_tasks(tasks: list[Task], seed: int = 42) -> list[Task]:
    """Assign one task from each need to each split without mutating input."""
    by_need: dict[str, list[Task]] = defaultdict(list)
    for task in tasks:
        by_need[task.need].append(task)
    rng = random.Random(seed)
    assignments: dict[str, Split] = {}
    for need in sorted(by_need):
        pair = sorted(by_need[need], key=lambda task: task.id)
        if len(pair) != 2:
            raise ValueError(f"Need {need!r} must have exactly two tasks")
        rng.shuffle(pair)
        assignments[pair[0].id] = "diagnosis"
        assignments[pair[1].id] = "verification"
    return [task.model_copy(update={"split": assignments[task.id]}) for task in tasks]


def get_split(tasks: list[Task], split: Split) -> list[Task]:
    return [task for task in tasks if task.split == split]


def validate_tasks(tasks: list[Task], sites: list[Site]) -> list[str]:
    errors: list[str] = []
    ids = {site.id for site in sites}
    if len(tasks) != 12:
        errors.append("Expected exactly 12 tasks")
    if len({task.id for task in tasks}) != len(tasks):
        errors.append("Task IDs must be unique")
    if Counter(task.split for task in tasks) != {"diagnosis": 6, "verification": 6}:
        errors.append("Expected a 6/6 diagnosis/verification split")
    templates = {task.template for task in tasks}
    if len(templates) != 1:
        errors.append("Tasks must belong to one template")
    expected_needs = NEEDS.get(next(iter(templates)), ()) if len(templates) == 1 else ()
    if set(task.need for task in tasks) != set(expected_needs):
        errors.append("Tasks must cover the six template needs")
    for need in expected_needs:
        if Counter(task.split for task in tasks if task.need == need) != {"diagnosis": 1, "verification": 1}:
            errors.append(f"Need {need} must have one task in each split")
    for task in tasks:
        if not task.persona.strip() or not task.constraints or not task.locale:
            errors.append(f"{task.id}: persona, constraints and locale required")
        if not task.satisfiable_by or not (set(task.satisfiable_by) & ids):
            errors.append(f"{task.id}: no participating site can satisfy the task")
    return errors
