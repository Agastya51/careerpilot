"""Structured data passed between agents.

Using dataclasses (instead of loose dicts) keeps every agent honest about what
it produces and consumes. `asdict()` from the stdlib turns the whole result tree
into plain dicts for JSON storage and the UI.
"""

from dataclasses import dataclass, field
from typing import List


@dataclass
class CompanyResearch:
    """What the Research agent learned about the company."""
    company_name: str
    summary: str
    tech_stack: List[str] = field(default_factory=list)
    recent_news: List[str] = field(default_factory=list)
    culture_notes: str = ""


@dataclass
class MatchResult:
    """The Match agent's honest read on how well the resume fits the job."""
    role_title: str
    fit_score: int  # 0-100
    strengths: List[str] = field(default_factory=list)
    gaps: List[str] = field(default_factory=list)
    keywords_to_add: List[str] = field(default_factory=list)
    reasoning: str = ""
    # Per-requirement checklist: [{"requirement": str, "status": met|partial|missing}]
    requirements: List[dict] = field(default_factory=list)
    seniority_match: str = ""


@dataclass
class WrittenApplication:
    """The Writer agent's tailored materials."""
    tailored_summary: str
    tailored_bullets: List[str] = field(default_factory=list)
    cover_letter: str = ""


@dataclass
class CritiqueResult:
    """The Critic agent's review. Also used to judge best-of-N drafts."""
    score: int  # 0-100
    approved: bool
    feedback: List[str] = field(default_factory=list)


@dataclass
class ApplicationResult:
    """Everything produced by one pipeline run.

    We keep the original resume and job text here too, so later on-demand
    features (interview prep, Word resume) can work from a saved application
    without you re-pasting anything.
    """
    company: str
    role: str
    research: CompanyResearch
    match: MatchResult
    application: WrittenApplication
    critique: CritiqueResult
    revisions: int = 0
    candidates_tried: int = 1
    resume_text: str = ""
    job_text: str = ""
    # ATS keyword-match: {score, covered, missing, total}
    ats: dict = field(default_factory=dict)
