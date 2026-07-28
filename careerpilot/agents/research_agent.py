"""Research agent.

Job: learn about the company behind a posting so the rest of the pipeline can
tailor the application. This is the agent that USES A TOOL (web search).

Flow: search the web for a grounded brief -> convert that brief into clean,
structured JSON we can rely on downstream.
"""

from ..llm import chat_json, web_research
from ..models import CompanyResearch

RESEARCH_SYSTEM = (
    "You are a company research analyst helping a student tailor a job "
    "application. Be factual and concise. Prefer recent, verifiable information."
)

STRUCTURE_SYSTEM = (
    "You convert a free-form research brief into structured JSON. "
    "Do not invent facts that are not in the brief."
)


class ResearchAgent:
    def run(self, company_hint: str, job_text: str) -> CompanyResearch:
        brief = self._gather(company_hint, job_text)
        data = self._structure(brief, company_hint)
        return CompanyResearch(
            company_name=data.get("company_name") or company_hint or "the company",
            summary=data.get("summary", ""),
            tech_stack=data.get("tech_stack") or [],
            recent_news=data.get("recent_news") or [],
            culture_notes=data.get("culture_notes", ""),
        )

    def _gather(self, company_hint: str, job_text: str) -> str:
        prompt = (
            f"Research the company for this job posting.\n"
            f"Company name (may be blank): {company_hint or '(not given - infer it from the posting)'}\n\n"
            f"Job posting:\n{job_text[:4000]}\n\n"
            "Find: (1) what the company does and its main products, "
            "(2) the technologies/stack they use, (3) any notable recent news "
            "from the last ~18 months, and (4) what their culture/values seem to be. "
            "Write a short brief. If you cannot find a company by name, say so and "
            "describe what the posting itself implies."
        )
        try:
            return web_research(RESEARCH_SYSTEM, prompt)
        except Exception as exc:  # web search may be disabled on some accounts
            # Graceful fallback: reason from the posting alone, no search.
            note = (
                f"(Web search unavailable: {exc}. Working from the posting text only.)\n"
            )
            from ..llm import chat_text
            return note + chat_text(RESEARCH_SYSTEM, prompt)

    def _structure(self, brief: str, company_hint: str) -> dict:
        prompt = (
            f"Convert this research brief into JSON.\n\nBrief:\n{brief}\n\n"
            "Return JSON with exactly these keys:\n"
            '  "company_name": string,\n'
            '  "summary": string (2-3 sentences on what they do),\n'
            '  "tech_stack": array of short strings,\n'
            '  "recent_news": array of short strings (empty if none found),\n'
            '  "culture_notes": string.'
        )
        try:
            return chat_json(STRUCTURE_SYSTEM, prompt)
        except Exception:
            return {"company_name": company_hint, "summary": brief[:400]}
