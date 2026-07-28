"""CareerPilot - Streamlit UI.

Run it with:
    python -m streamlit run app.py

The look is deliberately kept away from the usual "AI-generated" tells: two real
typefaces with a clear hierarchy, one restrained accent colour, hairline
dividers instead of heavy cards, and plain, warm copy.

Three views (pick in the sidebar): New application, Dashboard, Career coach.
"""

import math
import tempfile
from pathlib import Path

import streamlit as st

from careerpilot import orchestrator
from careerpilot.agents import CriticAgent
from careerpilot.models import MatchResult, WrittenApplication
from careerpilot.tools import documents, tracker
from careerpilot.tools.pdf_reader import read_resume
from careerpilot.tools.url_reader import fetch_job_from_url

st.set_page_config(page_title="CareerPilot", page_icon="•", layout="wide")

# --- design tokens ---------------------------------------------------------
INK, MUTED, LINE = "#16181d", "#6b7280", "#e6e7eb"
ACCENT, SUBTLE = "#2f6b57", "#fafafa"

st.markdown(
    f"""
    <style>
      @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600&family=Space+Grotesk:wght@500;600;700&display=swap');

      /* Base font via inheritance + text elements only. We deliberately do NOT
         target div/span/[class*=st-]: that also hits Streamlit's icon font and
         makes icons render as their name text (e.g. a stray "upload"). */
      html, body, .stApp {{ font-family: 'Inter', system-ui, sans-serif; color: {INK}; }}
      .stMarkdown, .stMarkdown p, .stMarkdown li, p, li,
      textarea, input, label {{ font-family: 'Inter', system-ui, sans-serif; }}
      h1, h2, h3, h4 {{
        font-family: 'Space Grotesk', sans-serif;
        letter-spacing: -0.015em; color: {INK};
      }}
      /* Keep Material icons as glyphs, never their ligature text. */
      [data-testid="stIconMaterial"], .material-icons, .material-symbols-outlined {{
        font-family: 'Material Symbols Rounded', 'Material Symbols Outlined',
                     'Material Icons' !important;
      }}
      h1 {{ font-weight: 600; font-size: 2.05rem; }}
      h2 {{ font-weight: 600; font-size: 1.5rem; }}
      h3 {{ font-weight: 500; font-size: 1.15rem; }}
      p, li {{ line-height: 1.65; }}
      /* Keep a comfortable reading measure (~70 chars), not full-width lines. */
      .stMarkdown p, .stMarkdown li {{ max-width: 68ch; }}
      textarea {{ line-height: 1.55; }}

      .stApp {{ background: #ffffff; }}
      .cp-row {{ border-bottom: 1px solid {LINE}; padding: 12px 2px; }}
      .cp-label {{ color: {MUTED}; font-size: 0.85rem; }}
      .cp-chip {{
        display: inline-block; padding: 3px 10px; margin: 3px 5px 3px 0;
        border: 1px solid {LINE}; border-radius: 6px; font-size: 0.82rem;
        color: {INK}; background: {SUBTLE};
      }}
      .cp-chip-miss {{ border-color: {ACCENT}; color: {ACCENT}; background: #f2f7f5; }}
      .stButton>button {{
        border-radius: 8px; border: 1px solid {LINE}; font-weight: 500;
      }}
      .stTabs [data-baseweb="tab"] {{ font-weight: 500; }}
    </style>
    """,
    unsafe_allow_html=True,
)


# ---------------------------------------------------------------------------
# small helpers
# ---------------------------------------------------------------------------

def _score_color(score: int) -> str:
    if score >= 75:
        return ACCENT
    if score >= 50:
        return "#b7791f"
    return "#a4533b"


def gauge_svg(score: int, label: str = "fit / 100") -> str:
    """A semicircular score gauge drawn as inline SVG. No chart library."""
    score = max(0, min(100, int(score)))
    color = _score_color(score)
    r, cx, cy, sw = 84, 100, 100, 15

    def pt(angle_deg: float):
        a = math.radians(angle_deg)
        return cx + r * math.cos(a), cy - r * math.sin(a)

    x0, y0 = pt(180)
    x1, y1 = pt(0)
    xv, yv = pt(180 - (score / 100) * 180)
    bg = f"M {x0:.1f} {y0:.1f} A {r} {r} 0 0 1 {x1:.1f} {y1:.1f}"
    val = f"M {x0:.1f} {y0:.1f} A {r} {r} 0 0 1 {xv:.1f} {yv:.1f}"
    return f"""
    <svg width="200" height="122" viewBox="0 0 200 122">
      <path d="{bg}" fill="none" stroke="{LINE}" stroke-width="{sw}" stroke-linecap="round"/>
      <path d="{val}" fill="none" stroke="{color}" stroke-width="{sw}" stroke-linecap="round"/>
      <text x="{cx}" y="{cy-4}" text-anchor="middle" font-size="34" font-weight="600"
            fill="{INK}" font-family="'Space Grotesk',sans-serif">{score}</text>
      <text x="{cx}" y="{cy+16}" text-anchor="middle" font-size="11"
            fill="{MUTED}" font-family="Inter,sans-serif">{label}</text>
    </svg>
    """


def chips(items, missing=False) -> str:
    cls = "cp-chip cp-chip-miss" if missing else "cp-chip"
    return "".join(f"<span class='{cls}'>{i}</span>" for i in items) or \
        "<span class='cp-label'>none</span>"


def _resume_text_from_upload(uploaded) -> str:
    suffix = Path(uploaded.name).suffix or ".txt"
    with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
        tmp.write(uploaded.getbuffer())
        tmp_path = tmp.name
    return read_resume(tmp_path)


def _tailored_resume_text(app: dict) -> str:
    lines = ["TAILORED SUMMARY", app["tailored_summary"], "", "TAILORED BULLETS"]
    lines += [f"- {b}" for b in app["tailored_bullets"]]
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# result view
# ---------------------------------------------------------------------------

def render_result(r: dict) -> None:
    match, app = r["match"], r["application"]
    ats = r.get("ats") or {}
    rid = r.get("id", "new")

    left, right = st.columns([1, 2])
    with left:
        st.markdown(gauge_svg(match["fit_score"]), unsafe_allow_html=True)
        if ats.get("total"):
            st.markdown(gauge_svg(ats["score"], "ATS match"), unsafe_allow_html=True)
    with right:
        st.subheader(f"{r['role']} at {r['company']}")
        st.write(match.get("reasoning", ""))
        st.markdown(
            f"<span class='cp-label'>{r.get('candidates_tried', 1)} drafts written, "
            f"{r.get('revisions', 0)} revisions, reviewer score "
            f"{r['critique']['score']}/100.</span>",
            unsafe_allow_html=True,
        )

    tabs = st.tabs(["Application", "Resume & files", "ATS keywords",
                    "Match", "Research", "Interview prep"])

    # --- Application (live rewrite + edit + re-check) ---
    with tabs[0]:
        st.markdown("**Tailored summary**")
        st.write(app["tailored_summary"])
        st.markdown("**Tailored resume bullets**")
        for b in app["tailored_bullets"]:
            st.markdown(f"- {b}")

        st.markdown("**Cover letter**")
        if st.button("Write a fresh one, live", key=f"stream_{rid}"):
            streamed = st.write_stream(orchestrator.stream_cover_letter(r))
            st.session_state[f"streamed_{rid}"] = streamed

        base_letter = st.session_state.get(f"streamed_{rid}", app["cover_letter"])
        edited = st.text_area("Edit it, then re-check below", value=base_letter,
                              height=240, key=f"cl_{rid}")
        if st.button("Re-check my version with the reviewer", key=f"recheck_{rid}"):
            with st.spinner("Reviewer reading your version..."):
                edited_app = WrittenApplication(
                    tailored_summary=app["tailored_summary"],
                    tailored_bullets=app["tailored_bullets"],
                    cover_letter=edited,
                )
                m = MatchResult(**{k: v for k, v in match.items()
                                   if k in MatchResult.__dataclass_fields__})
                verdict = CriticAgent().run(r.get("job_text", ""), edited_app, m)
                st.session_state[f"recheck_result_{rid}"] = verdict.__dict__
        rc = st.session_state.get(f"recheck_result_{rid}")
        if rc:
            st.info(f"Reviewer score on your edit: {rc['score']}/100 "
                    f"({'ready to send' if rc['approved'] else 'could be stronger'})")
            for f in rc["feedback"]:
                st.markdown(f"- {f}")

    # --- Resume & files ---
    with tabs[1]:
        st.caption("Your tailored content, in whatever format you need.")
        c1, c2 = st.columns(2)
        with c1:
            st.download_button("Tailored resume text (.txt)",
                               _tailored_resume_text(app),
                               file_name=f"tailored_resume_{r['company']}.txt".replace(" ", "_"),
                               key=f"dl_rtxt_{rid}")
            st.download_button("Cover letter (.txt)", app["cover_letter"],
                               file_name=f"cover_letter_{r['company']}.txt".replace(" ", "_"),
                               key=f"dl_cltxt_{rid}")
            st.download_button("Cover letter (.docx)",
                               documents.text_to_docx(f"Cover letter, {r['company']}",
                                                      app["cover_letter"]),
                               file_name=f"cover_letter_{r['company']}.docx".replace(" ", "_"),
                               key=f"dl_cldocx_{rid}")
            st.download_button("Cover letter (.pdf)",
                               documents.text_to_pdf(f"Cover letter, {r['company']}",
                                                     app["cover_letter"]),
                               file_name=f"cover_letter_{r['company']}.pdf".replace(" ", "_"),
                               key=f"dl_clpdf_{rid}")
        with c2:
            st.markdown("**Full formatted resume**")
            st.caption("A clean one-page Word or PDF resume with your tailored "
                       "content in place.")
            if st.button("Build my formatted resume", key=f"build_{rid}"):
                with st.spinner("Formatting your resume..."):
                    st.session_state[f"resume_struct_{rid}"] = \
                        orchestrator.build_resume_struct(r)
            struct = st.session_state.get(f"resume_struct_{rid}")
            if struct:
                st.download_button("Resume (.docx)",
                                   documents.build_resume_docx(struct),
                                   file_name=f"resume_{r['company']}.docx".replace(" ", "_"),
                                   key=f"dl_rdocx_{rid}")
                st.download_button("Resume (.pdf)",
                                   documents.build_resume_pdf(struct),
                                   file_name=f"resume_{r['company']}.pdf".replace(" ", "_"),
                                   key=f"dl_rpdf_{rid}")

    # --- ATS keywords ---
    with tabs[2]:
        if not ats.get("total"):
            st.caption("No keyword scan available for this application.")
        else:
            st.write(f"Your resume covers **{len(ats['covered'])} of "
                     f"{ats['total']}** keywords an applicant tracking system "
                     f"would scan for in this posting.")
            st.markdown("**Covered**")
            st.markdown(chips(ats["covered"]), unsafe_allow_html=True)
            st.markdown("**Missing** (add these to your resume if they're true for you)")
            st.markdown(chips(ats["missing"], missing=True), unsafe_allow_html=True)

    # --- Match ---
    with tabs[3]:
        reqs = match.get("requirements") or []
        if reqs:
            st.markdown("**Requirement check** (how the score was reached)")
            marks = {"met": "✓ met", "partial": "~ partial", "missing": "✗ missing"}
            for req in reqs:
                status = str(req.get("status", "")).lower()
                st.markdown(f"- {marks.get(status, '·')} — {req.get('requirement','')}")
        if match.get("seniority_match"):
            st.markdown(f"**Seniority:** {match['seniority_match']}")
        st.markdown("**What genuinely matches**")
        for s in match["strengths"]:
            st.markdown(f"- {s}")
        st.markdown("**Gaps to be aware of**")
        for g in match["gaps"]:
            st.markdown(f"- {g}")

    # --- Research ---
    with tabs[4]:
        res = r["research"]
        st.write(res.get("summary", ""))
        if res.get("tech_stack"):
            st.markdown("**Tech stack:** " + ", ".join(res["tech_stack"]))
        if res.get("recent_news"):
            st.markdown("**Recent news**")
            for n in res["recent_news"]:
                st.markdown(f"- {n}")
        if res.get("culture_notes"):
            st.markdown("**Culture:** " + res["culture_notes"])

    # --- Interview prep ---
    with tabs[5]:
        if st.button("Prepare me for this interview", key=f"prep_{rid}"):
            with st.spinner("Thinking through likely questions..."):
                st.session_state[f"prep_{rid}"] = \
                    orchestrator.generate_interview_prep(r)
        prep = st.session_state.get(f"prep_{rid}")
        if prep:
            if prep.get("one_tip"):
                st.info(prep["one_tip"])
            st.markdown("**Likely technical questions**")
            for q in prep["technical"]:
                st.markdown(f"- **{q.get('question','')}** {q.get('hint','')}")
            st.markdown("**Likely behavioural questions**")
            for q in prep["behavioral"]:
                st.markdown(f"- **{q.get('question','')}** {q.get('hint','')}")
            st.markdown("**Good questions to ask them**")
            for q in prep["questions_to_ask"]:
                st.markdown(f"- {q}")

    # --- status control ---
    st.divider()
    if r.get("id"):
        cur = next((a["status"] for a in tracker.list_applications()
                    if a["id"] == r["id"]), "drafted")
        col1, col2 = st.columns([2, 1])
        with col1:
            new_status = st.selectbox("Application status", tracker.STATUSES,
                                      index=tracker.STATUSES.index(cur),
                                      key=f"status_{rid}")
        with col2:
            st.write("")
            st.write("")
            if st.button("Save status", key=f"savestatus_{rid}"):
                tracker.update_status(r["id"], new_status)
                st.success(f"Saved as {new_status}.")


# ---------------------------------------------------------------------------
# views
# ---------------------------------------------------------------------------

def view_new_application() -> None:
    st.title("New application")
    st.caption("Share your resume and the role you're after. I'll look into the "
               "company, tailor everything to fit, and check it over before you send it.")

    with st.form("run"):
        st.markdown("#### Your resume")
        rc1, rc2 = st.columns(2, gap="large")
        uploaded = rc1.file_uploader("Upload a file (.pdf, .txt, .md)",
                                     type=["pdf", "txt", "md"])
        resume_pasted = rc2.text_area("Or paste it here", height=180)

        st.write("")
        st.markdown("#### The role you're applying for")
        job_text = st.text_area("Paste the job description", height=180)
        jc1, jc2 = st.columns(2, gap="large")
        job_url = jc1.text_input("Or paste a link to the posting")
        company = jc2.text_input("Company name (optional)")

        st.write("")
        submitted = st.form_submit_button("Run CareerPilot", type="primary")

    if submitted:
        try:
            resume_text = (_resume_text_from_upload(uploaded)
                           if uploaded is not None else resume_pasted)
            if job_url.strip():
                with st.spinner("Fetching the posting from that link..."):
                    job_text = fetch_job_from_url(job_url.strip())
            if not resume_text.strip() or not job_text.strip():
                st.error("Please share both a resume and a job posting.")
                return
            status = st.status("Running the agents...", expanded=True)
            result = orchestrator.run_pipeline(
                resume_text=resume_text, job_text=job_text, company_hint=company,
                on_step=lambda m: status.write(m),
            )
            status.update(label="Done", state="complete")
            st.session_state["last_result"] = result
            st.session_state["view_id"] = result.get("id")
        except Exception as exc:
            st.error(f"Something went wrong: {exc}")

    result = _selected_result()
    if result:
        st.divider()
        render_result(result)


def view_dashboard() -> None:
    st.title("Dashboard")
    s = tracker.stats()
    apps = tracker.list_applications()

    c1, c2, c3 = st.columns(3)
    c1.metric("Applications", s["total"])
    c2.metric("Average fit", f"{s['avg_fit']}/100")
    c3.metric("In progress",
              sum(v for k, v in s["status_counts"].items()
                  if k in ("applied", "interview")))

    if not apps:
        st.caption("No applications yet. Run one from New application.")
        return

    st.subheader("Fit score by application")
    chart_data = {a["company"] or f"#{a['id']}": a["fit_score"] or 0
                  for a in reversed(apps)}
    st.bar_chart(chart_data, color=ACCENT)

    st.subheader("All applications")
    for a in apps:
        st.markdown(
            f"<div class='cp-row'><b>{a['company']}</b> · {a['role']}"
            f"<br><span class='cp-label'>fit {a['fit_score']}/100 · "
            f"{a['status']} · {a['created_at']}</span></div>",
            unsafe_allow_html=True,
        )
        cols = st.columns([3, 1])
        with cols[0]:
            if st.button(f"Open #{a['id']}", key=f"open_{a['id']}"):
                st.session_state["view_id"] = a["id"]
                st.session_state["nav"] = "New application"
                st.rerun()
        with cols[1]:
            if st.button("Delete", key=f"del_{a['id']}"):
                tracker.delete_application(a["id"])
                st.rerun()


def view_coach() -> None:
    st.title("Career coach")
    st.caption("A look at the gaps that keep coming up across the jobs you've run, "
               "and what to learn or build next.")
    if st.button("Analyse my gaps across all applications", type="primary"):
        with st.spinner("Spotting the patterns..."):
            st.session_state["coach"] = orchestrator.coach_gaps()

    coach = st.session_state.get("coach")
    if coach:
        if coach.get("encouragement"):
            st.info(coach["encouragement"])
        if coach.get("recurring_themes"):
            st.subheader("Patterns showing up")
            for t in coach["recurring_themes"]:
                st.markdown(f"- {t}")
        if coach.get("skills_to_learn"):
            st.subheader("Skills worth learning")
            for sk in coach["skills_to_learn"]:
                st.markdown(f"- **{sk.get('skill','')}** {sk.get('why','')}")
        if coach.get("project_ideas"):
            st.subheader("Projects that would help")
            for p in coach["project_ideas"]:
                st.markdown(f"- **{p.get('idea','')}** builds {p.get('builds','')}")


def _selected_result():
    view_id = st.session_state.get("view_id")
    last = st.session_state.get("last_result")
    if last and last.get("id") == view_id:
        return last
    if view_id is not None:
        return tracker.get_application(view_id)
    return None


# ---------------------------------------------------------------------------
# sidebar + routing
# ---------------------------------------------------------------------------

st.sidebar.markdown("### CareerPilot")
st.sidebar.markdown("<span class='cp-label'>A little team of agents that tailors "
                    "each application with you.</span>", unsafe_allow_html=True)
st.sidebar.write("")

nav = st.sidebar.radio("Go to",
                       ["New application", "Dashboard", "Career coach"],
                       key="nav", label_visibility="collapsed")

st.sidebar.divider()
st.sidebar.markdown("<span class='cp-label'>Recent</span>", unsafe_allow_html=True)
for a in tracker.list_applications()[:8]:
    if st.sidebar.button(f"{a['company']} · {a['fit_score']}/100",
                         key=f"side_{a['id']}", use_container_width=True):
        st.session_state["view_id"] = a["id"]
        st.session_state["nav"] = "New application"
        st.rerun()

if nav == "Dashboard":
    view_dashboard()
elif nav == "Career coach":
    view_coach()
else:
    view_new_application()
