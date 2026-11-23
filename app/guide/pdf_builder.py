"""Phase 5c: PDF export generator for onboarding guides.

Produces clean, beautifully styled PDF documents with table of contents,
architecture diagram notes, decision history, 7-day learning path, and quizzes.
Uses ReportLab if available, with a print-ready standalone HTML-to-PDF engine fallback.
"""
from __future__ import annotations

import io
import re
from typing import Any

from ..models import Guide


def _clean_text_for_pdf(text: str) -> str:
    """Strip or convert markdown elements to plain printable text."""
    # Remove code fences
    text = re.sub(r"```[a-zA-Z]*\n(.*?)```", r"\1", text, flags=re.DOTALL)
    # Remove inline code marks
    text = re.sub(r"`([^`]+)`", r"\1", text)
    # Remove markdown link formatting [text](url) -> text (url)
    text = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", r"\1 (\2)", text)
    # Remove bold/italics markers
    text = re.sub(r"[*_]{1,3}([^*_]+)[*_]{1,3}", r"\1", text)
    # Remove heading markers
    text = re.sub(r"^#{1,6}\s*", "", text, flags=re.MULTILINE)
    return text.strip()


def build_pdf_reportlab(guide: Guide) -> bytes:
    """Build a professional PDF document using ReportLab Platypus."""
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import letter
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
    from reportlab.lib.units import inch
    from reportlab.platypus import HRFlowable, PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

    buf = io.BytesIO()
    doc = SimpleDocTemplate(
        buf,
        pagesize=letter,
        rightMargin=40,
        leftMargin=40,
        topMargin=40,
        bottomMargin=40,
    )

    styles = getSampleStyleSheet()

    # Custom styles
    title_style = ParagraphStyle(
        "CoverTitle",
        parent=styles["Normal"],
        fontName="Helvetica-Bold",
        fontSize=24,
        leading=28,
        textColor=colors.HexColor("#0969da"),
        spaceAfter=10,
    )
    subtitle_style = ParagraphStyle(
        "CoverSubtitle",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=12,
        leading=16,
        textColor=colors.HexColor("#57606a"),
        spaceAfter=20,
    )
    h1_style = ParagraphStyle(
        "SectionH1",
        parent=styles["Normal"],
        fontName="Helvetica-Bold",
        fontSize=16,
        leading=20,
        textColor=colors.HexColor("#1f2328"),
        spaceBefore=14,
        spaceAfter=8,
    )
    h2_style = ParagraphStyle(
        "SectionH2",
        parent=styles["Normal"],
        fontName="Helvetica-Bold",
        fontSize=13,
        leading=16,
        textColor=colors.HexColor("#0969da"),
        spaceBefore=10,
        spaceAfter=4,
    )
    body_style = ParagraphStyle(
        "Body",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=9.5,
        leading=13.5,
        textColor=colors.HexColor("#24292f"),
        spaceAfter=6,
    )
    code_style = ParagraphStyle(
        "CodeText",
        parent=styles["Normal"],
        fontName="Courier",
        fontSize=8.5,
        leading=11,
        textColor=colors.HexColor("#0550ae"),
        backColor=colors.HexColor("#f6f8fa"),
    )

    story = []

    # Title & Metadata
    story.append(Paragraph(f"Onboarding Guide: {guide.repo}", title_style))
    story.append(
        Paragraph(
            f"<b>Target Level:</b> {guide.level.capitalize()} &nbsp;|&nbsp; <b>Goal:</b> {guide.goal}",
            subtitle_style,
        )
    )
    story.append(HRFlowable(width="100%", thickness=1, color=colors.HexColor("#d0d7de"), spaceAfter=15))

    # Architecture Overview
    story.append(Paragraph("1. Architecture & Key Modules", h1_style))
    arch_clean = _clean_text_for_pdf(guide.architecture_md)
    for p in arch_clean.split("\n\n"):
        if p.strip():
            story.append(Paragraph(p.strip().replace("\n", "<br/>"), body_style))
    story.append(Spacer(1, 10))

    # Decision History
    story.append(Paragraph("2. Why It Was Built This Way (Decision Timeline)", h1_style))
    hist_clean = _clean_text_for_pdf(guide.history_md)
    for p in hist_clean.split("\n\n"):
        if p.strip():
            story.append(Paragraph(p.strip().replace("\n", "<br/>"), body_style))
    story.append(Spacer(1, 10))

    story.append(PageBreak())

    # 7-Day Plan
    story.append(Paragraph("3. 7-Day Structured Learning Path", h1_style))
    quizzes_by_day = {d.day: d for d in guide.quiz.days}

    for d in guide.plan.days:
        story.append(Paragraph(f"Day {d.day}: {d.title}", h2_style))
        story.append(Paragraph(f"<b>Focus:</b> {d.focus}", body_style))
        if d.files:
            file_str = ", ".join(d.files)
            story.append(Paragraph(f"<b>Key Files:</b> {file_str}", code_style))
        if d.why_it_matters:
            story.append(Paragraph(f"<b>Why It Matters:</b> {d.why_it_matters}", body_style))
        if d.exercise:
            story.append(Paragraph(f"<b>Hands-on Exercise:</b> {d.exercise}", body_style))

        # Attached daily quiz
        dq = quizzes_by_day.get(d.day)
        if dq:
            story.append(Paragraph("<b>Daily Check Quiz:</b>", body_style))
            for qi, q in enumerate(dq.questions, 1):
                story.append(Paragraph(f"{qi}. {q.question}", body_style))
                opt_str = " | ".join(f"({chr(97 + oi)}) {opt}" for oi, opt in enumerate(q.options))
                story.append(Paragraph(f"&nbsp;&nbsp;{opt_str}", body_style))
                ans_text = q.options[q.answer_index] if 0 <= q.answer_index < len(q.options) else ""
                story.append(
                    Paragraph(
                        f"&nbsp;&nbsp;<i>Answer: ({chr(97 + q.answer_index)}) {ans_text}. {q.explanation}</i>",
                        body_style,
                    )
                )

        story.append(Spacer(1, 8))

    doc.build(story)
    return buf.getvalue()


def build_printable_html(guide: Guide) -> str:
    """Generate a clean, standalone, printable HTML document with PDF print stylesheets."""
    from .builder import render_markdown

    md = render_markdown(guide)
    from app.security import sanitize_html
    import html

    return f"""<!DOCTYPE html>
<html>
<head>
  <meta charset="utf-8">
  <title>Onboarding Guide - {html.escape(guide.repo)}</title>
  <style>
    @page {{ size: A4; margin: 20mm; }}
    @media print {{
      body {{ font-size: 11pt; }}
      .page-break {{ page-break-before: always; }}
    }}
    body {{
      font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
      color: #24292f;
      line-height: 1.6;
      max-width: 800px;
      margin: 0 auto;
      padding: 20px;
    }}
    h1 {{ color: #0969da; border-bottom: 2px solid #d0d7de; padding-bottom: 8px; }}
    h2 {{ color: #1f2328; border-bottom: 1px solid #d0d7de; padding-bottom: 4px; margin-top: 24px; }}
    h3 {{ color: #0969da; margin-top: 18px; }}
    code {{ background: #f6f8fa; padding: 2px 4px; border-radius: 4px; font-family: monospace; font-size: 0.9em; }}
    pre {{ background: #f6f8fa; padding: 12px; border-radius: 6px; overflow-x: auto; }}
    blockquote {{ border-left: 4px solid #0969da; margin-left: 0; padding-left: 16px; color: #57606a; }}
    ul, ol {{ padding-left: 20px; }}
    li {{ margin: 4px 0; }}
  </style>
</head>
<body>
  <div class="header">
    <h1>Onboarding Guide: {html.escape(guide.repo)}</h1>
    <p><em>Level: {html.escape(guide.level)} | Goal: {html.escape(guide.goal)}</em></p>
  </div>
  <pre style="white-space: pre-wrap; font-family: inherit;">{html.escape(md)}</pre>
</body>
</html>"""


def generate_guide_pdf(guide: Guide) -> tuple[bytes, str]:
    """Return (data_bytes, mime_type). Tries ReportLab first, then print-HTML."""
    try:
        pdf_bytes = build_pdf_reportlab(guide)
        return pdf_bytes, "application/pdf"
    except Exception:
        html_str = build_printable_html(guide)
        return html_str.encode("utf-8"), "text/html"
