"""Read a resume from disk. Supports .pdf (via pypdf) and plain text files."""

from pathlib import Path


def read_resume(path: str) -> str:
    """Return the plain text of a resume file (.pdf, .txt, or .md)."""
    p = Path(path)
    if not p.exists():
        raise FileNotFoundError(f"Resume not found: {path}")
    if p.suffix.lower() == ".pdf":
        return _read_pdf(p)
    return p.read_text(encoding="utf-8", errors="ignore").strip()


def _read_pdf(p: Path) -> str:
    from pypdf import PdfReader

    reader = PdfReader(str(p))
    pages = [(page.extract_text() or "") for page in reader.pages]
    text = "\n".join(pages).strip()
    if not text:
        raise ValueError(
            "Could not extract text from this PDF (it may be a scanned image). "
            "Try exporting a text-based PDF or paste the resume text directly."
        )
    return text
