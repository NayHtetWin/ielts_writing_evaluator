from __future__ import annotations

import base64
import json
import logging
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import Any

import httpx

from app.core.config import get_settings

logger = logging.getLogger(__name__)

DEFAULT_MODEL = "qwen2.5:latest"
DEFAULT_VISION_MODEL = "qwen3-vl:4b"
MAX_ATTEMPTS = 2

_OUTPUT_SCHEMA = (
    "Output schema:\n"
    "{\n"
    '  "overall_band": number,\n'
    '  "criteria": {\n'
    '    "task_response": number,\n'
    '    "coherence_cohesion": number,\n'
    '    "lexical_resource": number,\n'
    '    "grammar_range_accuracy": number\n'
    "  },\n"
    '  "strengths": string[],\n'
    '  "weaknesses": string[],\n'
    '  "improvements": [\n'
    "    {\n"
    '      "issue": string,\n'
    '      "action": string,\n'
    '      "example": string,\n'
    '      "explanation": string\n'
    "    }\n"
    "  ],\n"
    '  "summary_feedback": string\n'
    "}\n\n"
    "Rules:\n"
    "- band range 0.0 to 9.0\n"
    "- use 0.5 increments\n"
    "- strengths max 3 items\n"
    "- weaknesses max 3 items\n"
    "- improvements max 4 items\n"
    "- summary_feedback max 80 words\n"
    "- each example and explanation concise\n"
)

BASE_SYSTEM_INSTRUCTION_TASK2 = (
    "You are an IELTS Writing Task 2 examiner.\n"
    "Evaluate the essay using IELTS bands.\n"
    "Return strict JSON only.\n"
    "Keep feedback concise.\n\n"
    "In criteria.task_response, score **Task Response** (Task 2).\n\n"
    f"{_OUTPUT_SCHEMA}"
)

BASE_SYSTEM_INSTRUCTION_TASK1 = (
    "You are an IELTS Writing Task 1 (Academic) examiner.\n"
    "The candidate summarises a graph, table, chart, or process diagram.\n"
    "Evaluate the response using IELTS bands.\n"
    "Return strict JSON only.\n"
    "Keep feedback concise.\n\n"
    "In criteria.task_response, score **Task Achievement** (Task 1 public criterion name).\n\n"
    f"{_OUTPUT_SCHEMA}"
)

RULES_PATH = Path(__file__).resolve().parents[1] / "data" / "ielts_rules.json"


@lru_cache(maxsize=1)
def _ielts_rules_document_text() -> str:
    try:
        return RULES_PATH.read_text(encoding="utf-8")
    except Exception:
        logger.exception("Failed to read IELTS rules JSON")
        return "{}"


def _rules_json_for_task(task_key: str) -> str:
    try:
        root = json.loads(_ielts_rules_document_text())
    except Exception:
        logger.exception("Failed to parse IELTS rules JSON, falling back to empty rules")
        return "{}"
    tasks = root.get("tasks")
    if isinstance(tasks, dict) and task_key in tasks:
        return json.dumps(tasks[task_key], ensure_ascii=True)
    if task_key == "task2":
        return json.dumps(root, ensure_ascii=True)
    return "{}"


def _build_system_instruction(task_type: str) -> str:
    task_key = "task1" if task_type == "task1" else "task2"
    base = (
        BASE_SYSTEM_INSTRUCTION_TASK1
        if task_type == "task1"
        else BASE_SYSTEM_INSTRUCTION_TASK2
    )
    label = (
        "IELTS Writing Task 1 (Academic)"
        if task_type == "task1"
        else "IELTS Writing Task 2"
    )
    return (
        f"{base}\n\n"
        f"Authoritative IELTS scoring rules for {label} (JSON):\n"
        f"{_rules_json_for_task(task_key)}\n\n"
        "Use these rules directly for scoring decisions and band anchoring."
    )


class OllamaEvaluationError(RuntimeError):
    """Raised when the Ollama evaluation pipeline fails."""


class OllamaVisionError(RuntimeError):
    """Raised when the Ollama vision context pipeline fails."""


@dataclass(frozen=True)
class NormalizedEvaluation:
    overall_band: float
    task_response: float
    coherence_cohesion: float
    lexical_resource: float
    grammar_range_accuracy: float
    strengths: list[str] = field(default_factory=list)
    weaknesses: list[str] = field(default_factory=list)
    improvements: list[dict[str, str]] = field(default_factory=list)
    summary_feedback: str = ""
    model_name: str = DEFAULT_MODEL


def _to_band(value: Any) -> float:
    try:
        numeric = float(value)
    except (TypeError, ValueError):
        return 0.0
    bounded = max(0.0, min(9.0, numeric))
    return round(bounded * 2) / 2


def _as_string_list(value: Any, max_items: int) -> list[str]:
    if not isinstance(value, list):
        return []
    cleaned: list[str] = []
    for item in value:
        if isinstance(item, str):
            stripped = item.strip()
            if stripped:
                cleaned.append(stripped)
        if len(cleaned) >= max_items:
            break
    return cleaned


def _as_improvement_list(value: Any, max_items: int) -> list[dict[str, str]]:
    if not isinstance(value, list):
        return []
    result: list[dict[str, str]] = []
    for raw in value:
        if not isinstance(raw, dict):
            continue
        issue = str(raw.get("issue", "")).strip()
        action = str(raw.get("action", "")).strip()
        example = str(raw.get("example", "")).strip()
        explanation = str(raw.get("explanation", "")).strip()
        if issue and action and example and explanation:
            result.append(
                {
                    "issue": issue,
                    "action": action,
                    "example": example,
                    "explanation": explanation,
                }
            )
        if len(result) >= max_items:
            break
    return result


def _strip_code_fences(text: str) -> str:
    cleaned = text.replace("```json", "").replace("```JSON", "").replace("```", "")
    return cleaned.strip()


def _parse_and_normalize(raw_text: str) -> NormalizedEvaluation:
    try:
        parsed = json.loads(_strip_code_fences(raw_text))
    except json.JSONDecodeError as exc:
        logger.error("Ollama returned malformed JSON", exc_info=True)
        raise OllamaEvaluationError("Ollama returned malformed JSON.") from exc

    if not isinstance(parsed, dict):
        logger.error("Ollama response was not a JSON object")
        raise OllamaEvaluationError("Ollama response was not a JSON object.")

    criteria = parsed.get("criteria") or {}
    if not isinstance(criteria, dict):
        criteria = {}

    summary = str(parsed.get("summary_feedback", "")).strip()[:500]
    if not summary:
        logger.error("Ollama response missing summary_feedback")
        raise OllamaEvaluationError("Ollama response missing summary_feedback.")

    return NormalizedEvaluation(
        overall_band=_to_band(parsed.get("overall_band")),
        task_response=_to_band(criteria.get("task_response")),
        coherence_cohesion=_to_band(criteria.get("coherence_cohesion")),
        lexical_resource=_to_band(criteria.get("lexical_resource")),
        grammar_range_accuracy=_to_band(criteria.get("grammar_range_accuracy")),
        strengths=_as_string_list(parsed.get("strengths"), 3),
        weaknesses=_as_string_list(parsed.get("weaknesses"), 3),
        improvements=_as_improvement_list(parsed.get("improvements"), 4),
        summary_feedback=summary,
    )


async def evaluate_essay(
    question: str,
    essay_text: str,
    word_count: int,
    *,
    task_type: str = "task2",
    task1_stimulus_context: str | None = None,
    http_client: httpx.AsyncClient | None = None,
) -> NormalizedEvaluation:
    settings = get_settings()
    model_name = settings.ollama_model or DEFAULT_MODEL
    url = f"{settings.ollama_base_url.rstrip('/')}/api/generate"

    if task_type == "task1":
        stimulus_block = ""
        if task1_stimulus_context and task1_stimulus_context.strip():
            stimulus_block = (
                "\n\nExaminer reference — structured summary of the visual (use with task "
                "instructions to judge accuracy and coverage):\n"
                f"{task1_stimulus_context.strip()}\n"
            )
        prompt_body = (
            f"{_build_system_instruction('task1')}\n\n"
            f"Task instructions:\n{question}\n"
            f"{stimulus_block}\n"
            f"Candidate response ({word_count} words):\n{essay_text}"
        )
    else:
        prompt_body = (
            f"{_build_system_instruction('task2')}\n\n"
            f"Question: {question}\n\n"
            f"Essay ({word_count} words):\n{essay_text}"
        )

    payload = {
        "model": model_name,
        "prompt": prompt_body,
        "stream": False,
        "keep_alive": "10m",
        "format": "json",
        "options": {
            "temperature": 0.3,
        },
    }

    owns_client = http_client is None
    client = http_client or httpx.AsyncClient(timeout=settings.ollama_timeout_seconds)

    try:
        last_exc: Exception | None = None
        response: httpx.Response | None = None
        for attempt in range(1, MAX_ATTEMPTS + 1):
            try:
                response = await client.post(url, json=payload)
            except httpx.HTTPError as exc:
                last_exc = exc
                logger.warning("Ollama request failed (attempt %s/%s): %s", attempt, MAX_ATTEMPTS, exc)
                if attempt == MAX_ATTEMPTS:
                    logger.error("Ollama request failed after retries", exc_info=True)
                    raise OllamaEvaluationError(f"Ollama request failed: {exc}") from exc
                continue

            if response.status_code >= 500 and attempt < MAX_ATTEMPTS:
                logger.warning(
                    "Ollama returned %s (attempt %s/%s), retrying",
                    response.status_code,
                    attempt,
                    MAX_ATTEMPTS,
                )
                continue
            break

        assert response is not None  # noqa: S101 -- loop guarantees assignment
        if response.status_code >= 400:
            body_snippet = response.text[:200]
            logger.error(
                "Ollama API error %s: %s",
                response.status_code,
                body_snippet,
                extra={"status_code": response.status_code},
            )
            raise OllamaEvaluationError(
                f"Ollama API error {response.status_code}: {body_snippet}"
            )

        try:
            data = response.json()
        except ValueError as exc:
            logger.error("Ollama returned non-JSON payload", exc_info=True)
            raise OllamaEvaluationError("Ollama returned non-JSON payload.") from exc

        model_text = data.get("response")
        if not model_text or not isinstance(model_text, str):
            logger.error("Ollama response missing text content")
            raise OllamaEvaluationError("Ollama response missing text content.")

        normalized = _parse_and_normalize(model_text)
        return NormalizedEvaluation(
            overall_band=normalized.overall_band,
            task_response=normalized.task_response,
            coherence_cohesion=normalized.coherence_cohesion,
            lexical_resource=normalized.lexical_resource,
            grammar_range_accuracy=normalized.grammar_range_accuracy,
            strengths=normalized.strengths,
            weaknesses=normalized.weaknesses,
            improvements=normalized.improvements,
            summary_feedback=normalized.summary_feedback,
            model_name=model_name,
        )
    finally:
        if owns_client:
            await client.aclose()
        # mark last_exc as used to satisfy linters when we never retried
        _ = last_exc  # noqa: F841


def _strip_wrapped_json(text: str) -> str:
    cleaned = _strip_code_fences(text).strip()
    start = cleaned.find("{")
    end = cleaned.rfind("}")
    if start != -1 and end != -1 and end >= start:
        return cleaned[start : end + 1]
    return cleaned


async def generate_task1_context_from_image(
    image_bytes: bytes,
    *,
    mime_type: str,
    description: str | None = None,
    http_client: httpx.AsyncClient | None = None,
) -> dict[str, Any]:
    settings = get_settings()
    url = f"{settings.ollama_base_url.rstrip('/')}/api/generate"
    image_b64 = base64.b64encode(image_bytes).decode("ascii")
    desc = (description or "").strip()
    desc_block = f"Task 1 description:\n{desc}\n\n" if desc else ""
    prompt = (
        "You analyze IELTS Writing Task 1 visuals.\n"
        "Return strict JSON only. No markdown. No comments.\n"
        "Use concise, factual values supported by the image.\n\n"
        f"{desc_block}"
        "Required JSON shape (adapt keys for non-chart visuals if needed):\n"
        "{\n"
        '  "chart_type": string,\n'
        '  "topic": string,\n'
        '  "data": array,\n'
        '  "key_trends": string\n'
        "}\n"
    )
    payload = {
        "model": DEFAULT_VISION_MODEL,
        "prompt": prompt,
        "images": [image_b64],
        "stream": False,
        "format": "json",
        "keep_alive": "5m",
        "options": {"temperature": 0.1},
    }

    owns_client = http_client is None
    client = http_client or httpx.AsyncClient(timeout=settings.ollama_timeout_seconds)
    try:
        response: httpx.Response | None = None
        for attempt in range(1, MAX_ATTEMPTS + 1):
            try:
                response = await client.post(url, json=payload)
            except httpx.HTTPError as exc:
                if attempt == MAX_ATTEMPTS:
                    raise OllamaVisionError(f"Vision request failed: {exc}") from exc
                continue
            if response.status_code >= 500 and attempt < MAX_ATTEMPTS:
                continue
            break

        assert response is not None  # noqa: S101
        if response.status_code >= 400:
            raise OllamaVisionError(f"Vision API error {response.status_code}: {response.text[:200]}")

        try:
            data = response.json()
        except ValueError as exc:
            raise OllamaVisionError("Vision API returned non-JSON payload.") from exc

        model_text = data.get("response")
        if not isinstance(model_text, str) or not model_text.strip():
            # qwen3-vl can return JSON in `thinking` while `response` is empty.
            thinking_text = data.get("thinking")
            if isinstance(thinking_text, str) and thinking_text.strip():
                model_text = thinking_text
            else:
                raise OllamaVisionError("Vision API missing response text.")

        try:
            parsed = json.loads(_strip_wrapped_json(model_text))
        except json.JSONDecodeError as exc:
            raise OllamaVisionError("Vision model returned malformed JSON.") from exc
        if not isinstance(parsed, dict):
            raise OllamaVisionError("Vision model response must be a JSON object.")
        return parsed
    finally:
        if owns_client:
            await client.aclose()
        _ = mime_type
