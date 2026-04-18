import json
from unittest.mock import patch
from pathlib import Path

import pytest

from prompt_helper.prompt import Prompt, QAPair


@pytest.fixture(autouse=True)
def isolated_history(tmp_path, monkeypatch):
    """Redirect HISTORY_FILE to a temp directory and allow writes for every test."""
    import prompt_helper.history as hist_module
    monkeypatch.setattr(hist_module, "HISTORY_DIR", tmp_path)
    monkeypatch.setattr(hist_module, "HISTORY_FILE", tmp_path / "history.json")
    monkeypatch.delenv("PROMPT_HELPER_NO_HISTORY", raising=False)
    yield


def _make_state(description="Write a blog post", final="Final prompt text"):
    state = Prompt(description=description)
    state.draft = "Draft text"
    state.final = final
    state.add_qa("What tone?", "Casual")
    return state


# ── save_entry ────────────────────────────────────────────────────────────────

def test_save_entry_creates_file():
    from prompt_helper import history as hist
    state = _make_state()
    hist.save_entry(state, "cli")
    assert hist.HISTORY_FILE.exists()


def test_save_entry_records_fields():
    from prompt_helper import history as hist
    state = _make_state(description="My description", final="My final")
    hist.save_entry(state, "web")
    entries = hist.load_entries()
    assert len(entries) == 1
    e = entries[0]
    assert e["source"] == "web"
    assert e["description"] == "My description"
    assert e["final"] == "My final"
    assert e["draft"] == "Draft text"
    assert len(e["qa_history"]) == 1
    assert e["qa_history"][0]["question"] == "What tone?"
    assert "id" in e
    assert "created_at" in e


def test_save_entry_stores_name_when_provided():
    from prompt_helper import history as hist
    state = _make_state(description="Write a blog post")
    hist.save_entry(state, "cli", name="Engaging AI Blog Post")
    e = hist.load_entries()[0]
    assert e["name"] == "Engaging AI Blog Post"
    assert e["description"] == "Write a blog post"


def test_save_entry_falls_back_to_description_when_no_name():
    from prompt_helper import history as hist
    state = _make_state(description="Write a blog post")
    hist.save_entry(state, "cli")
    e = hist.load_entries()[0]
    assert e["name"] == "Write a blog post"

def test_save_entry_prepends_newest_first():
    from prompt_helper import history as hist
    hist.save_entry(_make_state(final="First"), "cli")
    hist.save_entry(_make_state(final="Second"), "cli")
    entries = hist.load_entries()
    assert entries[0]["final"] == "Second"
    assert entries[1]["final"] == "First"


def test_save_entry_multiple_appends():
    from prompt_helper import history as hist
    for i in range(5):
        hist.save_entry(_make_state(final=f"Prompt {i}"), "cli")
    assert len(hist.load_entries()) == 5


def test_save_entry_caps_at_500():
    import prompt_helper.history as hist_module
    from prompt_helper import history as hist

    # Pre-populate with 500 entries directly in the temp file
    fake_entries = [{"id": str(i), "final": f"P{i}", "qa_history": []} for i in range(500)]
    hist_module.HISTORY_FILE.parent.mkdir(parents=True, exist_ok=True)
    hist_module.HISTORY_FILE.write_text(json.dumps(fake_entries), encoding="utf-8")

    # Saving one more should keep the total at 500 (newest wins)
    hist.save_entry(_make_state(final="New entry"), "cli")
    entries = hist.load_entries()
    assert len(entries) == 500
    assert entries[0]["final"] == "New entry"


# ── load_entries ──────────────────────────────────────────────────────────────

def test_load_entries_returns_empty_when_no_file():
    from prompt_helper import history as hist
    assert hist.load_entries() == []


def test_load_entries_handles_corrupt_file(tmp_path, monkeypatch):
    import prompt_helper.history as hist_module
    hist_file = tmp_path / "history.json"
    hist_file.write_text("not valid json", encoding="utf-8")
    monkeypatch.setattr(hist_module, "HISTORY_FILE", hist_file)
    from prompt_helper import history as hist
    assert hist.load_entries() == []


# ── delete_entry ──────────────────────────────────────────────────────────────

def test_delete_entry_removes_correct_entry():
    from prompt_helper import history as hist
    hist.save_entry(_make_state(final="Keep me"), "cli")
    hist.save_entry(_make_state(final="Delete me"), "cli")
    entries = hist.load_entries()
    delete_id = entries[0]["id"]  # newest = "Delete me"
    result = hist.delete_entry(delete_id)
    assert result is True
    remaining = hist.load_entries()
    assert len(remaining) == 1
    assert remaining[0]["final"] == "Keep me"


def test_delete_entry_returns_false_for_unknown_id():
    from prompt_helper import history as hist
    hist.save_entry(_make_state(), "cli")
    assert hist.delete_entry("nonexistent-id") is False
    assert len(hist.load_entries()) == 1


# ── clear_entries ─────────────────────────────────────────────────────────────

def test_clear_entries_removes_file():
    from prompt_helper import history as hist
    hist.save_entry(_make_state(), "cli")
    assert hist.HISTORY_FILE.exists()
    hist.clear_entries()
    assert not hist.HISTORY_FILE.exists()
    assert hist.load_entries() == []


def test_clear_entries_noop_when_no_file():
    from prompt_helper import history as hist
    # Should not raise even if file doesn't exist
    hist.clear_entries()
