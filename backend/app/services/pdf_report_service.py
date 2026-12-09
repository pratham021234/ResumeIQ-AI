import os
import re
from typing import Dict, Any, List
from xml.sax.saxutils import escape as xml_escape
from reportlab.lib.pagesizes import letter
from reportlab.lib import colors
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, HRFlowable
)
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch

_XML_ENTITIES = {'"': "&quot;", "'": "&apos;"}
_CONTROL_CHARS_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")


def create_table_style(commands: Any) -> TableStyle:
    """Helper to instantiate TableStyle without reportlab-stubs type inference union mismatches."""
    return TableStyle(commands)


def escape_pdf_text(value: Any, default: str = "", max_length: int = 1500) -> str:
    """Escape untrusted dynamic text once for safe inclusion inside ReportLab Paragraph markup."""
    if value is None:
        raw = default
    else:
        raw = str(value)
        if not raw:
            raw = default

    cleaned = _CONTROL_CHARS_RE.sub("", raw)
    if max_length > 3 and len(cleaned) > max_length:
        cleaned = cleaned[: max_length - 3] + "..."

    return xml_escape(cleaned, entities=_XML_ENTITIES)


def _safe_float(value: Any, default: float = 0.0) -> float:
    if value is None:
        return default
    try:
        num = float(value)
        if num != num:  # NaN check
            return default
        return num
    except (TypeError, ValueError):
        return default


class PDFReportService:
    @staticmethod
    def generate_analysis_pdf(analysis_data: Dict[str, Any], output_path: str) -> str:
        parent_dir = os.path.dirname(output_path)
        if parent_dir:
            os.makedirs(parent_dir, exist_ok=True)
        doc = SimpleDocTemplate(
            output_path,
            pagesize=letter,
            rightMargin=36,
            leftMargin=36,
            topMargin=36,
            bottomMargin=36
        )

        styles = getSampleStyleSheet()

        # Custom styles
        title_style = ParagraphStyle(
            'ReportTitle',
            parent=styles['Heading1'],
            fontName='Helvetica-Bold',
            fontSize=22,
            leading=26,
            textColor=colors.HexColor("#0f172a")
        )

        subtitle_style = ParagraphStyle(
            'ReportSubtitle',
            parent=styles['Normal'],
            fontName='Helvetica',
            fontSize=10,
            leading=14,
            textColor=colors.HexColor("#64748b")
        )

        section_heading = ParagraphStyle(
            'SectionHeading',
            parent=styles['Heading2'],
            fontName='Helvetica-Bold',
            fontSize=13,
            leading=17,
            textColor=colors.HexColor("#1e293b"),
            spaceBefore=12,
            spaceAfter=6
        )

        body_style = ParagraphStyle(
            'ReportBody',
            parent=styles['Normal'],
            fontName='Helvetica',
            fontSize=9,
            leading=13,
            textColor=colors.HexColor("#334155")
        )

        story = []
        data = analysis_data if isinstance(analysis_data, dict) else {}

        # Header Banner
        raw_created = data.get("created_at")
        created_date = escape_pdf_text(str(raw_created)[:10] if raw_created else "Today", default="Today", max_length=32)
        header_data = [
            [
                Paragraph("<b>ResumeIQ AI</b> — ATS Audit Report", title_style),
                Paragraph(f"Generated: <b>{created_date}</b>", subtitle_style)
            ]
        ]
        header_table = Table(header_data, colWidths=[5.0*inch, 2.2*inch])
        header_table.setStyle(create_table_style([
            ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
            ('ALIGN', (1,0), (1,0), 'RIGHT'),
        ]))
        story.append(header_table)
        story.append(Spacer(1, 10))
        story.append(HRFlowable(width="100%", thickness=1, color=colors.HexColor("#e2e8f0"), spaceAfter=12))

        # Target Role & Resume Metadata Card
        resume_name = escape_pdf_text(data.get("resume_title"), default="Candidate Resume.pdf", max_length=200)
        job_title = escape_pdf_text(data.get("job_title"), default="Software Engineer", max_length=200)
        company = escape_pdf_text(data.get("company_name"), default="Target Company", max_length=200)

        meta_data = [
            [
                Paragraph(f"<b>Resume:</b> {resume_name}", body_style),
                Paragraph(f"<b>Target Role:</b> {job_title}", body_style),
                Paragraph(f"<b>Company:</b> {company}", body_style)
            ]
        ]
        meta_table = Table(meta_data, colWidths=[2.4*inch, 2.5*inch, 2.3*inch])
        meta_table.setStyle(create_table_style([
            ('BACKGROUND', (0,0), (-1,-1), colors.HexColor("#f8fafc")),
            ('BOX', (0,0), (-1,-1), 1, colors.HexColor("#e2e8f0")),
            ('PADDING', (0,0), (-1,-1), 8),
            ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
        ]))
        story.append(meta_table)
        story.append(Spacer(1, 12))

        # Core Metrics Overview (4 score cards)
        ats_score = _safe_float(data.get("overall_ats_score"), 0.0)
        job_match = _safe_float(data.get("job_match_score"), 0.0)
        keyword_match = _safe_float(data.get("keyword_match_score"), 0.0)
        quality_score = _safe_float(data.get("quality_score"), 0.0)

        def get_score_color(score: float):
            if score >= 80: return colors.HexColor("#10b981") # emerald
            if score >= 70: return colors.HexColor("#3b82f6") # blue
            if score >= 60: return colors.HexColor("#f59e0b") # amber
            return colors.HexColor("#ef4444") # rose

        scores_data = [
            [
                Paragraph(f"<font size=18 color='{get_score_color(ats_score).hexval()}'><b>{ats_score:.0f}/100</b></font><br/><font size=8 color='#64748b'>ATS SCORE</font>", body_style),
                Paragraph(f"<font size=18 color='{get_score_color(job_match).hexval()}'><b>{job_match:.0f}%</b></font><br/><font size=8 color='#64748b'>JOB MATCH</font>", body_style),
                Paragraph(f"<font size=18 color='{get_score_color(keyword_match).hexval()}'><b>{keyword_match:.0f}%</b></font><br/><font size=8 color='#64748b'>KEYWORD MATCH</font>", body_style),
                Paragraph(f"<font size=18 color='{get_score_color(quality_score).hexval()}'><b>{quality_score:.0f}%</b></font><br/><font size=8 color='#64748b'>RESUME QUALITY</font>", body_style)
            ]
        ]
        scores_table = Table(scores_data, colWidths=[1.8*inch, 1.8*inch, 1.8*inch, 1.8*inch])
        scores_table.setStyle(create_table_style([
            ('BACKGROUND', (0,0), (-1,-1), colors.HexColor("#f1f5f9")),
            ('BOX', (0,0), (-1,-1), 1, colors.HexColor("#cbd5e1")),
            ('ALIGN', (0,0), (-1,-1), 'CENTER'),
            ('PADDING', (0,0), (-1,-1), 10),
            ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
        ]))
        story.append(scores_table)
        story.append(Spacer(1, 14))

        # Executive Summary
        raw_summary = data.get("summary")
        if raw_summary:
            safe_summary = escape_pdf_text(raw_summary, max_length=2500)
            if safe_summary:
                story.append(Paragraph("<b>Executive Assessment</b>", section_heading))
                story.append(Paragraph(safe_summary, body_style))
                story.append(Spacer(1, 10))

        # Missing Keywords & Gap Table
        raw_keywords = data.get("keywords")
        keywords = raw_keywords if isinstance(raw_keywords, list) else []
        critical_kw = [
            escape_pdf_text(k.get("keyword"), max_length=120)
            for k in keywords
            if isinstance(k, dict) and k.get("category") == "Critical Missing" and k.get("keyword")
        ]
        recommended_kw = [
            escape_pdf_text(k.get("keyword"), max_length=120)
            for k in keywords
            if isinstance(k, dict) and k.get("category") == "Recommended" and k.get("keyword")
        ]
        found_kw = [
            escape_pdf_text(k.get("keyword"), max_length=120)
            for k in keywords
            if isinstance(k, dict) and k.get("category") == "Already Found" and k.get("keyword")
        ]

        story.append(Paragraph("<b>Keyword &amp; Technical Coverage</b>", section_heading))
        kw_rows = [
            [
                Paragraph("<font color='#b91c1c'><b>Critical Missing:</b></font>", body_style),
                Paragraph(", ".join(critical_kw[:8]) if critical_kw else "None! Excellent core keyword alignment.", body_style)
            ],
            [
                Paragraph("<font color='#b45309'><b>Recommended Additions:</b></font>", body_style),
                Paragraph(", ".join(recommended_kw[:8]) if recommended_kw else "None.", body_style)
            ],
            [
                Paragraph("<font color='#047857'><b>Successfully Matched:</b></font>", body_style),
                Paragraph(", ".join(found_kw[:10]) if found_kw else "None.", body_style)
            ]
        ]
        kw_table = Table(kw_rows, colWidths=[1.8*inch, 5.4*inch])
        kw_table.setStyle(create_table_style([
            ('BOX', (0,0), (-1,-1), 1, colors.HexColor("#e2e8f0")),
            ('INNERGRID', (0,0), (-1,-1), 0.5, colors.HexColor("#f1f5f9")),
            ('PADDING', (0,0), (-1,-1), 6),
            ('VALIGN', (0,0), (-1,-1), 'TOP'),
        ]))
        story.append(kw_table)
        story.append(Spacer(1, 12))

        # Formatting Audit Findings
        raw_issues = data.get("issues")
        issues = raw_issues if isinstance(raw_issues, list) else []
        if issues:
            story.append(Paragraph("<b>ATS Formatting &amp; Structural Compliance</b>", section_heading))
            audit_rows = [
                [
                    Paragraph("<b>Audit Category</b>", body_style),
                    Paragraph("<b>Status</b>", body_style),
                    Paragraph("<b>Finding &amp; Action</b>", body_style)
                ]
            ]
            for iss in issues[:6]:
                if not isinstance(iss, dict):
                    continue
                raw_severity = str(iss.get("severity") or "Info")
                status_color = (
                    "#10b981" if raw_severity == "Passed"
                    else ("#f59e0b" if raw_severity == "Warning" else "#ef4444")
                )
                safe_category = escape_pdf_text(iss.get("category"), default="General", max_length=120)
                safe_severity = escape_pdf_text(raw_severity.upper(), default="INFO", max_length=40)
                safe_title = escape_pdf_text(iss.get("title"), default="Finding", max_length=250)
                safe_detail = escape_pdf_text(
                    iss.get("recommendation") or iss.get("description"),
                    default="",
                    max_length=1000,
                )
                audit_rows.append([
                    Paragraph(f"<b>{safe_category}</b>", body_style),
                    Paragraph(f"<font color='{status_color}'><b>{safe_severity}</b></font>", body_style),
                    Paragraph(f"<b>{safe_title}</b>: {safe_detail}", body_style)
                ])
            audit_table = Table(audit_rows, colWidths=[1.8*inch, 1.1*inch, 4.3*inch])
            audit_table.setStyle(create_table_style([
                ('BACKGROUND', (0,0), (-1,0), colors.HexColor("#f8fafc")),
                ('BOX', (0,0), (-1,-1), 1, colors.HexColor("#e2e8f0")),
                ('INNERGRID', (0,0), (-1,-1), 0.5, colors.HexColor("#f1f5f9")),
                ('PADDING', (0,0), (-1,-1), 5),
                ('VALIGN', (0,0), (-1,-1), 'TOP'),
            ]))
            story.append(audit_table)
            story.append(Spacer(1, 12))

        # Key Recommendations
        raw_recs = data.get("recommendations")
        recs = raw_recs if isinstance(raw_recs, list) else []
        if recs:
            story.append(Paragraph("<b>Priority Action Items</b>", section_heading))
            for i, rec in enumerate(recs[:4], start=1):
                if not isinstance(rec, dict):
                    continue
                safe_section = escape_pdf_text(rec.get("section"), default="General", max_length=120)
                safe_rec_title = escape_pdf_text(rec.get("title"), default="", max_length=250)
                safe_action = escape_pdf_text(rec.get("action_item"), default="", max_length=1000)
                p_text = f"<b>{i}. [{safe_section}] {safe_rec_title}</b>: {safe_action}"
                story.append(Paragraph(p_text, body_style))
                story.append(Spacer(1, 4))

        # Footer note
        story.append(Spacer(1, 14))
        story.append(HRFlowable(width="100%", thickness=1, color=colors.HexColor("#e2e8f0"), spaceAfter=8))
        story.append(Paragraph(
            "<font color='#94a3b8' size=8>ResumeIQ AI — Proprietary ATS Compatibility Engine. This analysis report is confidential and tailored to candidate application optimization.</font>",
            body_style
        ))

        doc.build(story)
        return output_path

    @staticmethod
    def generate_recruiter_leaderboard_pdf(
        job_title: str,
        company: str,
        candidates: list,
        output_path: str
    ) -> str:
        parent_dir = os.path.dirname(output_path)
        if parent_dir:
            os.makedirs(parent_dir, exist_ok=True)
        doc = SimpleDocTemplate(
            output_path,
            pagesize=letter,
            rightMargin=36,
            leftMargin=36,
            topMargin=36,
            bottomMargin=36
        )

        styles = getSampleStyleSheet()
        title_style = ParagraphStyle(
            'RecruiterReportTitle',
            parent=styles['Heading1'],
            fontName='Helvetica-Bold',
            fontSize=20,
            leading=24,
            textColor=colors.HexColor("#0f172a")
        )
        subtitle_style = ParagraphStyle(
            'RecruiterReportSubtitle',
            parent=styles['Normal'],
            fontName='Helvetica',
            fontSize=10,
            leading=14,
            textColor=colors.HexColor("#64748b")
        )
        table_hdr = ParagraphStyle(
            'RecruiterHdr',
            parent=styles['Normal'],
            fontName='Helvetica-Bold',
            fontSize=9,
            leading=12,
            textColor=colors.HexColor("#1e293b")
        )
        body_style = ParagraphStyle(
            'RecruiterBody',
            parent=styles['Normal'],
            fontName='Helvetica',
            fontSize=8,
            leading=11,
            textColor=colors.HexColor("#334155")
        )
        bold_body = ParagraphStyle(
            'RecruiterBoldBody',
            parent=styles['Normal'],
            fontName='Helvetica-Bold',
            fontSize=8,
            leading=11,
            textColor=colors.HexColor("#0f172a")
        )

        candidate_list: List[Dict[str, Any]] = [c for c in (candidates or []) if isinstance(c, dict)]
        safe_job_title = escape_pdf_text(job_title, default="Open Role", max_length=200)
        safe_company = escape_pdf_text(company, default="Company", max_length=200)

        story = []

        # Header
        story.append(Paragraph("<b>Candidate Screening Leaderboard</b>", title_style))
        story.append(Spacer(1, 4))
        story.append(Paragraph(
            f"Position: <b>{safe_job_title}</b> at <b>{safe_company}</b> • Screened Candidates: {len(candidate_list)}",
            subtitle_style,
        ))
        story.append(Spacer(1, 12))
        story.append(HRFlowable(width="100%", thickness=1, color=colors.HexColor("#e2e8f0"), spaceAfter=12))

        # Leaderboard Table
        rows = [
            [
                Paragraph("<b>Rank</b>", table_hdr),
                Paragraph("<b>Candidate</b>", table_hdr),
                Paragraph("<b>ATS Score</b>", table_hdr),
                Paragraph("<b>Match</b>", table_hdr),
                Paragraph("<b>Top Strengths</b>", table_hdr),
                Paragraph("<b>Screening Concerns</b>", table_hdr)
            ]
        ]

        for c in candidate_list:
            rank_safe = escape_pdf_text(c.get("rank"), default="-", max_length=20)
            name_safe = escape_pdf_text(c.get("candidate_name"), default="Applicant", max_length=160)
            email_safe = escape_pdf_text(c.get("email"), default="", max_length=160)
            ats_val = _safe_float(c.get("ats_score"), 0.0)
            match_val = _safe_float(c.get("match_score"), 0.0)

            raw_strengths = c.get("strengths")
            strengths_items = [s for s in raw_strengths if s is not None][:2] if isinstance(raw_strengths, list) else []
            safe_strengths = [escape_pdf_text(s, max_length=350) for s in strengths_items if str(s).strip()]

            raw_concerns = c.get("concerns")
            concerns_items = [con for con in raw_concerns if con is not None][:2] if isinstance(raw_concerns, list) else []
            safe_concerns = [escape_pdf_text(con, max_length=350) for con in concerns_items if str(con).strip()]

            rank_str = f"#{rank_safe}"
            cand_info = f"<b>{name_safe}</b><br/><font color='#64748b'>{email_safe}</font>"
            ats_str = f"<b>{ats_val:.1f}</b>"
            match_str = f"<b>{match_val:.1f}</b>"
            strengths_str = "<br/>• ".join([""] + safe_strengths) if safe_strengths else "Strong profile alignment"
            concerns_str = "<br/>• ".join([""] + safe_concerns) if safe_concerns else "None flagged"

            rows.append([
                Paragraph(rank_str, bold_body),
                Paragraph(cand_info, body_style),
                Paragraph(ats_str, bold_body),
                Paragraph(match_str, bold_body),
                Paragraph(strengths_str, body_style),
                Paragraph(concerns_str, body_style)
            ])

        col_widths = [0.6*inch, 2.0*inch, 0.8*inch, 0.7*inch, 1.7*inch, 1.4*inch]
        leaderboard_table = Table(rows, colWidths=col_widths)
        leaderboard_table.setStyle(create_table_style([
            ('BACKGROUND', (0,0), (-1,0), colors.HexColor("#f1f5f9")),
            ('BOX', (0,0), (-1,-1), 1, colors.HexColor("#cbd5e1")),
            ('INNERGRID', (0,0), (-1,-1), 0.5, colors.HexColor("#e2e8f0")),
            ('PADDING', (0,0), (-1,-1), 6),
            ('VALIGN', (0,0), (-1,-1), 'TOP'),
        ]))
        story.append(leaderboard_table)

        # Footer
        story.append(Spacer(1, 18))
        story.append(HRFlowable(width="100%", thickness=1, color=colors.HexColor("#e2e8f0"), spaceAfter=8))
        story.append(Paragraph(
            "<font color='#94a3b8' size=8>ResumeIQ AI — Recruiter Talent Intelligence &amp; Batch Screening Engine.</font>",
            body_style
        ))

        doc.build(story)
        return output_path


