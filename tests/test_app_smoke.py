"""Smoke tests for AgentRank Lab Streamlit UI in Mock Mode (WORK_DIVISION §6)."""
from __future__ import annotations

from pathlib import Path

from streamlit.testing.v1 import AppTest

APP_PATH = Path(__file__).resolve().parents[1] / "app.py"


def test_app_loads_in_mock_mode() -> None:
    """AppTest loads app.py cleanly in Mock Mode with zero unhandled exceptions."""
    at = AppTest.from_file(APP_PATH, default_timeout=20)
    at.run()
    assert not at.exception, f"Unhandled app exception: {at.exception}"
    assert any("MOCK DATA" in w.value for w in at.warning), "Expected MOCK DATA banner in Mock Mode"


def test_app_mock_full_cycle_and_guard_playground() -> None:
    """Loading full mock cycle populates all tabs and Guard Playground blocks attacks."""
    at = AppTest.from_file(APP_PATH, default_timeout=20)
    at.run()
    assert not at.exception

    # Click "Load Full Mock Before + After Cycle"
    load_btn = [b for b in at.button if "Full Mock" in b.label]
    assert load_btn, "Expected full mock cycle button in Setup tab"
    load_btn[0].click().run()
    assert not at.exception, f"Exception after loading mock bundle: {at.exception}"

    # Verify VerifyResult & FixPack are populated in session state
    assert at.session_state["audit_before"] is not None
    assert at.session_state["audit_after"] is not None
    assert at.session_state["fix_pack"] is not None
    assert at.session_state["verify_result"] is not None

    # Test Guard Playground preset + scan
    preset_btn = [b for b in at.button if b.label == "Hidden CSS injection"]
    assert preset_btn, "Expected Hidden CSS injection preset button"
    preset_btn[0].click().run()
    assert not at.exception

    scan_btn = [b for b in at.button if "Run Integrity Guard Scan" in b.label]
    assert scan_btn
    scan_btn[0].click().run()
    assert not at.exception
    assert any("GUARD BLOCKED" in e.value for e in at.error), "Expected Guard Playground to block hidden CSS injection"
