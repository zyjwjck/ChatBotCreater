"""Q&A suggestion generation (联想)."""
from __future__ import annotations

import os

from src.engine.state import WorkflowState


def generate_suggestions(state: WorkflowState, response: str) -> list[str]:
    """Generate follow-up question suggestions.

    For MVP: uses LLM to suggest 3 follow-up questions.
    Falls back to empty list on failure.
    """
    try:
        base_url = os.getenv("LLM_BASE_URL", "https://dashscope.aliyuncs.com/compatible-mode/v1")
        api_key = os.getenv("LLM_API_KEY", "")
        model = os.getenv("LLM_MODEL", "qwen-plus")

        if not api_key:
            return []

        from openai import OpenAI
        client = OpenAI(base_url=base_url, api_key=api_key)
        user_msg = state.get("messages", [{}])[-1].content if state.get("messages") else ""
        prompt = (
            f"Based on this conversation, suggest 3 follow-up questions the user might ask.\n"
            f"User: {user_msg}\n"
            f"Assistant: {response}\n\n"
            f"Respond with JSON array of 3 strings."
        )
        resp = client.chat.completions.create(
            model=model,
            messages=[{"role": "user", "content": prompt}],
            temperature=0.3,
            max_tokens=200,
        )
        import json
        return json.loads(resp.choices[0].message.content)
    except Exception:
        return []