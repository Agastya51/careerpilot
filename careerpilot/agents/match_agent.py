"""Match agent.

Job: give an HONEST fit score. Language models tend to be generous, so asking
for a single number gets inflated results. Instead this agent:

  1. Breaks the posting into its key requirements and marks each one met /
     partial / missing, using only what the resume actually shows.
  2. Considers seniority (a student applying to a senior role is a poor fit even
     if some skills overlap).
  3. Sees the objective ATS keyword coverage as evidence.
  4. Reconciles its headline score with its own checklist, so the number can't
     stay high when important requirements are missing.
"""

from ..llm import chat_json
from ..models import CompanyResearch, MatchResult

MATCH_SYSTEM = (
    "You are a strict, calibrated hiring screener. You judge how well a candidate "
    "ACTUALLY fits a role, using only evidence present in the resume. You are "
    "conservative: if the resume does not clearly show something, treat it as not "
    "demonstrated. Missing must-have requirements and seniority mismatches lower "
    "the score a lot. You never inflate a score just to be encouraging."
)

RUBRIC = (
    "Scoring bands (be honest - most real applications are NOT 80+):\n"
    "  85-100: meets essentially every requirement, including all must-haves.\n"
    "  70-84 : meets most requirements; only minor or nice-to-have gaps.\n"
    "  50-69 : meets some; missing several important requirements.\n"
    "  30-49 : weak fit; missing many core requirements, or under-qualified.\n"
    "  0-29  : not a real fit (wrong field, or a junior for a senior role)."
)

# How each checklist status counts when we anchor the score to the checklist.
_WEIGHT = {"met": 1.0, "partial": 0.5, "missing": 0.0}


class MatchAgent:
    def run(self, resume_text: str, job_text: str, research: CompanyResearch,
            ats: dict | None = None) -> MatchResult:
        ats_note = ""
        if ats and ats.get("total"):
            ats_note = (
                f"\nObjective keyword check: the resume contains "
                f"{len(ats['covered'])} of {ats['total']} key hard skills from the "
                f"posting. Missing: {', '.join(ats['missing']) or 'none'}."
            )

        prompt = (
            f"JOB POSTING:\n{job_text[:4000]}\n\n"
            f"COMPANY: {research.summary}\n"
            f"Tech stack: {', '.join(research.tech_stack) or 'unknown'}"
            f"{ats_note}\n\n"
            f"CANDIDATE RESUME:\n{resume_text[:4000]}\n\n"
            f"{RUBRIC}\n\n"
            "Assess the fit carefully. Return JSON with exactly these keys:\n"
            '  "role_title": string,\n'
            '  "requirements": array of 4-8 objects, each\n'
            '       {"requirement": string, "status": "met" | "partial" | "missing"}\n'
            "       covering the posting's key requirements and whether the resume\n"
            "       clearly shows each (be strict; absence of evidence = missing),\n"
            '  "seniority_match": string (does the candidate\'s level fit the role?),\n'
            '  "strengths": array of strings (genuine matches only),\n'
            '  "gaps": array of strings (what is missing or weak),\n'
            '  "keywords_to_add": array of strings (terms to surface IF truthful),\n'
            '  "fit_score": integer 0-100, consistent with BOTH the rubric and\n'
            "       your own requirement checklist,\n"
            '  "reasoning": string (2-3 sentences explaining the score).'
        )
        data = chat_json(MATCH_SYSTEM, prompt, max_tokens=1600)

        reqs = data.get("requirements") or []
        llm_score = int(data.get("fit_score", 0) or 0)

        return MatchResult(
            role_title=data.get("role_title") or "the role",
            fit_score=_reconcile(llm_score, reqs),
            strengths=data.get("strengths") or [],
            gaps=data.get("gaps") or [],
            keywords_to_add=data.get("keywords_to_add") or [],
            reasoning=data.get("reasoning", ""),
            requirements=reqs,
            seniority_match=data.get("seniority_match", ""),
        )


def _reconcile(llm_score: int, reqs: list) -> int:
    """Anchor the headline number to the model's own requirement checklist, so a
    score can't stay high when important requirements are marked missing."""
    llm_score = max(0, min(100, llm_score))
    if len(reqs) >= 3:
        got = sum(_WEIGHT.get(str(r.get("status", "")).lower(), 0.0) for r in reqs)
        derived = round(got / len(reqs) * 100)
        return max(0, min(100, round(0.5 * llm_score + 0.5 * derived)))
    return llm_score
