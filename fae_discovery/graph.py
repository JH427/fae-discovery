from __future__ import annotations

from typing import Any, Dict, List, TypedDict, Callable, Optional
from datetime import datetime
import logging

from langgraph.graph import StateGraph, END

from .config import get_settings
from .db import init_db, insert_leads
from .llm import get_openai_client, call_json_model, score_leads
from .extractors import extract_leads_from_corpus
from .search import get_provider, TimeRange
from .scraping import fetch_page


class DiscoveryState(TypedDict, total=False):
    niche: str
    location: str | None
    provider: str | None
    results_per_query: int
    time_range: TimeRange
    today: str
    year: int
    cancel: bool
    queries: List[str]
    search_results: List[Dict[str, Any]]
    pages: List[Dict[str, Any]]
    leads: List[Dict[str, Any]]


def build_graph(
    on_progress: Optional[Callable[[str, Dict[str, Any]], None]] = None,
    should_cancel: Optional[Callable[[], bool]] = None,
):
    settings = get_settings()
    init_db(settings.database_path)
    client = get_openai_client(settings.openai_api_key)
    logger = logging.getLogger("fae")

    def _emit(event: str, payload: Dict[str, Any] | None = None):
        if on_progress:
            try:
                on_progress(event, payload or {})
            except Exception:
                pass
        # Mirror progress events to logger for external visibility
        try:
            if ":" in event:
                stage, phase = event.split(":", 1)
            else:
                stage, phase = event, ""
            if phase == "start":
                logger.info("%s…", stage.replace("_", " ").title())
            elif phase == "end":
                logger.info("%s done %s", stage.replace("_", " ").title(), payload or {})
            elif stage in ("search_web", "fetch_pages") and phase in ("query", "item"):
                logger.info("%s %s", event, payload or {})
        except Exception:
            pass

    def _check_cancel(state: DiscoveryState):
        if state.get("cancel") or (should_cancel and should_cancel()):
            _emit("cancelled", {})
            raise RuntimeError("Cancelled")

    def generate_queries(state: DiscoveryState) -> DiscoveryState:
        _emit("generate_queries:start", {"niche": state.get("niche"), "location": state.get("location")})
        niche = state.get("niche") or "AI automation"
        location = state.get("location")
        now = datetime.utcnow()
        today_iso = now.date().isoformat()
        year = now.year
        state["today"] = today_iso
        state["year"] = year
        sys = (
            f"Today is {today_iso}. The current year is {year}.\n"
            "You write effective, high-intent web search queries to find CURRENT opportunities (jobs, RFPs, vendor requests, tenders) "
            "for the given niche. Prefer terms implying recency like 'hiring now', 'call for proposals', "
            f"'RFP {year}', 'deadline', 'apply by', 'accepting proposals', 'posted this week/month'.\n"
            f"Avoid years older than {year-1} unless explicitly required."
        )
        loc_suffix = f" in {location}" if location else ""
        user = (
            "Generate 6 diverse queries to find CURRENT opportunities/leads for '"
            + niche
            + f"'{loc_suffix}. Use different wording (jobs, RFP, tender, consultant, implementation partner)."
        )
        schema = {"type": "object", "properties": {"queries": {"type": "array", "items": {"type": "string"}, "minItems": 6, "maxItems": 6}}, "required": ["queries"], "additionalProperties": False}
        try:
            data = call_json_model(client, sys, user, schema)
            queries = data.get("queries", [])
        except Exception:
            queries = [
                f"{niche} RFP",
                f"{niche} job posting",
                f"{niche} consultant needed",
                f"{niche} implementation partner",
                f"{niche} contract tender",
                f"{niche} vendor request",
            ]
        if location:
            queries = [f"{q} {location}" for q in queries]
        # Add targeted verticals for better recall on job/RFP platforms
        extras = [
            f"site:greenhouse.io {niche}",
            f"site:jobs.lever.co {niche}",
            f"site:ashbyhq.com {niche}",
            f"site:workable.com {niche}",
            f"site:rfpdb.com {niche}",
        ]
        if location:
            extras = [f"{e} {location}" for e in extras]
        # Keep total queries modest (max ~8-10)
        queries = (queries + extras)[:8]
        state["queries"] = queries
        state["results_per_query"] = state.get("results_per_query") or settings.results_per_query
        state["time_range"] = state.get("time_range") or (settings.time_range if settings.time_range in ("any", "week", "month", "3months") else "month")
        _emit("generate_queries:end", {"count": len(queries), "today": today_iso, "year": year})
        _check_cancel(state)
        return state

    def search_web(state: DiscoveryState) -> DiscoveryState:
        _emit("search_web:start", {"queries": state.get("queries", []), "time_range": state.get("time_range")})
        settings_local = get_settings()
        provider = get_provider(
            state.get("provider"),
            settings_local.tavily_api_key,
            settings_local.serpapi_api_key,
            getattr(settings_local, "serper_api_key", None),
            getattr(settings_local, "exa_api_key", None),
        )
        try:
            logger.info("Using provider: %s", getattr(provider, "name", str(type(provider))))
        except Exception:
            pass
        time_range = state.get("time_range", "month")
        results: List[Dict[str, Any]] = []
        for idx, q in enumerate(state["queries"]):
            _emit("search_web:query", {"index": idx + 1, "query": q})
            try:
                hits = provider.search(q, num_results=state["results_per_query"], time_range=time_range)  # type: ignore
                for h in hits:
                    rec = {"query": q, "title": getattr(h, "title", ""), "url": getattr(h, "url", ""), "snippet": getattr(h, "snippet", "")}
                    results.append(rec)
                    if not rec.get("url"):
                        _emit("search_web:skip", {"reason": "missing_url", "title": rec.get("title")})
            except Exception as e:
                _emit("search_web:error", {"index": idx + 1, "error": str(e)})
                results.append({"query": q, "title": "ERROR", "url": "", "snippet": str(e)})
        state["search_results"] = results
        with_url = sum(1 for r in results if r.get("url"))
        _emit("search_web:end", {"count": len(results), "with_url": with_url})
        _check_cancel(state)
        return state

    def fetch_pages(state: DiscoveryState) -> DiscoveryState:
        _emit("fetch_pages:start", {"count": len(state.get("search_results", []))})
        settings_local = get_settings()
        pages: List[Dict[str, Any]] = []
        max_pages = settings_local.max_pages
        for i, item in enumerate(state.get("search_results", [])[:max_pages]):
            if not item.get("url"):
                _emit("fetch_pages:skip", {"index": i + 1, "reason": "missing_url"})
                continue
            _emit("fetch_pages:item", {"index": i + 1, "url": item.get("url")})
            page = fetch_page(item["url"])  # type: ignore
            if not page.get("title"):
                page["title"] = item.get("title")
            pages.append(page)
        state["pages"] = pages
        _emit("fetch_pages:end", {"count": len(pages)})
        _check_cancel(state)
        return state

    def extract_leads_node(state: DiscoveryState) -> DiscoveryState:
        _emit("extract_leads:start", {"pages": len(state.get("pages", []))})
        settings_local = get_settings()
        client_local = get_openai_client(settings_local.openai_api_key)
        corpus = state.get("pages", [])
        leads = extract_leads_from_corpus(client_local, corpus, today=state.get("today"))
        state["leads"] = leads
        _emit("extract_leads:end", {"count": len(leads)})
        _check_cancel(state)
        return state

    def score_and_save(state: DiscoveryState) -> DiscoveryState:
        _emit("score_and_save:start", {"leads": len(state.get("leads", []))})
        settings_local = get_settings()
        client_local = get_openai_client(settings_local.openai_api_key)
        leads = state.get("leads", [])
        if not leads:
            _emit("score_and_save:end", {"count": 0})
            return state
        scores = score_leads(client_local, leads, today=state.get("today"))
        for lead, score in zip(leads, scores):
            lead["score"] = float(score)
        insert_leads(settings_local.database_path, leads)
        state["leads"] = leads
        _emit("score_and_save:end", {"count": len(leads)})
        _check_cancel(state)
        return state

    graph = StateGraph(DiscoveryState)
    graph.add_node("generate_queries", generate_queries)
    graph.add_node("search_web", search_web)
    graph.add_node("fetch_pages", fetch_pages)
    graph.add_node("extract_leads", extract_leads_node)
    graph.add_node("score_and_save", score_and_save)

    graph.set_entry_point("generate_queries")
    graph.add_edge("generate_queries", "search_web")
    graph.add_edge("search_web", "fetch_pages")
    graph.add_edge("fetch_pages", "extract_leads")
    graph.add_edge("extract_leads", "score_and_save")
    graph.add_edge("score_and_save", END)

    return graph.compile()
