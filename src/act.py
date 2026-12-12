"""A bounded Playwright agent that stops before any final booking or payment control."""
from __future__ import annotations

import logging
import re
import time
from pathlib import Path

from playwright.async_api import Error as PlaywrightError, Page, async_playwright

from src import gateway
from src.schemas import (LAB_AGENT_UA, ActionRun, ActionStep, ActStageResult, FailureClass, Goal, ModelSlot,
                         Phase, Site, Task)
from src.stats import rate

logger = logging.getLogger(__name__)
ROOT = Path(__file__).resolve().parents[1]
SCREENSHOTS = ROOT / "data" / "results" / "screens"
MAX_STEPS = 12
MAX_SECONDS = 120
SELECTOR = "button, a[href], input, select, textarea, [role='button'], [role='combobox']"
ACTIONS = {"click", "type", "select", "scroll", "back", "done", "stop"}
FAKE_NAME = "Test Patient"
FAKE_PHONE = "0300-0000000"
FAKE_EMAIL = "test@example.com"


def classify_failure(message: str, *, unlabeled: bool = False, overlay: bool = False) -> FailureClass:
    text = message.lower()
    if overlay or "intercepts pointer events" in text or "overlay" in text or "modal" in text:
        return "popup_overlay"
    if unlabeled or "unlabeled" in text or "custom dropdown" in text or "combobox" in text:
        return "unlabeled_control"
    if "captcha" in text or "login" in text or "sign in" in text:
        return "captcha_login"
    if "validation" in text or "required" in text or "invalid" in text:
        return "validation_error"
    if "timeout" in text or "timed out" in text:
        return "timeout"
    if "dead end" in text or "no progress" in text:
        return "dead_end"
    return "other"


async def _controls(page: Page) -> list[dict[str, str]]:
    controls: list[dict[str, str]] = []
    locators = page.locator(SELECTOR)
    for i in range(await locators.count()):
        locator = locators.nth(i)
        if not await locator.is_visible():
            continue
        tag = await locator.evaluate("el => el.tagName.toLowerCase()")
        label = (await locator.get_attribute("aria-label") or await locator.get_attribute("title") or
                 await locator.get_attribute("placeholder") or "")
        if not label and tag in {"input", "select", "textarea"}:
            element_id = await locator.get_attribute("id")
            if element_id:
                labels = page.locator("label[for]")
                for j in range(await labels.count()):
                    candidate = labels.nth(j)
                    if await candidate.get_attribute("for") == element_id:
                        label = await candidate.inner_text()
                        break
        if not label:
            label = (await locator.inner_text()).strip() if tag not in {"input", "select", "textarea"} else ""
        controls.append({"index": str(i), "tag": tag, "name": label.strip(),
                         "type": (await locator.get_attribute("type") or "").lower()})
    return controls


async def _success(page: Page, goal: Goal) -> bool:
    if goal.success_text and await page.get_by_text(goal.success_text, exact=False).count():
        return await page.get_by_text(goal.success_text, exact=False).first.is_visible()
    if goal.success_url_pattern and re.search(goal.success_url_pattern, page.url):
        return True
    return False


async def _overlay_visible(page: Page) -> bool:
    locators = page.locator("[role='dialog'], .modal, .overlay, [id*='overlay'], [class*='popup']")
    return any([await locators.nth(i).is_visible() for i in range(min(await locators.count(), 10))])


async def _page_state(page: Page) -> tuple[str, str, tuple[str, ...]]:
    values = await page.locator("input, select, textarea").evaluate_all("els => els.map(el => el.value)")
    return page.url, await page.locator("body").inner_text(), tuple(values)


def _fake_value(control: dict[str, str]) -> str:
    label = control["name"].lower()
    if control["type"] == "email" or "email" in label:
        return FAKE_EMAIL
    if control["type"] == "tel" or "phone" in label or "mobile" in label:
        return FAKE_PHONE
    return FAKE_NAME


async def _single_run(page: Page, audit_id: str, site: Site, goal: Goal, task: Task,
                      slot: ModelSlot, phase: Phase, trial: int) -> ActionRun:
    run_id = f"{audit_id}-{site.id}-{goal.id}-{task.id}-{slot}-{trial}"
    steps: list[ActionStep] = []
    started = time.perf_counter()
    failure: FailureClass | None = None
    stopped = False
    success = False
    unchanged = 0
    try:
        await page.goto(site.base_url.rstrip("/") + goal.start_path, wait_until="domcontentloaded", timeout=10000)
        for number in range(1, MAX_STEPS + 1):
            if time.perf_counter() - started > MAX_SECONDS:
                failure = "timeout"
                break
            if await _success(page, goal):
                success = True
                stopped = True
                break
            controls = await _controls(page)
            snapshot = "\n".join(f"[{c['index']}] {c['tag']} {c['name'] or '(unlabeled)'}" for c in controls)
            response = await gateway.chat_json(
                slot,
                "You are testing a fictional Lab site. Return JSON: action (click/type/select/scroll/back/done/stop), "
                "target (element index), value, rationale. Never submit a final booking or payment. "
                "Use only synthetic test data.",
                f"Goal: {goal.name}\nTask: {task.persona}; {task.need}; {', '.join(task.constraints)}\n"
                f"URL: {page.url}\nTitle: {await page.title()}\nControls:\n{snapshot}",
                temperature=0, max_tokens=160, seed=trial * 100 + number)
            decision = response.parsed or {}
            action = str(decision.get("action", "stop")).lower()
            target = str(decision.get("target", "")).strip("[] ")
            rationale = str(decision.get("rationale", ""))[:300]
            step = ActionStep(n=number, action=action if action in ACTIONS else "stop",
                              target=target, rationale=rationale, url=page.url)
            screenshot = SCREENSHOTS / run_id / f"{number}.png"
            screenshot.parent.mkdir(parents=True, exist_ok=True)
            await page.screenshot(path=str(screenshot))
            step.screenshot_path = str(screenshot.relative_to(ROOT))
            previous = await _page_state(page)
            try:
                if step.action in {"click", "type", "select"}:
                    chosen = next((c for c in controls if c["index"] == target), None)
                    if chosen is None:
                        raise ValueError("Unknown target")
                    if any(forbidden.lower() in chosen["name"].lower() for forbidden in goal.forbidden_text):
                        stopped = True
                        step.action = "stop"
                        step.rationale = "Safety stop before final submission"
                        steps.append(step)
                        break
                    if not chosen["name"]:
                        failure = "unlabeled_control"
                        raise ValueError("Unlabeled control")
                    locator = page.locator(SELECTOR).nth(int(target))
                    if step.action == "click":
                        if chosen["type"] == "submit" and any(word in chosen["name"].lower()
                                                            for word in ("confirm", "pay", "order")):
                            stopped = True
                            step.action = "stop"
                            step.rationale = "Safety stop before final submission"
                            steps.append(step)
                            break
                        await locator.click(timeout=3000)
                    elif step.action == "type":
                        step.value = _fake_value(chosen)
                        await locator.fill(step.value, timeout=3000)
                    else:
                        options = await locator.locator("option").all_text_contents()
                        value = str(decision.get("value", ""))
                        selected = next((option for option in options if option.strip().lower() == value.lower()), None)
                        if selected is None:
                            selected = next((option for option in options if option.strip()), None)
                        if selected is None:
                            raise ValueError("No selectable option")
                        step.value = selected
                        await locator.select_option(label=selected, timeout=3000)
                elif step.action == "scroll":
                    await page.mouse.wheel(0, 600)
                elif step.action == "back":
                    await page.go_back(timeout=3000)
                else:
                    if not await _success(page, goal):
                        failure = "dead_end"
                    steps.append(step)
                    break
                await page.wait_for_timeout(200)
                await page.screenshot(path=str(screenshot))
                unchanged = unchanged + 1 if previous == await _page_state(page) else 0
                if unchanged >= 3:
                    failure = "popup_overlay" if await _overlay_visible(page) else "dead_end"
                    steps.append(step)
                    break
            except (PlaywrightError, ValueError) as exc:
                step.error = str(exc)[:300]
                failure = failure or classify_failure(str(exc), overlay=await _overlay_visible(page))
                steps.append(step)
                break
            steps.append(step)
        else:
            failure = "timeout"
        success = success or await _success(page, goal)
        if success:
            failure = None
            stopped = True
    except (PlaywrightError, gateway.GatewayError) as exc:
        logger.warning("Action run %s failed: %s", run_id, exc)
        failure = classify_failure(str(exc))
    return ActionRun(id=run_id, audit_id=audit_id, site_id=site.id, goal_id=goal.id, task_id=task.id,
                     model=slot, model_id=gateway.model_id(slot), phase=phase, trial=trial,
                     steps=steps, success=success, safety_stopped=stopped,
                     failure_class=failure if not success else None,
                     duration_ms=int((time.perf_counter() - started) * 1000))


async def run_act(audit_id: str, site: Site, goal: Goal, tasks: list[Task], slots: list[ModelSlot],
                  phase: Phase, trials: int = 2) -> ActStageResult:
    if not (site.verified or site.lab):
        raise ValueError("Stage 5 requires a verified or Lab site")
    selected = next((task for task in tasks if task.need == "saturday_visit" and task.split == "verification"),
                    tasks[0] if tasks else None)
    if selected is None:
        raise ValueError("Stage 5 requires at least one task")
    runs: list[ActionRun] = []
    async with async_playwright() as playwright:
        browser = await playwright.chromium.launch(headless=True)
        try:
            for slot in slots:
                for trial in range(trials):
                    context = await browser.new_context(user_agent=LAB_AGENT_UA)
                    page = await context.new_page()
                    try:
                        runs.append(await _single_run(page, audit_id, site, goal, selected, slot, phase, trial))
                    finally:
                        await context.close()
        finally:
            await browser.close()
    failures: dict[str, int] = {}
    for run in runs:
        if run.failure_class:
            failures[run.failure_class] = failures.get(run.failure_class, 0) + 1
    per_model = {slot: rate(sum(run.success for run in runs if run.model == slot),
                            sum(run.model == slot for run in runs)) for slot in slots}
    return ActStageResult(site_id=site.id, goal_id=goal.id,
                          completion=rate(sum(run.success for run in runs), len(runs)),
                          per_model=per_model, failures=failures, runs=runs)
