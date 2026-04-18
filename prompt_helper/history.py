import json
import os
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

from .prompt import Prompt

HISTORY_DIR = Path.home() / ".prompt-helper"
HISTORY_FILE = HISTORY_DIR / "history.json"


def save_entry(state: Prompt, source: str, name: str = "") -> None:
    """Append a finalized prompt to the history file.

    Skipped when the PROMPT_HELPER_NO_HISTORY environment variable is set to
    any non-empty value (useful for development and CI).
    """
    if os.environ.get("PROMPT_HELPER_NO_HISTORY"):
        return

    HISTORY_DIR.mkdir(parents=True, exist_ok=True)

    entries = load_entries()
    entry = {
        "id": str(uuid4()),
        "created_at": datetime.now(timezone.utc).isoformat(),
        "source": source,
        "name": name or state.description,
        "description": state.description,
        "draft": state.draft,
        "qa_history": [
            {"question": qa.question, "answer": qa.answer}
            for qa in state.qa_history
        ],
        "final": state.final,
    }
    entries.insert(0, entry)
    entries = entries[:500]  # cap to newest 500
    try:
        HISTORY_FILE.write_text(json.dumps(entries, indent=2), encoding="utf-8")
    except OSError:
        pass  # don't crash the session over a history write failure


def load_entries() -> list[dict]:
    """Load all history entries, newest first. Returns [] if no file exists."""
    if not HISTORY_FILE.exists():
        return []
    try:
        return json.loads(HISTORY_FILE.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return []


def delete_entry(entry_id: str) -> bool:
    """Remove a single entry by id. Returns True if found and removed, False otherwise."""
    entries = load_entries()
    filtered = [e for e in entries if e.get("id") != entry_id]
    if len(filtered) == len(entries):
        return False
    try:
        HISTORY_FILE.write_text(json.dumps(filtered, indent=2), encoding="utf-8")
    except OSError:
        return False
    return True


def clear_entries() -> None:
    """Delete all history entries by removing the history file."""
    if HISTORY_FILE.exists():
        HISTORY_FILE.unlink()
