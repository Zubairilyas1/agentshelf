from __future__ import annotations

import threading
from contextlib import contextmanager
from http.server import ThreadingHTTPServer
from pathlib import Path
from typing import Iterator

import pytest
from playwright.async_api import async_playwright

from lab.server import _handler
from src import act
from src.pipeline import load_lab
from src.schemas import Goal, LLMResponse, Site, Task


def _inputs() -> tuple[Site, Goal, Task]:
    return (Site(id="customer", role="customer", name="Lab", base_url="http://127.0.0.1:8801"),
            Goal(id="book", name="Reach review", start_path="/book.html", success_text="Review your booking"),
            Task(id="T01", template="clinic", persona="Test", need="saturday_visit", constraints=["Lahore"]))


@contextmanager
def _serve_fixture(folder: str) -> Iterator[str]:
    root = Path(__file__).resolve().parents[1] / "lab" / "sites" / folder
    server = ThreadingHTTPServer(("127.0.0.1", 0), _handler(root, 0))
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{server.server_port}"
    finally:
        server.shutdown()
        thread.join(timeout=2)


@pytest.mark.asyncio
async def test_agent_never_clicks_final_booking(monkeypatch: pytest.MonkeyPatch) -> None:
    site, goal, task = _inputs()

    async def chat(*args: object, **kwargs: object) -> LLMResponse:
        return LLMResponse(text="", parsed={"action": "click", "target": "0", "rationale": "Try booking"},
                           provider="groq", model_id="fake")

    monkeypatch.setattr(act.gateway, "chat_json", chat)
    monkeypatch.setattr(act.gateway, "model_id", lambda _: "fake")
    async with async_playwright() as playwright:
        browser = await playwright.chromium.launch(headless=True)
        page = await browser.new_page()
        await page.route("**/book.html", lambda route: route.fulfill(
            body="<button onclick='window.clicked = (window.clicked || 0) + 1'>Confirm booking</button>"))
        run = await act._single_run(page, "test", site, goal, task, "groq", "before", 0)
        assert run.safety_stopped and not run.success
        assert await page.evaluate("window.clicked || 0") == 0
        assert run.steps[-1].action == "stop"
        await browser.close()


@pytest.mark.asyncio
async def test_unlabeled_control_is_classified(monkeypatch: pytest.MonkeyPatch) -> None:
    site, goal, task = _inputs()

    async def chat(*args: object, **kwargs: object) -> LLMResponse:
        return LLMResponse(text="", parsed={"action": "click", "target": "0", "rationale": "Pick time"},
                           provider="groq", model_id="fake")

    monkeypatch.setattr(act.gateway, "chat_json", chat)
    monkeypatch.setattr(act.gateway, "model_id", lambda _: "fake")
    async with async_playwright() as playwright:
        browser = await playwright.chromium.launch(headless=True)
        page = await browser.new_page()
        await page.route("**/book.html", lambda route: route.fulfill(
            body="<div role='combobox' style='width:100px;height:40px;background:#eee'></div>"))
        run = await act._single_run(page, "test", site, goal, task, "groq", "before", 0)
        assert run.failure_class == "unlabeled_control"
        await browser.close()


def test_failure_classification() -> None:
    assert act.classify_failure("Element intercepts pointer events") == "popup_overlay"
    assert act.classify_failure("CAPTCHA required") == "captcha_login"
    assert act.classify_failure("invalid phone") == "validation_error"


@pytest.mark.asyncio
async def test_real_lab_booking_stops_at_review(monkeypatch: pytest.MonkeyPatch) -> None:
    sites, template, tasks = load_lab("after")
    customer = next(site for site in sites if site.role == "customer")
    actions = [("type", "Test Patient"), ("type", "0300-0000000"),
               ("type", "test@example.com"), ("click", "Continue")]
    count = 0

    async def chat(slot: str, system: str, user: str, **kwargs: object) -> LLMResponse:
        nonlocal count
        action, name = actions[count]
        count += 1
        matching = next(line for line in user.splitlines() if line.startswith("[") and name in line)
        target = matching.split("]", 1)[0][1:]
        return LLMResponse(text="", parsed={"action": action, "target": target, "rationale": "Test fixture"},
                           provider="groq", model_id="fake")

    monkeypatch.setattr(act.gateway, "chat_json", chat)
    monkeypatch.setattr(act.gateway, "model_id", lambda _: "fake")
    with _serve_fixture("fixed-clinic") as base_url:
        customer = customer.model_copy(update={"base_url": base_url})
        result = await act.run_act("fixture", customer, template.goal_presets[0], tasks, ["groq"], "after", trials=1)
    assert result.completion.numerator == 1
    assert result.runs[0].safety_stopped
    assert [step.action for step in result.runs[0].steps] == ["type", "type", "type", "click"]


@pytest.mark.asyncio
async def test_weak_lab_overlay_blocks_booking(monkeypatch: pytest.MonkeyPatch) -> None:
    sites, template, tasks = load_lab("before")
    customer = next(site for site in sites if site.role == "customer")

    async def chat(slot: str, system: str, user: str, **kwargs: object) -> LLMResponse:
        matching = next(line for line in user.splitlines() if line.startswith("[") and "Continue" in line)
        target = matching.split("]", 1)[0][1:]
        return LLMResponse(text="", parsed={"action": "click", "target": target, "rationale": "Test fixture"},
                           provider="groq", model_id="fake")

    monkeypatch.setattr(act.gateway, "chat_json", chat)
    monkeypatch.setattr(act.gateway, "model_id", lambda _: "fake")
    with _serve_fixture("weak-clinic") as base_url:
        customer = customer.model_copy(update={"base_url": base_url})
        result = await act.run_act("fixture", customer, template.goal_presets[0], tasks, ["groq"], "before", trials=1)
    assert result.completion.numerator == 0
    assert result.runs[0].failure_class == "popup_overlay"
