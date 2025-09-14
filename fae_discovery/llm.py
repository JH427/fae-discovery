from __future__ import annotations

import json
from typing import Any, Dict, List, Optional
import logging
import time

from openai import OpenAI


def get_openai_client(api_key: str) -> OpenAI:
    return OpenAI(api_key=api_key)


def call_json_model(
    client: OpenAI,
    system_prompt: str,
    user_prompt: str,
    json_schema: Optional[Dict[str, Any]] = None,
    model: str = "gpt-4o",
):
    sys_prompt = system_prompt
    if json_schema is not None:
        sys_prompt = (
            system_prompt
            + "\nReturn a STRICT JSON object that matches this JSON Schema:\n"
            + json.dumps(json_schema)
        )

    kwargs: Dict[str, Any] = {
        "model": model,
        "messages": [
            {"role": "system", "content": sys_prompt},
            {"role": "user", "content": user_prompt},
        ],
    }
    logger = logging.getLogger("fae")
    t0 = time.time()
    try:
        kwargs["response_format"] = {"type": "json_object"}
        logger.info("openai: %s with json_object", model)
        resp = client.chat.completions.create(**kwargs)
    except TypeError:
        kwargs.pop("response_format", None)
        logger.info("openai: %s without response_format (fallback)", model)
        resp = client.chat.completions.create(**kwargs)
    finally:
        try:
            logger.info("openai: completed in %.2fs", time.time() - t0)
        except Exception:
            pass

    text = resp.choices[0].message.content or "{}"
    try:
        return json.loads(text)
    except Exception:
        start = text.find("{")
        end = text.rfind("}")
        if start >= 0 and end >= 0:
            return json.loads(text[start : end + 1])
        raise


def score_leads(client: OpenAI, leads: List[Dict[str, Any]], model: str = "gpt-4o-mini", today: str | None = None) -> List[float]:
    system = (
        (f"Today is {today}. " if today else "")
        + "You are an expert sales researcher. Score each lead (0-100) for fit "
        + "for an AI automation agency that builds AI/automation solutions."
    )
    user = (
        "Score leads for likelihood they are actively seeking AI/automation help NOW. "
        "Prefer postings with recent dates, deadlines, or language like 'hiring now', 'accepting proposals', 'open until'.\n"
        "Return a JSON object {\"scores\":[...]} with numbers 0-100 in the same order.\n\n"
        f"Leads: {json.dumps(leads)}"
    )
    schema = {
        "type": "object",
        "properties": {"scores": {"type": "array", "items": {"type": "number"}}},
        "required": ["scores"],
        "additionalProperties": False,
    }
    resp = call_json_model(client, system, user, schema, model=model)
    scores = resp.get("scores", [])
    if len(scores) != len(leads):
        scores = scores[: len(leads)] + [50.0] * (len(leads) - len(scores))
    return [float(s) for s in scores]
