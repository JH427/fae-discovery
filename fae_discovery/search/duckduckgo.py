from __future__ import annotations

from typing import List
import httpx
import logging

from .base import SearchResult, TimeRange


class DuckDuckGoSearch:
    name = "duckduckgo"

    def search(self, query: str, num_results: int = 6, time_range: TimeRange = "month") -> List[SearchResult]:
        # Instant Answer API (not full search) but serves as a keyless fallback
        url = "https://api.duckduckgo.com/"
        params = {"q": query, "format": "json", "no_html": 1, "skip_disambig": 1}
        logger = logging.getLogger("fae")
        r = httpx.get(url, params=params, timeout=30)
        r.raise_for_status()
        data = r.json()
        results: List[SearchResult] = []
        if data.get("AbstractURL"):
            results.append(
                SearchResult(
                    title=data.get("Heading", "Result"),
                    url=data.get("AbstractURL", ""),
                    snippet=data.get("AbstractText", ""),
                )
            )
        for topic in data.get("RelatedTopics", [])[: num_results - len(results)]:
            if isinstance(topic, dict) and topic.get("FirstURL"):
                results.append(
                    SearchResult(
                        title=(topic.get("Text") or "Related"),
                        url=topic.get("FirstURL", ""),
                        snippet=(topic.get("Text") or ""),
                    )
                )
        results = results[:num_results]
        try:
            logger.info("duckduckgo: status=%s results=%d", r.status_code, len(results))
        except Exception:
            pass
        return results
