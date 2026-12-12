from __future__ import annotations

import pytest
from playwright.async_api import async_playwright

from src import act
from src.schemas import Goal, LLMResponse, Site, Task


def _inputs() -> tuple[Site, Goal, Task]:
    return (Site(id="customer", role="customer", name="Lab", base_url="http://127.0.0.1:8801"),
            Goal(id="book", name="Reach review", start_path="/book.html", success_text="Review your booking"),
            Task(id="T01", template="clinic", persona="Test", need="saturday_visit", constraints=["Lahore"]))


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
