from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from prompt_helper.llm import LLMError


def _make_llm_mock(draft="Draft prompt", questions=None, final="Final prompt"):
    mock_llm = MagicMock()

    def set_draft(state):
        state.draft = draft
        return state.draft

    def ask_questions(state):
        return questions if questions is not None else ["What tone?"]

    def do_finalize(state):
        state.final = final
        return state.final

    mock_llm.draft_prompt.side_effect = set_draft
    mock_llm.ask_clarifying_questions.side_effect = ask_questions
    mock_llm.finalize_prompt.side_effect = do_finalize
    mock_llm.LLMError = LLMError
    return mock_llm


@patch("prompt_helper.cli.pyperclip")
@patch("prompt_helper.cli.RichPrompt")
@patch("prompt_helper.cli.console")
@patch("prompt_helper.cli.llm")
def test_run_session_basic(mock_llm, mock_console, mock_rich_prompt, mock_pyperclip):
    llm_mock = _make_llm_mock()
    mock_llm.draft_prompt.side_effect = llm_mock.draft_prompt.side_effect
    mock_llm.ask_clarifying_questions.side_effect = llm_mock.ask_clarifying_questions.side_effect
    mock_llm.finalize_prompt.side_effect = llm_mock.finalize_prompt.side_effect

    mock_rich_prompt.ask.side_effect = ["Casual", "n"]

    from prompt_helper.cli import run_session
    run_session("Write a blog post")

    mock_llm.draft_prompt.assert_called_once()
    mock_llm.ask_clarifying_questions.assert_called_once()
    mock_llm.finalize_prompt.assert_called_once()
    mock_pyperclip.copy.assert_called_once_with("Final prompt")


@patch("prompt_helper.cli.pyperclip")
@patch("prompt_helper.cli.RichPrompt")
@patch("prompt_helper.cli.console")
@patch("prompt_helper.cli.llm")
def test_run_session_quick(mock_llm, mock_console, mock_rich_prompt, mock_pyperclip):
    """--quick skips clarifying questions entirely."""
    llm_mock = _make_llm_mock()
    mock_llm.draft_prompt.side_effect = llm_mock.draft_prompt.side_effect
    mock_llm.finalize_prompt.side_effect = llm_mock.finalize_prompt.side_effect

    from prompt_helper.cli import run_session
    run_session("Quick test", quick=True)

    mock_llm.draft_prompt.assert_called_once()
    mock_llm.ask_clarifying_questions.assert_not_called()
    mock_llm.finalize_prompt.assert_called_once()
    mock_rich_prompt.ask.assert_not_called()


@patch("prompt_helper.cli.pyperclip")
@patch("prompt_helper.cli.RichPrompt")
@patch("prompt_helper.cli.console")
@patch("prompt_helper.cli.llm")
def test_run_session_no_questions(mock_llm, mock_console, mock_rich_prompt, mock_pyperclip):
    """When LLM returns no questions, skip straight to finalize."""
    llm_mock = _make_llm_mock(questions=[])
    mock_llm.draft_prompt.side_effect = llm_mock.draft_prompt.side_effect
    mock_llm.ask_clarifying_questions.side_effect = llm_mock.ask_clarifying_questions.side_effect
    mock_llm.finalize_prompt.side_effect = llm_mock.finalize_prompt.side_effect

    from prompt_helper.cli import run_session
    run_session("Quick test")

    mock_llm.finalize_prompt.assert_called_once()
    mock_rich_prompt.ask.assert_not_called()


@patch("prompt_helper.cli.pyperclip")
@patch("prompt_helper.cli.RichPrompt")
@patch("prompt_helper.cli.console")
@patch("prompt_helper.cli.llm")
def test_run_session_output_file(mock_llm, mock_console, mock_rich_prompt, mock_pyperclip, tmp_path):
    """--output writes the final prompt to a file."""
    llm_mock = _make_llm_mock(questions=[])
    mock_llm.draft_prompt.side_effect = llm_mock.draft_prompt.side_effect
    mock_llm.ask_clarifying_questions.side_effect = llm_mock.ask_clarifying_questions.side_effect
    mock_llm.finalize_prompt.side_effect = llm_mock.finalize_prompt.side_effect

    out_file = tmp_path / "prompt.txt"

    from prompt_helper.cli import run_session
    run_session("Output test", output=out_file)

    assert out_file.exists()
    assert out_file.read_text() == "Final prompt"


@patch("prompt_helper.cli.pyperclip")
@patch("prompt_helper.cli.RichPrompt")
@patch("prompt_helper.cli.console")
@patch("prompt_helper.cli.llm")
def test_run_session_llm_error(mock_llm, mock_console, mock_rich_prompt, mock_pyperclip):
    """LLMError is caught and exits with code 1."""
    mock_llm.draft_prompt.side_effect = LLMError("Invalid GitHub token.")

    from prompt_helper.cli import run_session
    with pytest.raises(SystemExit) as exc_info:
        run_session("Test error")

    assert exc_info.value.code == 1


@patch("prompt_helper.cli.pyperclip")
@patch("prompt_helper.cli.RichPrompt")
@patch("prompt_helper.cli.console")
@patch("prompt_helper.cli.llm")
def test_run_session_clipboard_failure(mock_llm, mock_console, mock_rich_prompt, mock_pyperclip):
    """Falls back to print when pyperclip raises."""
    llm_mock = _make_llm_mock(questions=[])
    mock_llm.draft_prompt.side_effect = llm_mock.draft_prompt.side_effect
    mock_llm.ask_clarifying_questions.side_effect = llm_mock.ask_clarifying_questions.side_effect
    mock_llm.finalize_prompt.side_effect = llm_mock.finalize_prompt.side_effect
    mock_pyperclip.copy.side_effect = Exception("no clipboard")

    from prompt_helper.cli import run_session
    run_session("Quick test")


@patch("prompt_helper.cli.pyperclip")
@patch("prompt_helper.cli.RichPrompt")
@patch("prompt_helper.cli.console")
@patch("prompt_helper.cli.llm")
def test_run_session_custom_rounds(mock_llm, mock_console, mock_rich_prompt, mock_pyperclip):
    """Custom rounds value controls how many Q&A loops are offered."""
    call_count = 0

    def ask_questions(state):
        nonlocal call_count
        call_count += 1
        return ["Q?"]

    def set_draft(state):
        state.draft = "Draft"
        return state.draft

    def do_finalize(state):
        state.final = "Final"
        return state.final

    mock_llm.draft_prompt.side_effect = set_draft
    mock_llm.ask_clarifying_questions.side_effect = ask_questions
    mock_llm.finalize_prompt.side_effect = do_finalize
    # answer question each round, then keep going (y), then answer again
    mock_rich_prompt.ask.side_effect = ["A1", "y", "A2", "y", "A3"]

    from prompt_helper.cli import run_session
    run_session("Test", rounds=3)

    assert call_count == 3


# ── --token flag ──────────────────────────────────────────────────────────────

def test_token_flag_overrides_config():
    """--token flag sets config.GITHUB_TOKEN before the LLM client is used."""
    from typer.testing import CliRunner
    from prompt_helper.__main__ import app
    from prompt_helper import config, llm

    runner = CliRunner()
    with patch("prompt_helper.__main__.run_session") as mock_run, \
         patch.object(config, "GITHUB_TOKEN", ""):
        result = runner.invoke(app, ["main", "--token", "ghp_test123", "write a haiku"])
        assert config.GITHUB_TOKEN == "ghp_test123"
        mock_run.assert_called_once()


def test_missing_token_shows_helpful_error():
    """Error message mentions both .env and --token when token is absent."""
    from typer.testing import CliRunner
    from prompt_helper.__main__ import app
    from prompt_helper import config

    runner = CliRunner()
    with patch.object(config, "GITHUB_TOKEN", ""):
        result = runner.invoke(app, ["main", "write something"])
    assert result.exit_code == 1
    assert "--token" in result.output
