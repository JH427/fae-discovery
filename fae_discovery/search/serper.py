from __future__ import annotations

import os
from typing import List

import httpx
import logging

from .base import SearchResult, TimeRange


class SerperSearch:
    name = "serper"

    def __init__(self, api_key: str | None = None):
        self.api_key = api_key or os.getenv("SERPER_API_KEY")
        if not self.api_key:
            raise ValueError("SERPER_API_KEY is required for SerperSearch")

    def _tbs(self, time_range: TimeRange) -> str | None:
        return {
            "any": None,
            "week": "qdr:w",
            "month": "qdr:m",
            "3months": "qdr:m3",
        }.get(time_range)

    def search(self, query: str, num_results: int = 6, time_range: TimeRange = "month") -> List[SearchResult]:
        url = "https://google.serper.dev/search"
        headers = {"X-API-KEY": self.api_key, "Content-Type": "application/json"}
        payload = {
            "q": query,
            "num": max(10, num_results),
            "gl": "us",
            "hl": "en",
            "safe": "active",
        }
        tbs = self._tbs(time_range)
        if tbs:
            payload["tbs"] = tbs

        logger = logging.getLogger("fae")
        try:
            r = httpx.post(url, headers=headers, json=payload, timeout=40)
            r.raise_for_status()
        except httpx.HTTPStatusError as e:
            text = e.response.text[:300] if e.response is not None else str(e)
            raise RuntimeError(f"serper HTTP {e.response.status_code if e.response else 'error'}: {text}")
        except Exception as e:
            raise RuntimeError(f"serper request error: {e}")

        data = r.json()
        results: List[SearchResult] = []
        # organic
        for item in data.get("organic", [])[: num_results - len(results)]:
            results.append(SearchResult(title=item.get("title", ""), url=item.get("link", ""), snippet=item.get("snippet", "")))
        # news
        for item in data.get("news", [])[: max(0, num_results - len(results))]:
            results.append(SearchResult(title=item.get("title", ""), url=item.get("link", ""), snippet=(item.get("source") or "")))
        # topStories
        for item in data.get("topStories", [])[: max(0, num_results - len(results))]:
            results.append(SearchResult(title=item.get("title", ""), url=item.get("link", ""), snippet=(item.get("source") or "")))
        # jobs (if present)
        for item in data.get("jobs", [])[: max(0, num_results - len(results))]:
            results.append(SearchResult(title=item.get("title", ""), url=item.get("link", ""), snippet=(item.get("company_name") or "")))

        try:
            logger.info("serper: results=%d", len(results))
        except Exception:
            pass
        return results

