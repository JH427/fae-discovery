from __future__ import annotations

import os
from typing import List

import httpx
import logging

from .base import SearchResult, TimeRange


class ExaSearch:
    name = "exa"

    def __init__(self, api_key: str | None = None):
        self.api_key = api_key or os.getenv("EXA_API_KEY")
        if not self.api_key:
            raise ValueError("EXA_API_KEY is required for ExaSearch")

    def search(self, query: str, num_results: int = 6, time_range: TimeRange = "month") -> List[SearchResult]:
        # Basic Exa search call; Exa offers rich parameters but we'll keep minimal
        url = "https://api.exa.ai/search"
        headers = {"x-api-key": self.api_key, "Content-Type": "application/json"}
        payload = {
            "query": query,
            "numResults": num_results,
        }
        # Exa supports date filtering via "startPublishedDate"; skipping for simplicity
        logger = logging.getLogger("fae")
        try:
            r = httpx.post(url, headers=headers, json=payload, timeout=40)
            r.raise_for_status()
        except httpx.HTTPStatusError as e:
            text = e.response.text[:300] if e.response is not None else str(e)
            raise RuntimeError(f"exa HTTP {e.response.status_code if e.response else 'error'}: {text}")
        except Exception as e:
            raise RuntimeError(f"exa request error: {e}")
        data = r.json()
        results: List[SearchResult] = []
        for item in data.get("results", [])[:num_results]:
            results.append(
                SearchResult(
                    title=item.get("title") or item.get("url", ""),
                    url=item.get("url", ""),
                    snippet=item.get("text", ""),
                )
            )
        try:
            logger.info("exa: results=%d", len(results))
        except Exception:
            pass
        return results

