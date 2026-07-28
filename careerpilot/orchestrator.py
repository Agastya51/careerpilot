"""The orchestrator: the 'brain' that coordinates the agents.

This is the heart of the agentic system. What it does, in order:

  1. Research (web-search tool) and the ATS keyword scan run *in parallel*.
  2. Match turns that into an honest fit score.
  3. Best-of-N: several drafts are written and judged *in parallel*; the highest
     scoring one wins.
  4. Reflection loop: if the winner still isn't good enough, the Critic's notes
     go back to the Writer for another pass.

    research  ┐
              ├─▶ match ─▶ [ write x N ▶ judge ▶ best ] ─▶ [ refine ]* ─▶ save
    ATS scan  ┘                (parallel drafts)            (loop)

The functions at the bottom (interview prep, gap coaching, resume building, live
streaming) run on demand from the UI, so the main pipeline stays fast.
"""

from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict

from .agents import (CriticAgent, GapCoachAgent, InterviewPrepAgent, MatchAgent,
                     ResearchAgent, ResumeBuilderAgent, WriterAgent)
from .config import CRITIC_PASS_SCORE, DRAFT_CANDIDATES, MAX_REVISIONS
from .models import ApplicationResult
from .tools import tracker
from .tools.ats import ats_scan


def run_pipeline(resume_text: str, job_text: str, company_hint: str = "",
                 on_step=None, save: bool = True) -> dict:
    """Run the full application pipeline and return a plain dict result."""

    def emit(message: str) -> None:
        if on_step:
            on_step(message)

    if not resume_text.strip() or not job_text.strip():
        raise ValueError("Both a resume and a job posting are required.")

    # 1. Research + ATS scan, in parallel (they don't depend on each other) --
    emit("Researching the company and scanning keywords...")
    with ThreadPoolExecutor(max_workers=2) as pool:
        f_research = pool.submit(ResearchAgent().run, company_hint, job_text)
        f_ats = pool.submit(ats_scan, job_text, resume_text)
        research = f_research.result()
        ats = f_ats.result()

    # 2. Match (score the fit, using the ATS coverage as objective evidence) --
    emit("Scoring how well you fit the role...")
    match = MatchAgent().run(resume_text, job_text, research, ats=ats)

    writer, critic = WriterAgent(), CriticAgent()

    # 3. Best-of-N drafts, written AND judged in parallel --------------------
    n = max(1, DRAFT_CANDIDATES)
    emit(f"Writing and judging {n} draft(s) in parallel...")

    def make_and_judge(i: int):
        draft = writer.run(resume_text, job_text, research, match, variation=i)
        verdict = critic.run(job_text, draft, match)
        return draft, verdict

    with ThreadPoolExecutor(max_workers=min(n, 4)) as pool:
        pairs = list(pool.map(make_and_judge, range(n)))

    application, critique = max(pairs, key=lambda p: p[1].score)
    if n > 1:
        emit(f"Best draft scored {critique.score}.")

    # 4. Reflection loop: refine the winner if needed ------------------------
    revisions = 0
    while not (critique.approved or critique.score >= CRITIC_PASS_SCORE) \
            and revisions < MAX_REVISIONS:
        emit(f"Refining with the reviewer's feedback (pass {revisions + 1})...")
        application = writer.run(resume_text, job_text, research, match,
                                 feedback=critique.feedback)
        critique = critic.run(job_text, application, match)
        revisions += 1

    emit(f"Final draft ready (score {critique.score}).")

    # 5. Assemble + remember ------------------------------------------------
    result = ApplicationResult(
        company=research.company_name,
        role=match.role_title,
        research=research,
        match=match,
        application=application,
        critique=critique,
        revisions=revisions,
        candidates_tried=n,
        resume_text=resume_text,
        job_text=job_text,
        ats=ats,
    )
    result_dict = asdict(result)

    if save:
        emit("Saving to your application tracker...")
        result_dict["id"] = tracker.save_application(result_dict)

    emit("Done.")
    return result_dict


# ---------------------------------------------------------------------------
# On-demand extras (run from a button in the UI, not on every pipeline run)
# ---------------------------------------------------------------------------

def stream_cover_letter(result: dict):
    """A generator that writes a fresh cover letter live (for st.write_stream)."""
    from .models import CompanyResearch, MatchResult

    research = CompanyResearch(**{k: v for k, v in (result.get("research") or {}).items()
                                  if k in CompanyResearch.__dataclass_fields__})
    match = MatchResult(**{k: v for k, v in (result.get("match") or {}).items()
                           if k in MatchResult.__dataclass_fields__})
    return WriterAgent().stream_cover_letter(
        result.get("resume_text", ""), result.get("job_text", ""), research, match)


def generate_interview_prep(result: dict) -> dict:
    """Interview questions + tips for a saved application."""
    return InterviewPrepAgent().run(
        company=result.get("company", ""),
        role=result.get("role", ""),
        job_text=result.get("job_text", ""),
        resume_text=result.get("resume_text", ""),
        research_summary=(result.get("research") or {}).get("summary", ""),
    )


def coach_gaps() -> dict:
    """Look across every saved application and suggest what to learn next."""
    return GapCoachAgent().run(tracker.all_gaps())


def build_resume_struct(result: dict) -> dict:
    """Structured, tailored resume ready to render as Word/PDF."""
    from .models import MatchResult, WrittenApplication

    match = MatchResult(**{k: v for k, v in (result.get("match") or {}).items()
                           if k in MatchResult.__dataclass_fields__})
    app = WrittenApplication(**{k: v for k, v in (result.get("application") or {}).items()
                                if k in WrittenApplication.__dataclass_fields__})
    return ResumeBuilderAgent().run(result.get("resume_text", ""), app, match)
