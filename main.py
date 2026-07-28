"""Command-line entry point for CareerPilot.

Examples:
    python main.py --resume sample_data/sample_resume.txt \
                   --job sample_data/sample_job.txt

    python main.py --resume my_resume.pdf --job-text "paste a posting here" \
                   --company "Nimbus Labs"
"""

import argparse
import sys

from careerpilot.orchestrator import run_pipeline
from careerpilot.tools.pdf_reader import read_resume


def _load_job(args) -> str:
    if args.job_text:
        return args.job_text
    if args.job:
        with open(args.job, encoding="utf-8", errors="ignore") as f:
            return f.read()
    sys.exit("Provide a job posting with --job <file> or --job-text \"...\"")


def main() -> None:
    parser = argparse.ArgumentParser(description="CareerPilot - agentic job application assistant")
    parser.add_argument("--resume", required=True, help="Path to resume (.pdf/.txt/.md)")
    parser.add_argument("--job", help="Path to a job posting text file")
    parser.add_argument("--job-text", help="Job posting text passed inline")
    parser.add_argument("--company", default="", help="Company name (optional)")
    parser.add_argument("--no-save", action="store_true", help="Do not store in the tracker")
    args = parser.parse_args()

    resume_text = read_resume(args.resume)
    job_text = _load_job(args)

    result = run_pipeline(
        resume_text=resume_text,
        job_text=job_text,
        company_hint=args.company,
        on_step=lambda m: print(f"  ... {m}"),
        save=not args.no_save,
    )

    _print_result(result)


def _print_result(r: dict) -> None:
    line = "=" * 64
    match = r["match"]
    app = r["application"]
    print(f"\n{line}\n {r['role']}  @  {r['company']}\n{line}")
    print(f"\nFit score: {match['fit_score']}/100   "
          f"(drafts tried: {r.get('candidates_tried', 1)}, revisions: {r['revisions']})")
    print(f"Why: {match['reasoning']}")

    print("\nStrengths:")
    for s in match["strengths"]:
        print(f"  + {s}")
    print("\nGaps to be aware of:")
    for g in match["gaps"]:
        print(f"  - {g}")

    print("\n--- Tailored summary ---")
    print(app["tailored_summary"])
    print("\n--- Tailored bullets ---")
    for b in app["tailored_bullets"]:
        print(f"  * {b}")
    print("\n--- Cover letter ---")
    print(app["cover_letter"])

    crit = r["critique"]
    print(f"\nReviewer score: {crit['score']}/100  approved={crit['approved']}")
    if r.get("id"):
        print(f"\nSaved to tracker as application #{r['id']}.")


if __name__ == "__main__":
    main()
