from __future__ import annotations

from dataclasses import dataclass
from typing import List, Protocol, Literal

TimeRange = Literal["any", "week", "month", "3months"]


@dataclass
class SearchResult:
    title: str
    url: str
    snippet: str


class SearchProvider(Protocol):
    name: str
    def search(self, query: str, num_results: int = 6, time_range: TimeRange = "month") -> List[SearchResult]:
        ...

