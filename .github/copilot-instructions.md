# Copilot Instructions

## Project Overview

**PromptHelper** is a Python terminal CLI app that helps users craft high-quality prompts for LLMs. The workflow:

1. User provides a short description of what they want
2. The app calls the **Gemini API** to transform it into a structured draft prompt
3. The app interactively asks clarifying questions to refine the prompt (multiple rounds)
4. A final, polished prompt is produced and copied to the clipboard (or printed for copy-paste)

## Tech Stack

- **Language**: Python 3.12+
- **Package manager**: [`uv`](https://github.com/astral-sh/uv) — use `uv` for all installs, not `pip` directly
- **LLM provider**: Google Gemini (`google-generativeai` SDK)
- **CLI framework**: (e.g., `typer` or `click` — to be confirmed by repo)
- **Config**: API key stored in `.env` via `python-dotenv`

## Environment Setup

```bash
uv sync                  # install all dependencies
cp .env.example .env     # then add GEMINI_API_KEY
```

## Commands

```bash
uv run python -m prompt_helper          # run the app
uv run pytest                           # run all tests
uv run pytest tests/test_foo.py::test_bar  # run a single test
uv run ruff check .                     # lint
uv run ruff format .                    # format
```

## Architecture

```
prompt_helper/
  __main__.py       # entry point, CLI arg parsing
  cli.py            # interactive terminal loop (questions → iteration → finalize)
  llm.py            # Gemini API client wrapper (draft, clarify, finalize calls)
  prompt.py         # Prompt state model (tracks draft, Q&A history, final output)
  config.py         # loads .env, exposes settings
tests/
  ...
```

### Core flow

`__main__` → `cli.run_session(description)` → `llm.draft_prompt()` → loop: `llm.ask_clarifying_questions()` + user answers → `llm.finalize_prompt()` → output to terminal / clipboard

### LLM interaction pattern

All Gemini calls go through `llm.py`. Each call passes the full conversation history (draft + prior Q&A rounds) so the model has context for iteration. System prompts live as module-level constants in `llm.py`.

## Key Conventions

- `Prompt` dataclass in `prompt.py` is the single source of truth for session state — pass it by reference across modules rather than threading individual strings.
- Clarifying questions are returned as a structured list from Gemini (JSON mode); parse with the helper in `llm.py` before displaying to the user.
- User-facing terminal output uses `rich` for formatting; raw `print()` is reserved for the final prompt output so it can be piped cleanly.
- `.env` is never committed; `.env.example` documents required keys (`GEMINI_API_KEY`).
- Tests mock the Gemini client at the `llm.py` boundary — don't let real API calls happen in tests.
