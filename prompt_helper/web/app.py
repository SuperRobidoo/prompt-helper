from pathlib import Path
from uuid import uuid4

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from prompt_helper import llm
from prompt_helper import history as hist
from prompt_helper.llm import LLMError
from prompt_helper.prompt import Prompt

STATIC_DIR = Path(__file__).parent / "static"

app = FastAPI(title="PromptHelper")
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")

# In-memory session store: session_id -> Prompt
_sessions: dict[str, Prompt] = {}


# ── Request / response models ────────────────────────────────────────────────

class StartRequest(BaseModel):
    description: str


class StartResponse(BaseModel):
    session_id: str
    draft: str


class QuestionsResponse(BaseModel):
    questions: list[str]


class QAPairIn(BaseModel):
    question: str
    answer: str


class RefineRequest(BaseModel):
    pairs: list[QAPairIn]
    extra_context: str = ""


class RefineResponse(BaseModel):
    questions: list[str]
    draft: str


class FinalizeResponse(BaseModel):
    final: str


class SuggestionOut(BaseModel):
    id: str
    type: str
    title: str
    description: str


class OptimizeResponse(BaseModel):
    suggestions: list[SuggestionOut]


class ApplySuggestion(BaseModel):
    id: str
    type: str
    title: str
    description: str


class ApplyOptimizationsRequest(BaseModel):
    suggestions: list[ApplySuggestion]


class ApplyOptimizationsResponse(BaseModel):
    draft: str


# ── Helpers ──────────────────────────────────────────────────────────────────

def _get_session(session_id: str) -> Prompt:
    prompt = _sessions.get(session_id)
    if prompt is None:
        raise HTTPException(status_code=404, detail="Session not found.")
    return prompt


def _llm_call(fn, *args):
    """Run an llm function and translate LLMError → HTTP 502."""
    try:
        return fn(*args)
    except LLMError as exc:
        raise HTTPException(status_code=502, detail=str(exc))


# ── Routes ───────────────────────────────────────────────────────────────────

@app.get("/", include_in_schema=False)
def index():
    return FileResponse(STATIC_DIR / "index.html")


@app.post("/api/session", response_model=StartResponse)
def start_session(body: StartRequest):
    if not body.description.strip():
        raise HTTPException(status_code=422, detail="Description cannot be empty.")

    session_id = str(uuid4())
    state = Prompt(description=body.description.strip())
    _sessions[session_id] = state

    _llm_call(llm.draft_prompt, state)
    return StartResponse(session_id=session_id, draft=state.draft)


@app.post("/api/session/{session_id}/questions", response_model=QuestionsResponse)
def get_questions(session_id: str):
    state = _get_session(session_id)
    questions = _llm_call(llm.ask_clarifying_questions, state)
    return QuestionsResponse(questions=questions)


@app.post("/api/session/{session_id}/refine", response_model=RefineResponse)
def refine(session_id: str, body: RefineRequest):
    state = _get_session(session_id)
    for pair in body.pairs:
        state.add_qa(pair.question, pair.answer)
    if body.extra_context.strip():
        state.add_qa("__extra__", body.extra_context.strip())
    _llm_call(llm.refine_draft, state)
    questions = _llm_call(llm.ask_clarifying_questions, state)
    return RefineResponse(questions=questions, draft=state.draft)


@app.post("/api/session/{session_id}/finalize", response_model=FinalizeResponse)
def finalize(session_id: str, body: RefineRequest):
    state = _get_session(session_id)
    for pair in body.pairs:
        state.add_qa(pair.question, pair.answer)
    if body.extra_context.strip():
        state.add_qa("__extra__", body.extra_context.strip())
    _llm_call(llm.finalize_prompt, state)
    try:
        title = llm.generate_title(state.final)
    except Exception:
        title = ""
    hist.save_entry(state, "web", name=title)
    # Clean up session after finalization
    _sessions.pop(session_id, None)
    return FinalizeResponse(final=state.final)


@app.post("/api/session/{session_id}/optimize", response_model=OptimizeResponse)
def optimize(session_id: str):
    state = _get_session(session_id)
    suggestions = _llm_call(llm.optimize_prompt, state.draft)
    return OptimizeResponse(suggestions=suggestions)


@app.post("/api/session/{session_id}/apply-optimizations", response_model=ApplyOptimizationsResponse)
def apply_optimizations(session_id: str, body: ApplyOptimizationsRequest):
    state = _get_session(session_id)
    if not body.suggestions:
        raise HTTPException(status_code=422, detail="No suggestions provided.")
    suggestion_dicts = [s.model_dump() for s in body.suggestions]
    new_draft = _llm_call(llm.apply_optimizations, state.draft, suggestion_dicts)
    state.draft = new_draft
    return ApplyOptimizationsResponse(draft=new_draft)


# ── History ───────────────────────────────────────────────────────────────────

@app.get("/history", include_in_schema=False)
def history_page():
    return FileResponse(STATIC_DIR / "history.html")


@app.get("/api/history")
def get_history():
    return hist.load_entries()


@app.get("/api/history/{entry_id}")
def get_history_entry(entry_id: str):
    entries = hist.load_entries()
    for entry in entries:
        if entry.get("id") == entry_id:
            return entry
    raise HTTPException(status_code=404, detail="History entry not found.")


@app.delete("/api/history/{entry_id}", status_code=200)
def delete_history_entry(entry_id: str):
    if not hist.delete_entry(entry_id):
        raise HTTPException(status_code=404, detail="History entry not found.")
    return {"deleted": entry_id}


@app.delete("/api/history", status_code=204)
def clear_history():
    hist.clear_entries()
