"""Fetch a job posting straight from a URL, so you can paste a link instead of
copy-pasting the whole description.

It downloads the page and pulls out the readable text. Job boards vary a lot, so
this won't be perfect on every site - if a page comes back thin or messy, just
copy-paste the text instead.
"""

import re


def fetch_job_from_url(url: str, max_chars: int = 8000) -> str:
    """Return the readable text of a web page. Raises a friendly error on failure."""
    import requests
    from bs4 import BeautifulSoup

    headers = {
        # Pretend to be a normal browser so more sites let us in.
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
            "(KHTML, like Gecko) Chrome/122.0 Safari/537.36"
        )
    }
    try:
        resp = requests.get(url, headers=headers, timeout=20)
        resp.raise_for_status()
    except Exception as exc:
        raise RuntimeError(
            f"Couldn't fetch that URL ({exc}). Try pasting the job text directly."
        )

    soup = BeautifulSoup(resp.text, "html.parser")

    # Drop the noise: scripts, styles, nav bars, footers.
    for tag in soup(["script", "style", "nav", "footer", "header", "noscript"]):
        tag.decompose()

    text = soup.get_text(separator="\n")
    # Collapse the sea of blank lines web pages leave behind.
    text = re.sub(r"\n\s*\n+", "\n\n", text).strip()

    if len(text) < 100:
        raise RuntimeError(
            "That page didn't have much readable text (it may need a login or "
            "load with JavaScript). Please paste the job description directly."
        )
    return text[:max_chars]
