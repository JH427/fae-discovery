from .base import SearchResult, TimeRange
from .tavily import TavilySearch
from .serpapi import SerpApiSearch
from .duckduckgo import DuckDuckGoSearch
from .serper import SerperSearch
from .exa import ExaSearch


def get_provider(name: str | None, tavily_key: str | None, serpapi_key: str | None, serper_key: str | None = None, exa_key: str | None = None):
    n = (name or "").lower()
    if n == "tavily" and tavily_key:
        return TavilySearch(tavily_key)
    if n == "serpapi" and serpapi_key:
        return SerpApiSearch(serpapi_key)
    if n == "serper" and serper_key:
        return SerperSearch(serper_key)
    if n == "exa" and exa_key:
        return ExaSearch(exa_key)
    if n == "duckduckgo":
        return DuckDuckGoSearch()
    # Autoselect (priority order)
    if tavily_key:
        return TavilySearch(tavily_key)
    if serpapi_key:
        return SerpApiSearch(serpapi_key)
    if serper_key:
        return SerperSearch(serper_key)
    if exa_key:
        return ExaSearch(exa_key)
    return DuckDuckGoSearch()
