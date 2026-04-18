# PromptHelper

A Python tool that turns a rough idea into a high-quality, ready-to-use LLM prompt. Powered by **GitHub Copilot (GitHub Models API)**, it iteratively refines your prompt through a targeted Q&A loop until you're satisfied.

Available as both a **terminal CLI** and a **local web app**.

---

## How it works

1. You provide a short description of what you want
2. The AI generates a structured draft prompt
3. You answer clarifying questions to sharpen it (multiple rounds)
4. A polished final prompt is produced — copied to your clipboard or saved to a file
5. Every finalized prompt is saved to your local history with an AI-generated title

---

## Setup

**Requirements:** Python 3.12+, a GitHub Personal Access Token with Models access

```bash
# Install dependencies
uv sync

# Option A: configure via .env file
cp .env.example .env
# Edit .env and set GITHUB_TOKEN=your_token_here

# Option B: pass your token directly at runtime (no .env needed)
uv run python -m prompt_helper main --token ghp_xxx "your description"
```

Get a token at [github.com/settings/tokens](https://github.com/settings/tokens) — a classic PAT with no specific scopes is sufficient for GitHub Models access.

---

## CLI

### Basic usage

```bash
# Interactive (prompts for description)
uv run python -m prompt_helper main

# Pass description directly
uv run python -m prompt_helper main "write a system prompt for a code review assistant"
```

### Options

| Flag | Description |
|------|-------------|
| `--token TOKEN` / `-t TOKEN` | GitHub Personal Access Token (overrides `.env`) |
| `--quick` / `-q` | Skip clarifying questions, finalize immediately |
| `--rounds N` / `-r N` | Number of Q&A rounds, 1–5 (default: 2) |
| `--output FILE` / `-o FILE` | Save the final prompt to a file |

### Examples

```bash
# Quick draft, no questions
uv run python -m prompt_helper main "explain quantum computing" --quick

# Three rounds of refinement, save to file
uv run python -m prompt_helper main "write a product spec template" --rounds 3 --output spec-prompt.txt
```

The final prompt is automatically **copied to your clipboard**. Press `Ctrl+C` at any time to cancel cleanly.

---

## Web UI

```bash
uv run python -m prompt_helper web
# Open http://localhost:8000
```

Options: `--host` (default `127.0.0.1`) and `--port` / `-p` (default `8000`)

### Web workflow

1. Enter your description and click **Generate**
2. A draft prompt appears on the left panel
3. Clarifying questions appear on the right — check the ones you want to answer and fill in your context
4. Click **Update** to refine with more questions, or **Finish** to finalize
5. The polished prompt is displayed with a **Copy** button
6. All answered Q&A is preserved in a scrollable log on the right panel

---

## Prompt History

Every finalized prompt is saved locally at `~/.prompt-helper/history.json`. Each entry includes an AI-generated title, your original description, the full Q&A, the draft, and the final prompt.

### CLI

```bash
# List all saved prompts
uv run python -m prompt_helper history

# View full details of entry #3
uv run python -m prompt_helper history --show 3

# Delete all history
uv run python -m prompt_helper history --clear
```

### Web UI

Visit `http://localhost:8000/history` to browse history in the browser:

- Each entry is shown with its AI-generated title and creation date
- Expand any card to see the Q&A and final prompt
- **Copy** the final prompt to clipboard
- **Delete** individual entries or **Clear All**

---

## Project structure

```
prompt_helper/
  __main__.py       # CLI entry point (Typer commands: main, web, history)
  cli.py            # Interactive terminal session loop
  llm.py            # GitHub Models API client (draft, clarify, finalize, title)
  prompt.py         # Prompt dataclass — session state
  history.py        # Save / load / delete local history (JSON file)
  config.py         # Loads .env settings
  web/
    app.py          # FastAPI backend (REST API + static file serving)
    static/
      index.html    # Main prompt builder UI
      history.html  # History browser UI
      app.js        # Frontend logic for prompt builder
      history.js    # Frontend logic for history page
      style.css     # Shared dark-theme styles
tests/
  test_prompt.py
  test_llm.py
  test_cli.py
  test_history.py
  test_web.py
```

---

## Development

```bash
uv run pytest              # Run all tests (52 tests)
uv run ruff check .        # Lint
uv run ruff format .       # Format
```

Tests never write to your real history file — they are fully isolated via `PROMPT_HELPER_NO_HISTORY=1`. Set this in your `.env` during development to avoid polluting history while iterating.

---

## Configuration

All settings are loaded from `.env` (see `.env.example`):

| Variable | Required | Default | Description |
|----------|----------|---------|-------------|
| `GITHUB_TOKEN` | ✅ | — | GitHub PAT for Models API access |
| `COPILOT_MODEL` | No | `gpt-4.1` | Model to use (any GitHub Models model) |
| `COPILOT_BASE_URL` | No | `https://models.inference.ai.azure.com` | API base URL |
| `PROMPT_HELPER_NO_HISTORY` | No | — | Set to `1` to disable history saving |
