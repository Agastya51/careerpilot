"""Critic agent.

Job: review the Writer's draft against the job posting and score it. If the
score is below the pass mark, it returns concrete feedback and the orchestrator
sends the draft back to the Writer. This self-review is what makes the system
"agentic" rather than a single one-shot generation.
"""

from ..llm import chat_json
from ..models import CritiqueResult, MatchResult, WrittenApplication

CRITIC_SYSTEM = (
    "You are a caring but honest reviewer of job applications - the friend who "
    "tells you the truth before you hit send. You check that the materials sound "
    "human, are specific to the role, honest, and free of cliches and filler. "
    "You reward concrete, tailored, real-sounding writing and mark down generic "
    "corporate fluff. Your feedback is short, specific, and genuinely actionable."
)


class CriticAgent:
    def run(self, job_text: str, application: WrittenApplication,
            match: MatchResult) -> CritiqueResult:
        bullets = "\n".join(f"- {b}" for b in application.tailored_bullets)
        prompt = (
            f"JOB POSTING:\n{job_text[:3000]}\n\n"
            f"DRAFT SUMMARY:\n{application.tailored_summary}\n\n"
            f"DRAFT BULLETS:\n{bullets}\n\n"
            f"DRAFT COVER LETTER:\n{application.cover_letter}\n\n"
            "Review the draft. Return JSON with exactly these keys:\n"
            '  "score": integer 0-100 (quality + fit + honesty),\n'
            '  "approved": boolean (true only if it is genuinely ready to send),\n'
            '  "feedback": array of short, specific, actionable fixes\n'
            "       (empty array if approved)."
        )
        data = chat_json(CRITIC_SYSTEM, prompt, max_tokens=800)
        return CritiqueResult(
            score=int(data.get("score", 0) or 0),
            approved=bool(data.get("approved", False)),
            feedback=data.get("feedback") or [],
        )
