from __future__ import annotations

import os
from typing import List

import httpx
import logging

from .base import SearchResult, TimeRange


class SerpApiSearch:
    name = "serpapi"

    def __init__(self, api_key: str | None = None):
        self.api_key = api_key or os.getenv("SERPAPI_API_KEY")
        if not self.api_key:
            raise ValueError("SERPAPI_API_KEY is required for SerpApiSearch")

    def _tbs(self, time_range: TimeRange) -> str | None:
        # Google time range via tbs param
        return {
            "any": None,
            "week": "qdr:w",
            "month": "qdr:m",
            "3months": "qdr:m3",
        }.get(time_range)

    def search(self, query: str, num_results: int = 6, time_range: TimeRange = "month") -> List[SearchResult]:
        url = "https://serpapi.com/search.json"
        params = {
            "engine": "google",
            "q": query,
            "num": max(10, num_results),  # request a little more; we'll trim
            "api_key": self.api_key,
            "google_domain": "google.com",
            "hl": "en",
            "gl": "us",
            "start": 0,
            "safe": "active",
        }
        tbs = self._tbs(time_range)
        if tbs:
            params["tbs"] = tbs
        logger = logging.getLogger("fae")
        try:
            r = httpx.get(url, params=params, timeout=40)
            r.raise_for_status()
        except httpx.HTTPStatusError as e:
            # Raise a more descriptive error for upstream handling
            text = e.response.text[:300] if e.response is not None else str(e)
            raise RuntimeError(f"serpapi HTTP {e.response.status_code if e.response else 'error'}: {text}")
        except Exception as e:
            raise RuntimeError(f"serpapi request error: {e}")

        data = r.json()
        results: List[SearchResult] = []
        # Organic
        for item in data.get("organic_results", [])[: num_results - len(results)]:
            results.append(
                SearchResult(
                    title=item.get("title", ""),
                    url=item.get("link", ""),
                    snippet=item.get("snippet", ""),
                )
            )
        # News / stories variants
        for item in data.get("top_stories", [])[: max(0, num_results - len(results))]:
            results.append(
                SearchResult(
                    title=item.get("title", ""),
                    url=item.get("link", ""),
                    snippet=(item.get("source") or ""),
                )
            )
        for item in data.get("news_results", [])[: max(0, num_results - len(results))]:
            results.append(
                SearchResult(
                    title=item.get("title", ""),
                    url=item.get("link", ""),
                    snippet=(item.get("source") or ""),
                )
            )
        # Jobs (occasionally present)
        for item in data.get("jobs_results", [])[: max(0, num_results - len(results))]:
            results.append(
                SearchResult(
                    title=item.get("title", ""),
                    url=item.get("link", ""),
                    snippet=(item.get("company_name") or ""),
                )
            )
        try:
            logger.info("serpapi: status=%s results=%d", r.status_code, len(results))
        except Exception:
            pass
        return results
