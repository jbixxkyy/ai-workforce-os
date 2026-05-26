import httpx
import logging
from typing import Any, Dict
from .registry import Tool, register
from ..config import SERPAPI_URL, SERPAPI_API_KEY

log = logging.getLogger("ai_workforce.tools.web_search")


def _stub(query: str) -> Dict[str, Any]:
    return {
        "query": query,
        "stub": True,
        "results": [
            {"title": "Coda - All-in-one doc", "link": "https://coda.io", "snippet": "Coda is an all-in-one doc that blends docs, spreadsheets, and apps."},
            {"title": "ClickUp - work management", "link": "https://clickup.com", "snippet": "ClickUp combines docs, tasks, goals, chat."},
            {"title": "Obsidian - knowledge base", "link": "https://obsidian.md", "snippet": "Local markdown knowledge graph."},
            {"title": "Confluence - team wiki", "link": "https://atlassian.com/confluence", "snippet": "Enterprise team wiki."},
            {"title": "Roam Research - networked notes", "link": "https://roamresearch.com", "snippet": "Networked outliner."},
        ],
    }


def _run(args: Dict[str, Any]) -> Dict[str, Any]:
    query = args.get("query", "")
    if not query:
        return {"error": "missing query"}
    if not SERPAPI_API_KEY:
        log.info("web_search: no SERPAPI_API_KEY, returning stub")
        return _stub(query)
    try:
        r = httpx.get(SERPAPI_URL, params={"q": query, "api_key": SERPAPI_API_KEY}, timeout=15)
        r.raise_for_status()
        data = r.json()
        organic = data.get("organic_results", [])[:5]
        return {
            "query": query,
            "stub": False,
            "results": [
                {"title": x.get("title"), "link": x.get("link"), "snippet": x.get("snippet")}
                for x in organic
            ],
        }
    except Exception as e:
        log.warning("web_search failed, returning stub: %s", e)
        return _stub(query)


register(Tool(
    name="web_search",
    description="Search the web for a query. Returns top results with title, link, snippet.",
    schema={
        "type": "object",
        "required": ["query"],
        "properties": {"query": {"type": "string"}},
    },
    run=_run,
))
