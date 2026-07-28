"""Writer agent.

Job: produce the actual deliverables - a tailored summary, rewritten resume
bullets, and a cover letter - grounded in the research and the match analysis.

Two things make it flexible:
  - `feedback`   : on a revision pass, the Critic's notes come back in so the
                   Writer improves instead of starting over (the reflection loop).
  - `variation`  : a small nudge toward a different angle, so best-of-N drafts
                   aren't near-identical.
"""

from ..llm import chat_json, chat_text_stream
from ..models import CompanyResearch, MatchResult, WrittenApplication

WRITER_SYSTEM = (
    "You are a warm, sharp writing partner helping an early-career candidate "
    "apply for a job. You write like a real, thoughtful person - clear, concrete, "
    "and specific. You only use facts that are actually in the candidate's resume; "
    "you never invent employers, numbers, or skills. Bullets start with a real "
    "action and name the actual thing built or done, with the outcome where you can. "
    "Keep sentences reasonably short.\n\n"
    "Never use these tired phrases or their cousins: 'leverage', 'drive customer "
    "success', 'deliver measurable value', 'passionate about', 'proven track "
    "record', 'thrilled', 'seamless', 'cutting-edge', 'demonstrating my ability "
    "to', 'showcasing my'. Describe what the person actually did instead of "
    "labelling it with a skill."
)

# Different framings for best-of-N drafts, so the Critic has real choices.
_VARIATIONS = [
    "",
    "Angle: lead with the candidate's most relevant hands-on project.",
    "Angle: emphasise genuine enthusiasm for this company's mission and product.",
    "Angle: focus on fast learning and initiative to offset any experience gaps.",
]


class WriterAgent:
    def run(self, resume_text: str, job_text: str, research: CompanyResearch,
            match: MatchResult, feedback: list | None = None,
            variation: int = 0) -> WrittenApplication:
        revision_note = ""
        if feedback:
            revision_note = (
                "\n\nThis is a REVISION. A reviewer flagged these issues - please "
                "fix every one of them:\n- " + "\n- ".join(feedback)
            )

        angle = _VARIATIONS[variation % len(_VARIATIONS)]
        angle_note = f"\n\n{angle}" if angle else ""

        prompt = (
            f"ROLE: {match.role_title} at {research.company_name}\n\n"
            f"JOB POSTING:\n{job_text[:3500]}\n\n"
            f"COMPANY CONTEXT: {research.summary}\n"
            f"What they seem to value: {research.culture_notes}\n\n"
            f"CANDIDATE RESUME:\n{resume_text[:3500]}\n\n"
            f"KEYWORDS TO SURFACE (only if truthful): {', '.join(match.keywords_to_add)}\n"
            f"KNOWN GAPS (be honest, don't paper over with lies): {', '.join(match.gaps)}"
            f"{angle_note}{revision_note}\n\n"
            "Write tailored materials that sound like a real person wrote them. "
            "Return JSON with exactly these keys:\n"
            '  "tailored_summary": string (2-3 sentence resume summary for THIS role),\n'
            '  "tailored_bullets": array of 4-6 strings (rewritten resume bullets\n'
            "       aimed at this posting, each starting with a strong verb),\n"
            '  "cover_letter": string (about 200-250 words, warm and specific to\n'
            "       this company, first person, no cliches, sincere)."
        )
        # A little temperature variety helps the best-of-N drafts differ.
        temp = 0.5 + 0.1 * (variation % 3)
        data = chat_json(WRITER_SYSTEM, prompt, max_tokens=1800, temperature=temp)
        return WrittenApplication(
            tailored_summary=data.get("tailored_summary", ""),
            tailored_bullets=data.get("tailored_bullets") or [],
            cover_letter=data.get("cover_letter", ""),
        )

    def stream_cover_letter(self, resume_text: str, job_text: str,
                            research: CompanyResearch, match: MatchResult):
        """Write a fresh cover letter and yield it live, word by word.

        Returns a generator (for Streamlit's st.write_stream), so the letter
        appears as it's written instead of all at once.
        """
        prompt = (
            f"Write a cover letter for the {match.role_title} role at "
            f"{research.company_name}.\n\n"
            f"Company: {research.summary}\n"
            f"What they value: {research.culture_notes}\n\n"
            f"Job posting:\n{job_text[:2500]}\n\n"
            f"Candidate resume:\n{resume_text[:2500]}\n\n"
            "About 200-250 words. Warm, specific to this company, first person, "
            "no cliches. Output only the letter itself, no preamble, no JSON."
        )
        return chat_text_stream(WRITER_SYSTEM, prompt, max_tokens=700, temperature=0.6)
