import json
from functools import lru_cache

from openai import APIConnectionError, APITimeoutError, AuthenticationError, OpenAI, OpenAIError, RateLimitError

from . import config
from .config import COPILOT_BASE_URL, COPILOT_MODEL, GITHUB_TOKEN
from .prompt import Prompt

DRAFT_SYSTEM = """You are an expert prompt engineer.
Transform the user's rough idea into a high-quality, well-structured prompt for a large language model.
The result should be clear, specific, and include relevant context and constraints.
Return ONLY the prompt text — no explanations, labels, or meta-commentary."""

CLARIFY_SYSTEM = """You are an expert prompt engineer reviewing a draft LLM prompt.
Identify 2-3 targeted questions that, when answered, would meaningfully improve the prompt's clarity, scope, or effectiveness.
Focus only on the most impactful gaps.
Return a JSON object with a single key "questions" containing an array of question strings.
Example: {"questions": ["What is the target audience?", "Should the tone be formal or casual?"]}"""

FINALIZE_SYSTEM = """You are an expert prompt engineer.
Given a draft prompt and Q&A refinements from the user, produce the final polished version of the prompt.
Incorporate all answers naturally and improve clarity, specificity, and structure.
Return ONLY the final prompt text — no explanations or meta-commentary."""

NAME_SYSTEM = """You are a concise naming assistant.
Given a finalized LLM prompt, produce a short title (5–8 words) that captures its core purpose.
Return ONLY the title — no punctuation at the end, no quotes, no explanation."""

OPTIMIZER_SYSTEM = """You are a world-class prompt engineer and meta-critic.
Analyze the provided LLM prompt and identify 3–5 concrete improvements from the following categories:
- Chain-of-Thought: instruct the model to reason step-by-step before answering
- Persona: assign a specific expert role or identity to the model
- Output Format: specify the desired structure, length, or formatting
- Negative Constraints: explicitly state what the model should NOT do
- Audience: define who the output is intended for
- Few-Shot: suggest adding one or two examples to guide the model

Only include categories where an improvement would meaningfully strengthen the prompt.
Return a JSON object with a single key "suggestions" containing an array of objects, each with:
- "id": a short unique slug (e.g. "cot", "persona", "format")
- "type": the category name (e.g. "Chain-of-Thought")
- "title": a short action-oriented title (e.g. "Add step-by-step reasoning")
- "description": one sentence explaining why this improvement helps

Example:
{
  "suggestions": [
    {
      "id": "cot",
      "type": "Chain-of-Thought",
      "title": "Add step-by-step reasoning",
      "description": "Instructing the model to think before answering significantly improves accuracy on complex tasks."
    }
  ]
}"""

REFINE_SYSTEM = """You are an expert prompt engineer.
Given a draft prompt and Q&A refinements (including any extra context) from the user, produce an improved working draft that incorporates all answers naturally.
This is a work-in-progress — focus on clarity and specificity, but do not over-finalize.
Return ONLY the updated prompt text — no explanations or meta-commentary."""

APPLY_OPTIMIZER_SYSTEM = """You are an expert prompt engineer.
Given a draft prompt and a list of specific improvements to incorporate, rewrite the prompt to include all improvements naturally.
Maintain the original intent and content while enhancing it with the requested changes.
Return ONLY the improved prompt text — no explanations or meta-commentary."""


class LLMError(Exception):
    """Raised when an LLM API call fails with a user-facing message."""


@lru_cache(maxsize=1)
def _get_client() -> OpenAI:
    return OpenAI(api_key=config.GITHUB_TOKEN, base_url=config.COPILOT_BASE_URL, timeout=60.0)


def _generate(system: str, content: str, json_mode: bool = False) -> str:
    kwargs: dict = {}
    if json_mode:
        kwargs["response_format"] = {"type": "json_object"}
    try:
        response = _get_client().chat.completions.create(
            model=COPILOT_MODEL,
            messages=[
                {"role": "system", "content": system},
                {"role": "user", "content": content},
            ],
            **kwargs,
        )
    except AuthenticationError:
        raise LLMError(
            "Invalid GitHub token. Check that GITHUB_TOKEN is set correctly in your .env file."
        )
    except APIConnectionError:
        raise LLMError(
            "Could not connect to the GitHub Models API. Check your internet connection."
        )
    except RateLimitError:
        raise LLMError(
            "Rate limit exceeded on GitHub Models. Wait a moment and try again."
        )
    except APITimeoutError:
        raise LLMError(
            "The GitHub Models API timed out. Please try again."
        )
    except OpenAIError as exc:
        raise LLMError(f"GitHub Models API error: {exc}") from exc
    return response.choices[0].message.content or ""


def draft_prompt(prompt: Prompt) -> str:
    text = _generate(
        DRAFT_SYSTEM,
        f"Create a high-quality LLM prompt for this request: {prompt.description}",
    )
    prompt.draft = text.strip()
    return prompt.draft


def ask_clarifying_questions(prompt: Prompt) -> list[str]:
    history_text = ""
    if prompt.qa_history:
        qa_pairs = "\n".join(
            f"Q: {qa.question}\nA: {qa.answer}" for qa in prompt.qa_history
            if qa.question != "__extra__"
        )
        extra_notes = "\n".join(
            qa.answer for qa in prompt.qa_history if qa.question == "__extra__"
        )
        if qa_pairs:
            history_text += f"\n\nPrevious Q&A:\n{qa_pairs}"
        if extra_notes:
            history_text += f"\n\nAdditional context provided by user:\n{extra_notes}"

    content = (
        f"Draft prompt:\n{prompt.draft}"
        f"{history_text}"
        f"\n\nWhat clarifying questions would improve this prompt?"
    )
    text = _generate(CLARIFY_SYSTEM, content, json_mode=True)
    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        raise LLMError("LLM returned an invalid response. Please try again.")
    questions = data.get("questions", [])
    return [q for q in questions if isinstance(q, str)]


def finalize_prompt(prompt: Prompt) -> str:
    qa_text = "\n".join(
        f"Q: {qa.question}\nA: {qa.answer}" for qa in prompt.qa_history
        if qa.question != "__extra__"
    )
    extra_notes = "\n".join(
        qa.answer for qa in prompt.qa_history if qa.question == "__extra__"
    )
    content = (
        f"Draft prompt:\n{prompt.draft}"
        + (f"\n\nRefinements from Q&A:\n{qa_text}" if qa_text else "")
        + (f"\n\nAdditional context from user:\n{extra_notes}" if extra_notes else "")
        + "\n\nProduce the final polished prompt."
    )
    text = _generate(FINALIZE_SYSTEM, content)
    result = text.strip()
    if not result:
        raise LLMError("LLM returned an empty prompt. Please try again.")
    prompt.final = result
    return prompt.final


def refine_draft(prompt: Prompt) -> str:
    """Regenerate the draft mid-session, incorporating Q&A answers so far."""
    qa_text = "\n".join(
        f"Q: {qa.question}\nA: {qa.answer}" for qa in prompt.qa_history
        if qa.question != "__extra__"
    )
    extra_notes = "\n".join(
        qa.answer for qa in prompt.qa_history if qa.question == "__extra__"
    )
    content = (
        f"Draft prompt:\n{prompt.draft}"
        + (f"\n\nQ&A refinements:\n{qa_text}" if qa_text else "")
        + (f"\n\nAdditional context from user:\n{extra_notes}" if extra_notes else "")
        + "\n\nUpdate the draft to incorporate these refinements."
    )
    text = _generate(REFINE_SYSTEM, content)
    result = text.strip()
    if not result:
        raise LLMError("LLM returned an empty draft. Please try again.")
    prompt.draft = result
    return prompt.draft


def generate_title(final: str) -> str:
    """Generate a short descriptive title (5-8 words) for a finalized prompt."""
    text = _generate(NAME_SYSTEM, f"Finalized prompt:\n{final}")
    return text.strip()


def optimize_prompt(draft: str) -> list[dict]:
    """Analyze a draft prompt and return a list of improvement suggestions."""
    text = _generate(OPTIMIZER_SYSTEM, f"Draft prompt to analyze:\n{draft}", json_mode=True)
    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        raise LLMError("LLM returned an invalid response. Please try again.")
    suggestions = data.get("suggestions", [])
    return [
        s for s in suggestions
        if isinstance(s, dict) and all(k in s for k in ("id", "type", "title", "description"))
    ]


def apply_optimizations(draft: str, suggestions: list[dict]) -> str:
    """Rewrite a draft prompt incorporating the provided suggestions."""
    suggestions_text = "\n".join(
        f"- [{s['type']}] {s['title']}: {s['description']}" for s in suggestions
    )
    content = (
        f"Draft prompt:\n{draft}"
        f"\n\nImprovements to incorporate:\n{suggestions_text}"
    )
    text = _generate(APPLY_OPTIMIZER_SYSTEM, content)
    result = text.strip()
    if not result:
        raise LLMError("LLM returned an empty prompt. Please try again.")
    return result
