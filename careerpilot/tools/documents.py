"""Turn CareerPilot's output into files you can actually hand to an employer:
a clean Word resume, a PDF, and plain-text versions.

Everything here returns raw bytes, which is exactly what Streamlit's
download_button wants. Nothing here calls the AI - it's pure formatting.
"""

import io


# ---------------------------------------------------------------------------
# Plain text
# ---------------------------------------------------------------------------

def resume_struct_to_text(struct: dict) -> str:
    """Render a structured resume (see resume_builder_agent) as plain text."""
    lines = [struct.get("name", "").upper()]
    contact = " | ".join(x for x in struct.get("contact", []) if x)
    if contact:
        lines.append(contact)
    lines.append("")

    if struct.get("summary"):
        lines += ["SUMMARY", struct["summary"], ""]

    if struct.get("skills"):
        lines += ["SKILLS", ", ".join(struct["skills"]), ""]

    for section in struct.get("sections", []):
        lines.append(section.get("title", "").upper())
        for item in section.get("items", []):
            lines.append(f"- {item}")
        lines.append("")

    return "\n".join(lines).strip() + "\n"


# ---------------------------------------------------------------------------
# Word (.docx)
# ---------------------------------------------------------------------------

def build_resume_docx(struct: dict) -> bytes:
    """Build a clean, single-column Word resume from a structured resume dict."""
    from docx import Document
    from docx.shared import Pt, RGBColor, Inches
    from docx.enum.text import WD_ALIGN_PARAGRAPH

    doc = Document()

    # Comfortable one-page margins.
    for section in doc.sections:
        section.top_margin = Inches(0.6)
        section.bottom_margin = Inches(0.6)
        section.left_margin = Inches(0.7)
        section.right_margin = Inches(0.7)

    grey = RGBColor(0x37, 0x41, 0x51)

    # Name
    name = doc.add_paragraph()
    name.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = name.add_run(struct.get("name", ""))
    run.bold = True
    run.font.size = Pt(20)
    run.font.color.rgb = grey

    # Contact line
    contact = " | ".join(x for x in struct.get("contact", []) if x)
    if contact:
        c = doc.add_paragraph()
        c.alignment = WD_ALIGN_PARAGRAPH.CENTER
        cr = c.add_run(contact)
        cr.font.size = Pt(9.5)
        cr.font.color.rgb = RGBColor(0x6b, 0x72, 0x80)

    def heading(text: str) -> None:
        p = doc.add_paragraph()
        p.space_before = Pt(10)
        r = p.add_run(text.upper())
        r.bold = True
        r.font.size = Pt(11)
        r.font.color.rgb = grey
        # thin underline via bottom border
        pPr = p._p.get_or_add_pPr()
        from docx.oxml.ns import qn
        from docx.oxml import OxmlElement
        borders = OxmlElement("w:pBdr")
        bottom = OxmlElement("w:bottom")
        bottom.set(qn("w:val"), "single")
        bottom.set(qn("w:sz"), "6")
        bottom.set(qn("w:space"), "1")
        bottom.set(qn("w:color"), "9CA3AF")
        borders.append(bottom)
        pPr.append(borders)

    if struct.get("summary"):
        heading("Summary")
        doc.add_paragraph(struct["summary"])

    if struct.get("skills"):
        heading("Skills")
        doc.add_paragraph(", ".join(struct["skills"]))

    for section in struct.get("sections", []):
        heading(section.get("title", ""))
        for item in section.get("items", []):
            # Use the built-in bullet style rather than typing a "•" character.
            doc.add_paragraph(item, style="List Bullet")

    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


def text_to_docx(title: str, body: str) -> bytes:
    """Wrap a block of text (e.g. a cover letter) in a simple Word document."""
    from docx import Document
    from docx.shared import Pt, Inches

    doc = Document()
    for section in doc.sections:
        section.top_margin = Inches(0.8)
        section.bottom_margin = Inches(0.8)
        section.left_margin = Inches(1.0)
        section.right_margin = Inches(1.0)

    if title:
        h = doc.add_paragraph()
        r = h.add_run(title)
        r.bold = True
        r.font.size = Pt(13)

    for para in body.split("\n\n"):
        p = doc.add_paragraph(para.strip())
        p.paragraph_format.space_after = Pt(8)

    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


# ---------------------------------------------------------------------------
# PDF (.pdf)
# ---------------------------------------------------------------------------

def _latin1(text: str) -> str:
    """fpdf's core fonts are latin-1 only, so swap the common 'smart' characters
    and drop anything else it can't draw."""
    replacements = {
        "’": "'", "‘": "'", "“": '"', "”": '"',
        "–": "-", "—": "-", "…": "...", "•": "-",
        " ": " ",
    }
    for bad, good in replacements.items():
        text = text.replace(bad, good)
    return text.encode("latin-1", "replace").decode("latin-1")


def build_resume_pdf(struct: dict) -> bytes:
    """A clean PDF resume, mirroring the Word layout."""
    from fpdf import FPDF

    pdf = FPDF(format="letter")
    pdf.set_auto_page_break(auto=True, margin=15)
    pdf.add_page()
    pdf.set_margins(15, 12, 15)

    pdf.set_font("Helvetica", "B", 20)
    pdf.set_text_color(55, 65, 81)
    pdf.cell(0, 10, _latin1(struct.get("name", "")), align="C", new_x="LMARGIN", new_y="NEXT")

    contact = " | ".join(x for x in struct.get("contact", []) if x)
    if contact:
        pdf.set_font("Helvetica", "", 9)
        pdf.set_text_color(107, 114, 128)
        pdf.cell(0, 6, _latin1(contact), align="C", new_x="LMARGIN", new_y="NEXT")

    def heading(text: str) -> None:
        pdf.ln(3)
        pdf.set_font("Helvetica", "B", 11)
        pdf.set_text_color(55, 65, 81)
        pdf.cell(0, 7, _latin1(text.upper()), new_x="LMARGIN", new_y="NEXT")
        pdf.set_draw_color(156, 163, 175)
        pdf.line(pdf.get_x(), pdf.get_y(), pdf.w - 15, pdf.get_y())
        pdf.ln(1)

    def body(text: str) -> None:
        pdf.set_font("Helvetica", "", 10)
        pdf.set_text_color(17, 24, 39)
        # new_x/new_y return the cursor to the left margin on the next line,
        # otherwise fpdf leaves it at the right edge and the next block errors.
        pdf.multi_cell(0, 5.5, _latin1(text), new_x="LMARGIN", new_y="NEXT")

    if struct.get("summary"):
        heading("Summary")
        body(struct["summary"])
    if struct.get("skills"):
        heading("Skills")
        body(", ".join(struct["skills"]))
    for section in struct.get("sections", []):
        heading(section.get("title", ""))
        for item in section.get("items", []):
            body(f"- {item}")

    return bytes(pdf.output())


def text_to_pdf(title: str, body: str) -> bytes:
    """A simple PDF for a cover letter or any block of text."""
    from fpdf import FPDF

    pdf = FPDF(format="letter")
    pdf.set_auto_page_break(auto=True, margin=18)
    pdf.add_page()
    pdf.set_margins(20, 18, 20)

    if title:
        pdf.set_font("Helvetica", "B", 13)
        pdf.set_text_color(17, 24, 39)
        pdf.multi_cell(0, 7, _latin1(title))
        pdf.ln(2)

    pdf.set_font("Helvetica", "", 11)
    pdf.set_text_color(17, 24, 39)
    for para in body.split("\n\n"):
        pdf.multi_cell(0, 6, _latin1(para.strip()), new_x="LMARGIN", new_y="NEXT")
        pdf.ln(3)

    return bytes(pdf.output())
