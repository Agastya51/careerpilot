"""A real, free web-search tool (DuckDuckGo - no API key needed).

This is the tool the Research agent calls. Keeping it in its own file makes the
"tool use" idea concrete: the agent decides on a query, then calls search_web(),
then reasons over what comes back.
"""


def search_web(query: str, max_results: int = 5) -> str:
    """Return a plain-text list of top web results for a query.

    Never raises - if search is unavailable (offline, rate-limited), it returns
    a short note so the agent can still reason from the job posting alone.
    """
    try:
        # The library was renamed from "duckduckgo_search" to "ddgs"; support both.
        try:
            from ddgs import DDGS
        except ImportError:
            from duckduckgo_search import DDGS

        results = []
        with DDGS() as ddgs:
            for r in ddgs.text(query, max_results=max_results):
                title = r.get("title", "")
                body = r.get("body", "")
                results.append(f"- {title}: {body}")
        return "\n".join(results) if results else "(no search results found)"
    except Exception as exc:
        return f"(web search unavailable: {exc})"
