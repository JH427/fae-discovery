from __future__ import annotations

import json
from typing import Any, Dict, List

from .llm import call_json_model


LEADS_SCHEMA = {
    "type": "object",
    "properties": {
        "leads": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "company": {"type": ["string", "null"]},
                    "role": {"type": ["string", "null"]},
                    "contact_name": {"type": ["string", "null"]},
                    "email": {"type": ["string", "null"]},
                    "source_url": {"type": "string"},
                    "source_title": {"type": ["string", "null"]},
                    "notes": {"type": ["string", "null"]},
                    "date_posted": {"type": ["string", "null"]},
                },
                "required": ["source_url"],
                "additionalProperties": False,
            },
        }
    },
    "required": ["leads"],
    "additionalProperties": False,
}


def extract_leads_from_corpus(client, corpus: List[Dict[str, str]], model: str = "gpt-4o-mini", today: str | None = None) -> List[Dict[str, Any]]:
    system = (
        (f"Today is {today}.\n" if today else "")
        + "You are a precise lead extractor. Given page texts, extract ONLY CURRENT opportunities and leads relevant to AI/automation.\n"
        + "Strictly exclude stale posts and closed opportunities. Prefer items with recent dates (last 30-90 days), deadlines, 'hiring now', 'open until', or 'accepting proposals'.\n"
        + "Return structured leads including company, role, contact info, URL, title, notes, and date_posted if present."
    )
    compact = [
        {
            "url": item.get("url", ""),
            "title": (item.get("title") or "")[:200],
            "text": (item.get("text") or "")[:6000],
        }
        for item in corpus
    ]
    user = (
        "Extract CURRENT AI/automation-related leads from these pages. "
        "Focus on open job postings, active RFPs, vendor/partner requests, or project tenders. "
        "Include a short note explaining why each is current and relevant.\n\n"
        f"Pages: {json.dumps(compact)}"
    )
    data = call_json_model(
        client,
        system_prompt=system,
        user_prompt=user,
        json_schema=LEADS_SCHEMA,
        model=model,
    )
    return data.get("leads", [])
