# 🧭 CareerPilot

**An agentic AI assistant that tailors your job applications for you.** Paste a
job posting and your resume; a small team of specialised AI agents researches the
company, scores how well you fit, rewrites your resume and cover letter for that
role, critiques and improves its own work, and hands you polished Word / PDF files.

![Python](https://img.shields.io/badge/Python-3.10+-3776AB?logo=python&logoColor=white)
![Streamlit](https://img.shields.io/badge/Built%20with-Streamlit-FF4B4B?logo=streamlit&logoColor=white)
![Groq](https://img.shields.io/badge/LLM-Groq%20%7C%20Llama%203.3-2f6b57)
![License](https://img.shields.io/badge/License-MIT-informational)

🔗 **Live demo:** _https://careerpilot-jfognhcxpbz8qciu96ngjq.streamlit.app/_

<!-- Add a screenshot: save one as docs/screenshot.png, then uncomment: -->
<!-- ![CareerPilot](docs/screenshot.png) -->

---

## Why it's interesting

Most "AI project" demos are a single prompt behind a form. CareerPilot is built as
a real **agentic system** — several specialised agents coordinated by an
orchestrator, each doing one job well:

| Capability | What it means |
|---|---|
| 🔎 **Tool use** | The research agent chooses a query and calls a live web-search tool (DuckDuckGo) instead of relying on memory. |
| 🧩 **Multi-agent orchestration** | Seven agents (research, match, writer, critic, interview, resume-builder, coach) coordinated in one pipeline. |
| 🏆 **Best-of-N + a judge** | Several drafts are written, judged by the critic, and the best one is kept. |
| 🔁 **Reflection loop** | The writer and critic iterate until the draft is genuinely good. |
| 📊 **Honest scoring** | A strict requirement-checklist + ATS keyword match, so weak fits actually score low. |
| ⚡ **Parallel + streaming** | Independent agents run concurrently; the cover letter streams as it's written. |
| 🧠 **Memory** | Every application is saved to SQLite and tracked through a dashboard. |

---

## How it works

```
 job + resume
      │
      ▼
 ┌──────────┐   ┌────────┐   ┌───────────────────────────────┐   ┌──────────┐
 │ Research │──▶│ Match  │──▶│  Write ×N ▶ Judge ▶ keep best  │──▶│ Tracker  │
 │ (search) │   │ (score)│   │        ▶ refine (loop)         │   │ (memory) │
 └──────────┘   └────────┘   └───────────────────────────────┘   └──────────┘
      research + ATS scan run in parallel     best-of-N + reflection

 On demand: interview-prep · resume builder (Word/PDF) · cross-application coach
```

The **orchestrator** (`careerpilot/orchestrator.py`) is the brain that ties the
agents together. It's the best file to read first.

---

## Features

- Tailored resume summary, bullets, and a cover letter for each specific job
- Honest fit score with a requirement-by-requirement breakdown
- ATS keyword-match score (which of the posting's keywords your resume covers)
- One-click **Word and PDF** exports of the resume and cover letter
- Paste a **job URL** instead of copy-pasting the text
- Interview-prep questions and tips for the specific company
- A career coach that spots recurring skill gaps across all your applications
- A dashboard tracking every application (drafted → applied → interview → offer)

---

## Tech stack

Python · [Streamlit](https://streamlit.io) (UI) · [Groq](https://groq.com) running
Llama 3.3 (free tier) · DuckDuckGo search · python-docx & fpdf2 (documents) ·
SQLite (storage) · concurrent.futures (parallelism).

---

## Run it locally

1. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```
2. Get a **free** Groq API key (no credit card) at
   <https://console.groq.com/keys>, then:
   ```bash
   cp .env.example .env      # Windows: copy .env.example .env
   ```
   Open `.env` and set `GROQ_API_KEY=...`
3. Launch:
   ```bash
   python -m streamlit run app.py
   ```

There's a sample resume and job posting in `sample_data/` to try it immediately.

---

## Deploy it (free)

CareerPilot runs on [Streamlit Community Cloud](https://share.streamlit.io) for
free. Push this repo to GitHub, create a new app pointing at `app.py`, and add
your `GROQ_API_KEY` in the app's **Secrets** box (Settings → Secrets):

```toml
GROQ_API_KEY = "your-key-here"
```

The app reads the key from Streamlit secrets automatically. (The application
tracker uses local SQLite, which resets when the cloud app restarts — fine for a
public demo.)

---

## Project structure

```
careerpilot/
├── app.py                 # Streamlit UI
├── main.py                # command-line version
├── requirements.txt
├── .env.example
├── .streamlit/config.toml # theme
├── sample_data/
└── careerpilot/
    ├── config.py          # settings (.env / env / Streamlit secrets)
    ├── llm.py             # the only file that calls the Groq API (with retries)
    ├── models.py          # dataclasses passed between agents
    ├── orchestrator.py    # coordinates agents + best-of-N + reflection
    ├── agents/            # research · match · writer · critic · interview ·
    │                      #   resume-builder · coach
    └── tools/             # web_search · pdf_reader · url_reader ·
                           #   documents (Word/PDF) · ats · tracker (SQLite)
```

---

## Roadmap ideas

Automated tests · an evaluation chart of score improvement after the reflection
loop · a follow-up-email agent · multiple base resumes. See `PROJECT_GUIDE.md`.

---

## License

MIT — see [LICENSE](LICENSE).

Built as a learning project. The design intentionally follows the
[Impeccable "slop" anti-patterns](https://impeccable.style/slop/) to avoid the
usual AI-generated look.
