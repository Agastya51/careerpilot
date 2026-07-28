"""Resume-Builder agent.

Job: turn your original resume PLUS the tailored content into a clean, structured
resume we can render as a Word doc or PDF. It reorganises what's already there
(and swaps in the tailored summary + bullets) - it does not invent new facts.
"""

from ..llm import chat_json
from ..models import MatchResult, WrittenApplication

BUILDER_SYSTEM = (
    "You are a resume formatter. You take a candidate's existing resume and a set "
    "of tailored, role-specific improvements, and output a clean structured "
    "resume. You keep every real fact (name, contact, education, experience) and "
    "only improve wording. You never fabricate anything that isn't in the input."
)


class ResumeBuilderAgent:
    def run(self, resume_text: str, application: WrittenApplication,
            match: MatchResult) -> dict:
        bullets = "\n".join(f"- {b}" for b in application.tailored_bullets)
        prompt = (
            f"ORIGINAL RESUME:\n{resume_text[:3500]}\n\n"
            f"TAILORED SUMMARY (use this as the summary):\n{application.tailored_summary}\n\n"
            f"TAILORED BULLETS (weave these into the most relevant section):\n{bullets}\n\n"
            f"Target role: {match.role_title}\n\n"
            "Produce a clean structured resume. Return JSON with keys:\n"
            '  "name": string,\n'
            '  "contact": array of strings (email, phone, links - only what is\n'
            "       actually present in the resume),\n"
            '  "summary": string,\n'
            '  "skills": array of strings,\n'
            '  "sections": array of objects, each {"title": str, "items": array\n'
            "       of strings} - e.g. Projects, Experience, Education, Achievements.\n"
            "Keep it truthful and concise. Do not invent anything."
        )
        data = chat_json(BUILDER_SYSTEM, prompt, max_tokens=2000)
        return {
            "name": data.get("name", ""),
            "contact": data.get("contact") or [],
            "summary": data.get("summary", application.tailored_summary),
            "skills": data.get("skills") or [],
            "sections": data.get("sections") or [],
        }
