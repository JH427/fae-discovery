from __future__ import annotations

import os
from typing import List

import httpx
import logging

from .base import SearchResult, TimeRange


class TavilySearch:
    name = "tavily"

    def __init__(self, api_key: str | None = None):
        self.api_key = api_key or os.getenv("TAVILY_API_KEY")
        if not self.api_key:
            raise ValueError("TAVILY_API_KEY is required for TavilySearch")

    def search(self, query: str, num_results: int = 6, time_range: TimeRange = "month") -> List[SearchResult]:
        url = "https://api.tavily.com/search"
        payload = {
            "api_key": self.api_key,
            "query": query,
            "search_depth": "advanced",
            "max_results": num_results,
        }
        # Some Tavily deployments accept time_range. Ignore if not supported.
        if time_range and time_range != "any":
            payload["time_range"] = time_range
        logger = logging.getLogger("fae")
        r = httpx.post(url, json=payload, timeout=40)
        r.raise_for_status()
        data = r.json()
        results: List[SearchResult] = []
        for item in data.get("results", [])[:num_results]:
            results.append(
                SearchResult(
                    title=item.get("title") or item.get("url", ""),
                    url=item.get("url", ""),
                    snippet=item.get("content", ""),
                )
            )
        try:
            logger.info("tavily: status=%s results=%d", r.status_code, len(results))
        except Exception:
            pass
        return results
