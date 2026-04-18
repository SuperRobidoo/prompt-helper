import os
import pytest


@pytest.fixture(autouse=True)
def no_history(monkeypatch):
    """Prevent any test from writing to the real ~/.prompt-helper/history.json."""
    monkeypatch.setenv("PROMPT_HELPER_NO_HISTORY", "1")
