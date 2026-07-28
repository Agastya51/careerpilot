"""Interview-Prep agent.

Job: once you've tailored an application, help you get ready for the interview.
It looks at the specific company and role and generates likely questions plus a
short hint on how to approach each one - grounded in your actual background.
"""

from ..llm import chat_json

INTERVIEW_SYSTEM = (
    "You are a supportive interview coach for early-career candidates. You "
    "generate realistic questions for a specific company and role, and give "
    "brief, practical guidance - never generic advice. You sound like a calm, "
    "encouraging mentor."
)


class InterviewPrepAgent:
    def run(self, company: str, role: str, job_text: str,
            resume_text: str, research_summary: str = "") -> dict:
        prompt = (
            f"Company: {company}\nRole: {role}\n\n"
            f"Company context: {research_summary}\n\n"
            f"Job posting:\n{job_text[:2500]}\n\n"
            f"Candidate background:\n{resume_text[:2000]}\n\n"
            "Prepare the candidate for this interview. Return JSON with keys:\n"
            '  "technical": array of 4-5 objects {"question": str, "hint": str},\n'
            '  "behavioral": array of 3-4 objects {"question": str, "hint": str},\n'
            '  "questions_to_ask": array of 3-4 strings (smart questions the\n'
            "       candidate could ask the interviewer),\n"
            '  "one_tip": string (the single most useful tip for THIS interview).'
        )
        data = chat_json(INTERVIEW_SYSTEM, prompt, max_tokens=1600)
        return {
            "technical": data.get("technical") or [],
            "behavioral": data.get("behavioral") or [],
            "questions_to_ask": data.get("questions_to_ask") or [],
            "one_tip": data.get("one_tip", ""),
        }
