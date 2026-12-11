"""Intent classification following Dify-style semantic classification.

Users configure one or more intents (scenes), each with a title and a
description. Classification is performed by an LLM reading those descriptions.
Keywords are optional hints only - they never override the LLM decision.
"""
from __future__ import annotations

import json
import os

from src.config.settings import (
    CLASSIFY_CONFIDENCE_THRESHOLD,
    DEFAULT_BASE_URL,
    DEFAULT_MODEL,
    resolve_intent_recognition_mode,
)
from src.engine.state import SceneInfo, WorkflowState

# Keyword hints are weak auxiliary signals. Semantic classification is primary.
KEYWORD_HINT_WEIGHT = 0.15


def classify_intent(
    user_message: str,
    scenes: list[SceneInfo],
    state: WorkflowState,
    mode: str | None = None,
) -> dict:
    """Classify a message into one or more configured intents.

    Classification is LLM-driven (semantic). Keywords only act as weak hints
    and as a fallback when no LLM is available.

    Returns:
        {
            "matched": [SceneInfo, ...],
            "primary": SceneInfo | None,
            "scores": {scene_id: confidence},
            "status": "ok" | "handoff" | "fallback",
            "mode": "single" | "multi",
        }
    """
    mode = mode or state.get("intent_recognition_mode") or resolve_intent_recognition_mode(state)

    # 1. Primary path: LLM semantic classification over intent descriptions
    llm_result = _llm_classify(user_message, scenes, state, mode)
    llm_scores = llm_result["scores"] if llm_result else None

    # 2. Optional keyword hints (weak signals, never authoritative)
    keyword_scores: dict[str, float] = {}
    for scene in scenes:
        score = _keyword_score(user_message, scene)
        if score > 0:
            keyword_scores[scene["scene_id"]] = score

    # 3. Merge: LLM decides; keyword hints only add a small boost.
    #    Keyword scores are used alone only when LLM is unavailable.
    if llm_scores:
        scores: dict[str, float] = {}
        for sid in set(llm_scores) | set(keyword_scores):
            base = llm_scores.get(sid, 0.0)
            hint = KEYWORD_HINT_WEIGHT * keyword_scores.get(sid, 0.0)
            scores[sid] = min(1.0, base + hint)
        classification_source = "llm"
    elif keyword_scores:
        scores = keyword_scores
        classification_source = "keyword_fallback"
    else:
        scores = {}
        classification_source = "none"

    # 4. Candidates sorted by confidence (descending)
    candidates = [s for s in scenes if scores.get(s["scene_id"], 0) > 0]
    candidates.sort(key=lambda s: scores.get(s["scene_id"], 0), reverse=True)

    status = "ok"
    matched: list[SceneInfo] = []

    if not candidates:
        fallback = next((s for s in scenes if s.get("is_fallback")), None)
        if fallback:
            scores[fallback["scene_id"]] = 1.0
            matched = [fallback]
        else:
            status = "fallback"
    else:
        qualified = [
            s for s in candidates
            if scores.get(s["scene_id"], 0) >= CLASSIFY_CONFIDENCE_THRESHOLD
        ]
        if not qualified:
            status = "handoff"
            matched = [candidates[0]]
        elif mode == "multi":
            matched = qualified
        else:
            matched = [qualified[0]]

    primary = matched[0] if matched else None

    return {
        "matched": matched,
        "primary": primary,
        "scores": scores,
        "status": status,
        "mode": mode,
        "classification_source": classification_source,
    }


def _keyword_score(message: str, scene: SceneInfo) -> float:
    """Optional keyword hint coverage in 0-1. Never used as the sole classifier
    unless the LLM is unavailable."""
    keywords = scene.get("keywords", [])
    if not keywords:
        return 0.0
    msg_lower = message.lower()
    hits = sum(1 for kw in keywords if kw.lower() in msg_lower)
    if hits == 0:
        return 0.0
    return hits / len(keywords)


def _llm_classify(
    message: str,
    scenes: list[SceneInfo],
    state: WorkflowState,
    mode: str,
) -> dict | None:
    """LLM semantic classification over intent titles + descriptions.

    Mirrors Dify's Question Classifier: the model reads each class description
    and chooses the best fit (single) or all applicable classes (multi).
    """
    try:
        from src.engine.llm_caller import _get_llm_client  # noqa: F401

        api_key = os.getenv("LLM_API_KEY", "")
        if not api_key:
            return None

        from openai import OpenAI

        base_url = os.getenv("LLM_BASE_URL", DEFAULT_BASE_URL)
        model = os.getenv("LLM_MODEL", DEFAULT_MODEL)

        lines = []
        for s in scenes:
            if s.get("is_fallback"):
                continue
            line = f"- {s['name']}: {s.get('description', '')}"
            if s.get("keywords"):
                line += f" (关键词提示: {', '.join(s['keywords'])})"
            lines.append(line)
        scene_descriptions = "\n".join(lines)

        instructions = state.get("_intent_instructions") or ""
        instruction_block = (
            f"\n\nAdditional instructions:\n{instructions}" if instructions else ""
        )

        if mode == "multi":
            instruction = (
                "Classify the user message into one or more of these intents. "
                "Return every intent that applies."
            )
            response_format = (
                '{"matches": [{"scene_id": "...", "confidence": 0.0-1.0}]}'
            )
        else:
            instruction = (
                "Classify the user message into the single best-fitting intent."
            )
            response_format = '{"scene_id": "...", "confidence": 0.0-1.0}'

        prompt = (
            f"{instruction}\n\n"
            f"Intents (title: description):\n{scene_descriptions}"
            f"{instruction_block}\n\n"
            f"User message: {message}\n\n"
            f"Respond with JSON only: {response_format}"
        )

        client = OpenAI(base_url=base_url, api_key=api_key)
        response = client.chat.completions.create(
            model=model,
            messages=[{"role": "user", "content": prompt}],
            temperature=0,
            max_tokens=300,
        )
        result = json.loads(response.choices[0].message.content.strip())

        raw_matches = result.get("matches")
        if not raw_matches and result.get("scene_id"):
            raw_matches = [result]

        score_map: dict[str, float] = {}
        for item in raw_matches or []:
            sid = item.get("scene_id")
            confidence = float(item.get("confidence", 0.5))
            for s in scenes:
                if s["name"] == sid or s["scene_id"] == sid:
                    score_map[s["scene_id"]] = confidence
                    break

        if mode == "single" and score_map:
            best = max(score_map, key=lambda k: score_map[k])
            return {"scores": {best: score_map[best]}}

        return {"scores": score_map} if score_map else None
    except Exception:
        return None
