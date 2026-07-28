"""ATS keyword-match score.

Real companies run resumes through Applicant Tracking Systems that scan for
specific keywords. This tool mimics that: it pulls the important terms out of a
job posting, then checks - deterministically, in plain Python - how many of them
actually appear in your resume. You get a coverage score and the exact list of
terms you're missing.

The model only does the extraction (which terms matter). The matching itself is
ordinary string checking, so the score is explainable and repeatable.
"""

import re

from ..llm import chat_json

EXTRACT_SYSTEM = (
    "You read a job posting and list the concrete keywords an automated resume "
    "scanner would look for: specific technologies, tools, languages, methods, "
    "and hard skills. You skip vague fluff like 'team player' or 'fast learner'."
)


def _present(keyword: str, resume_lower: str) -> bool:
    """True if the keyword shows up in the resume text."""
    kw = keyword.strip().lower()
    if not kw:
        return False
    # Multi-word phrases: a straight substring check reads naturally.
    if " " in kw or "/" in kw or "-" in kw:
        return kw in resume_lower
    # Single words: match on a word boundary so 'go' doesn't match 'good'.
    return re.search(rf"\b{re.escape(kw)}\b", resume_lower) is not None


def ats_scan(job_text: str, resume_text: str) -> dict:
    """Return {score, covered, missing, total} for a resume vs a posting."""
    try:
        data = chat_json(
            EXTRACT_SYSTEM,
            f"Job posting:\n{job_text[:3500]}\n\n"
            "List the 10-15 most important keywords an ATS would scan for. "
            'Return JSON: {"keywords": [ ... ]}',
            max_tokens=500,
        )
        keywords = [k for k in (data.get("keywords") or []) if k.strip()]
    except Exception:
        keywords = []

    resume_lower = resume_text.lower()
    covered, missing = [], []
    for kw in keywords:
        (covered if _present(kw, resume_lower) else missing).append(kw)

    total = len(keywords)
    score = round(len(covered) / total * 100) if total else 0
    return {"score": score, "covered": covered, "missing": missing, "total": total}
