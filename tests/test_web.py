from unittest.mock import patch, MagicMock

import pytest
from fastapi.testclient import TestClient

from prompt_helper.llm import LLMError
from prompt_helper.web.app import app, _sessions

client = TestClient(app)


@pytest.fixture(autouse=True)
def isolate(tmp_path, monkeypatch):
    """Clear sessions and redirect history to temp dir for each test."""
    _sessions.clear()
    import prompt_helper.history as hist_module
    monkeypatch.setattr(hist_module, "HISTORY_DIR", tmp_path)
    monkeypatch.setattr(hist_module, "HISTORY_FILE", tmp_path / "history.json")
    monkeypatch.delenv("PROMPT_HELPER_NO_HISTORY", raising=False)
    yield
    _sessions.clear()


# ── /api/session ─────────────────────────────────────────────────────────────

@patch("prompt_helper.web.app.llm")
def test_start_session_returns_draft(mock_llm):
    def set_draft(state):
        state.draft = "Draft prompt"

    mock_llm.draft_prompt.side_effect = set_draft

    res = client.post("/api/session", json={"description": "Write a blog post"})
    assert res.status_code == 200
    data = res.json()
    assert "session_id" in data
    assert data["draft"] == "Draft prompt"


@patch("prompt_helper.web.app.llm")
def test_start_session_empty_description(mock_llm):
    res = client.post("/api/session", json={"description": "   "})
    assert res.status_code == 422


@patch("prompt_helper.web.app.llm")
def test_start_session_llm_error(mock_llm):
    mock_llm.draft_prompt.side_effect = LLMError("Bad token")
    res = client.post("/api/session", json={"description": "test"})
    assert res.status_code == 502
    assert "Bad token" in res.json()["detail"]


# ── /api/session/{id}/questions ───────────────────────────────────────────────

@patch("prompt_helper.web.app.llm")
def test_get_questions(mock_llm):
    def set_draft(state):
        state.draft = "Draft"

    mock_llm.draft_prompt.side_effect = set_draft
    mock_llm.ask_clarifying_questions.return_value = ["Q1?", "Q2?"]

    # Create session first
    start = client.post("/api/session", json={"description": "test"})
    sid = start.json()["session_id"]

    res = client.post(f"/api/session/{sid}/questions")
    assert res.status_code == 200
    assert res.json()["questions"] == ["Q1?", "Q2?"]


def test_get_questions_unknown_session():
    res = client.post("/api/session/nonexistent/questions")
    assert res.status_code == 404


# ── /api/session/{id}/refine ──────────────────────────────────────────────────

@patch("prompt_helper.web.app.llm")
def test_refine_adds_qa_and_returns_new_questions(mock_llm):
    def set_draft(state):
        state.draft = "Draft"

    mock_llm.draft_prompt.side_effect = set_draft
    mock_llm.refine_draft.side_effect = lambda state: None  # no-op
    mock_llm.ask_clarifying_questions.return_value = ["New Q?"]

    start = client.post("/api/session", json={"description": "test"})
    sid = start.json()["session_id"]

    res = client.post(
        f"/api/session/{sid}/refine",
        json={"pairs": [{"question": "Old Q?", "answer": "My answer"}]},
    )
    assert res.status_code == 200
    assert res.json()["questions"] == ["New Q?"]
    # Response includes a draft field
    assert "draft" in res.json()

    # Verify Q&A was stored
    from prompt_helper.web.app import _sessions
    state = _sessions[sid]
    assert len(state.qa_history) == 1
    assert state.qa_history[0].answer == "My answer"


@patch("prompt_helper.web.app.llm")
def test_refine_with_extra_context(mock_llm):
    def set_draft(state):
        state.draft = "Draft"

    mock_llm.draft_prompt.side_effect = set_draft
    mock_llm.refine_draft.side_effect = lambda state: None
    mock_llm.ask_clarifying_questions.return_value = ["Follow-up?"]

    start = client.post("/api/session", json={"description": "test"})
    sid = start.json()["session_id"]

    res = client.post(
        f"/api/session/{sid}/refine",
        json={"pairs": [], "extra_context": "Keep it under 200 words"},
    )
    assert res.status_code == 200

    from prompt_helper.web.app import _sessions
    state = _sessions[sid]
    # Extra context stored as __extra__ Q&A pair
    extra = [qa for qa in state.qa_history if qa.question == "__extra__"]
    assert len(extra) == 1
    assert extra[0].answer == "Keep it under 200 words"


# ── /api/session/{id}/finalize ────────────────────────────────────────────────

@patch("prompt_helper.web.app.llm")
def test_finalize_returns_final_prompt_and_removes_session(mock_llm):
    def set_draft(state):
        state.draft = "Draft"

    def do_finalize(state):
        state.final = "Final polished prompt"

    mock_llm.draft_prompt.side_effect = set_draft
    mock_llm.finalize_prompt.side_effect = do_finalize
    mock_llm.generate_title.return_value = "Polished Final Prompt"

    start = client.post("/api/session", json={"description": "test"})
    sid = start.json()["session_id"]

    res = client.post(f"/api/session/{sid}/finalize", json={"pairs": []})
    assert res.status_code == 200
    assert res.json()["final"] == "Final polished prompt"

    # Session should be cleaned up
    from prompt_helper.web.app import _sessions
    assert sid not in _sessions


def test_finalize_unknown_session():
    res = client.post("/api/session/ghost/finalize", json={"pairs": []})
    assert res.status_code == 404


# ── GET / and /history ────────────────────────────────────────────────────────

def test_index_serves_html():
    res = client.get("/")
    assert res.status_code == 200
    assert "text/html" in res.headers["content-type"]
    assert "PromptHelper" in res.text


def test_history_page_serves_html():
    res = client.get("/history")
    assert res.status_code == 200
    assert "text/html" in res.headers["content-type"]


# ── /api/history ──────────────────────────────────────────────────────────────

def test_get_history_empty():
    res = client.get("/api/history")
    assert res.status_code == 200
    assert res.json() == []


@patch("prompt_helper.web.app.llm")
def test_get_history_after_finalize(mock_llm):
    def set_draft(state): state.draft = "Draft"
    def do_finalize(state): state.final = "Final"
    mock_llm.draft_prompt.side_effect = set_draft
    mock_llm.finalize_prompt.side_effect = do_finalize
    mock_llm.generate_title.return_value = "Generated Prompt Title"

    start = client.post("/api/session", json={"description": "test"})
    sid = start.json()["session_id"]
    client.post(f"/api/session/{sid}/finalize", json={"pairs": []})

    res = client.get("/api/history")
    assert res.status_code == 200
    entries = res.json()
    assert len(entries) == 1
    assert entries[0]["final"] == "Final"
    assert entries[0]["source"] == "web"
    assert entries[0]["name"] == "Generated Prompt Title"


@patch("prompt_helper.web.app.llm")
def test_get_history_entry_by_id(mock_llm):
    def set_draft(state): state.draft = "Draft"
    def do_finalize(state): state.final = "Final"
    mock_llm.draft_prompt.side_effect = set_draft
    mock_llm.finalize_prompt.side_effect = do_finalize
    mock_llm.generate_title.return_value = "A Title"

    start = client.post("/api/session", json={"description": "test"})
    sid = start.json()["session_id"]
    client.post(f"/api/session/{sid}/finalize", json={"pairs": []})

    entries = client.get("/api/history").json()
    entry_id = entries[0]["id"]

    res = client.get(f"/api/history/{entry_id}")
    assert res.status_code == 200
    assert res.json()["id"] == entry_id


def test_get_history_entry_not_found():
    res = client.get("/api/history/nonexistent-id")
    assert res.status_code == 404


@patch("prompt_helper.web.app.llm")
def test_delete_history_entry(mock_llm):
    def set_draft(state): state.draft = "Draft"
    def do_finalize(state): state.final = "Final"
    mock_llm.draft_prompt.side_effect = set_draft
    mock_llm.finalize_prompt.side_effect = do_finalize
    mock_llm.generate_title.return_value = "A Title"

    start = client.post("/api/session", json={"description": "test"})
    sid = start.json()["session_id"]
    client.post(f"/api/session/{sid}/finalize", json={"pairs": []})

    entries = client.get("/api/history").json()
    assert len(entries) == 1
    entry_id = entries[0]["id"]

    res = client.delete(f"/api/history/{entry_id}")
    assert res.status_code == 200
    assert res.json()["deleted"] == entry_id

    assert client.get("/api/history").json() == []


def test_delete_history_entry_not_found():
    res = client.delete("/api/history/nonexistent-id")
    assert res.status_code == 404


@patch("prompt_helper.web.app.llm")
def test_clear_history(mock_llm):
    def set_draft(state): state.draft = "Draft"
    def do_finalize(state): state.final = "Final"
    mock_llm.draft_prompt.side_effect = set_draft
    mock_llm.finalize_prompt.side_effect = do_finalize
    mock_llm.generate_title.return_value = "A Title"

    for _ in range(3):
        start = client.post("/api/session", json={"description": "test"})
        sid = start.json()["session_id"]
        client.post(f"/api/session/{sid}/finalize", json={"pairs": []})

    assert len(client.get("/api/history").json()) == 3

    res = client.delete("/api/history")
    assert res.status_code == 204

    assert client.get("/api/history").json() == []


# ── /api/session/{id}/optimize ────────────────────────────────────────────────

@patch("prompt_helper.web.app.llm")
def test_optimize_returns_suggestions(mock_llm):
    def set_draft(state): state.draft = "Draft prompt"
    mock_llm.draft_prompt.side_effect = set_draft
    mock_llm.optimize_prompt.return_value = [
        {"id": "cot", "type": "Chain-of-Thought", "title": "Add reasoning", "description": "Think step by step."},
        {"id": "persona", "type": "Persona", "title": "Expert role", "description": "Act as a senior engineer."},
    ]

    start = client.post("/api/session", json={"description": "test"})
    sid = start.json()["session_id"]

    res = client.post(f"/api/session/{sid}/optimize")
    assert res.status_code == 200
    data = res.json()
    assert len(data["suggestions"]) == 2
    assert data["suggestions"][0]["id"] == "cot"
    assert data["suggestions"][1]["type"] == "Persona"


def test_optimize_unknown_session():
    res = client.post("/api/session/ghost/optimize")
    assert res.status_code == 404


# ── /api/session/{id}/apply-optimizations ─────────────────────────────────────

@patch("prompt_helper.web.app.llm")
def test_apply_optimizations_updates_draft(mock_llm):
    def set_draft(state): state.draft = "Original draft"
    mock_llm.draft_prompt.side_effect = set_draft
    mock_llm.apply_optimizations.return_value = "Improved draft with chain-of-thought"

    start = client.post("/api/session", json={"description": "test"})
    sid = start.json()["session_id"]

    suggestions = [{"id": "cot", "type": "Chain-of-Thought", "title": "Add reasoning", "description": "Think."}]
    res = client.post(f"/api/session/{sid}/apply-optimizations", json={"suggestions": suggestions})
    assert res.status_code == 200
    assert res.json()["draft"] == "Improved draft with chain-of-thought"

    from prompt_helper.web.app import _sessions
    assert _sessions[sid].draft == "Improved draft with chain-of-thought"


def test_apply_optimizations_empty_suggestions():
    with patch("prompt_helper.web.app.llm") as mock_llm:
        mock_llm.draft_prompt.side_effect = lambda s: setattr(s, "draft", "D")
        start = client.post("/api/session", json={"description": "test"})
        sid = start.json()["session_id"]

    res = client.post(f"/api/session/{sid}/apply-optimizations", json={"suggestions": []})
    assert res.status_code == 422


def test_apply_optimizations_unknown_session():
    suggestions = [{"id": "cot", "type": "CoT", "title": "T", "description": "D"}]
    res = client.post("/api/session/ghost/apply-optimizations", json={"suggestions": suggestions})
    assert res.status_code == 404
