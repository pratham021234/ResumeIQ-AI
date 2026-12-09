"""
Phase 1, Step 3 — PDF Report Generation Security Hardening Regression Tests.

Covers:
1. HTML/XML payloads (<script>, <img>, <link>) rendered literally, never parsed as markup.
2. ReportLab tags (<b>, <font>, <para>, <a>) cannot inject formatting or PDF links.
3. Ampersands, quotes, apostrophes, and nested angle brackets render literally without double escaping.
4. Malformed / unclosed tags do not crash PDF generation.
5. Payloads embedded in candidate names, skills, resume content, and job descriptions.
6. AI-generated recommendation text containing markup payloads renders safely as plain text.
7. None, empty, control-char, unexpected-type, and unusually long strings handled safely.
8. Normal formatting & legitimate reports still succeed end-to-end.
9. PDF link annotations and literal text verified via PyMuPDF inspection.
"""

import io
import uuid

import pymupdf as fitz
from fastapi.testclient import TestClient

from app.core.security import get_password_hash
from app.models.models import User
from app.services.pdf_report_service import PDFReportService, escape_pdf_text


def _extract_pdf_text_and_links(pdf_path: str):
    doc = fitz.open(pdf_path)
    try:
        text = "\n".join(page.get_text() for page in doc)
        links = [link for page in doc for link in page.get_links()]
        return text, links, len(doc)
    finally:
        doc.close()


def _normalize_ws(text: str) -> str:
    return " ".join(text.split())


class TestEscapingHelperBehavior:
    def test_escape_single_pass_and_edge_cases(self):
        assert escape_pdf_text(None, default="Fallback") == "Fallback"
        assert escape_pdf_text("", default="Fallback") == "Fallback"
        assert escape_pdf_text("AT&T <tag> 'quote' \"dbl\"") == "AT&amp;T &lt;tag&gt; &apos;quote&apos; &quot;dbl&quot;"
        # No double-escaping if already normal text with literal entity-like input
        assert escape_pdf_text("5 < 10 & 10 > 5") == "5 &lt; 10 &amp; 10 &gt; 5"
        # Control chars stripped cleanly without crashing XML
        assert "\x00" not in escape_pdf_text("abc\x00\x07def")
        # Length truncation does not bisect XML entities
        long_str = "<" * 100
        truncated = escape_pdf_text(long_str, max_length=20)
        assert truncated.endswith("...")


class TestAnalysisPDFMarkupHardening:
    def test_html_xml_and_reportlab_tag_payloads_rendered_literally(self, tmp_path):
        out_pdf = str(tmp_path / "malicious_analysis.pdf")
        payload_data = {
            "resume_title": "<script>alert(1)</script> O'Reilly & \"Partners\".pdf",
            "job_title": "<font size=99 color='red'><b>Principal</b></font> <<Architect>>",
            "company_name": "<img src='x' onerror='alert(1)'> AT&T <link rel='import'>",
            "created_at": "<b>2026-12-09</b>",
            "overall_ats_score": 85.0,
            "job_match_score": 80.0,
            "keyword_match_score": 78.0,
            "quality_score": 88.0,
            "summary": "<para>Summary with <a href='https://evil.example/phish'>Click Here</a> & </unclosed> <b>tags</b></para>",
            "keywords": [
                {"keyword": "<script>k1</script>", "category": "Critical Missing"},
                {"keyword": "C++ & <Rust>", "category": "Recommended"},
                {"keyword": "<font color=blue>Python</font>", "category": "Already Found"},
            ],
            "issues": [
                {
                    "category": "<bad_cat>",
                    "severity": "<critical>",
                    "title": "</para><script>title</script>",
                    "description": "Unclosed <b>desc & trailing <",
                    "recommendation": "<a href='https://evil.example/fix'>Fix &amp; verify</a>",
                }
            ],
            "recommendations": [
                {
                    "section": "<Experience>",
                    "title": "Add metrics & impact <>",
                    "action_item": "Include <img src=x> <font size=50>99.9%</font> uptime & O'Reilly 'style' wins",
                }
            ],
        }

        result_path = PDFReportService.generate_analysis_pdf(payload_data, out_pdf)
        assert result_path == out_pdf

        raw_text, links, page_count = _extract_pdf_text_and_links(out_pdf)
        text = _normalize_ws(raw_text)

        assert page_count >= 1
        # Injected <a> tags must never create clickable PDF URI/link annotations
        assert links == []

        # Literal strings preserved cleanly without double escaping
        assert "<script>alert(1)</script>" in text
        assert "O'Reilly & \"Partners\".pdf" in text
        assert "<font size=99 color='red'><b>Principal</b></font>" in text
        assert "<<Architect>>" in text
        assert "<img src='x' onerror='alert(1)'>" in text
        assert "AT&T <link rel='import'>" in text
        assert "<a href='https://evil.example/phish'>Click Here</a>" in text
        assert "<Experience>" in text
        assert "<font size=50>99.9%</font>" in text
        assert "&lt;" not in text
        assert "&amp;amp;" not in text

    def test_none_empty_unexpected_types_and_extremely_long_inputs(self, tmp_path):
        out_pdf = str(tmp_path / "edge_analysis.pdf")
        huge_string = ("VeryLongToken_<tag>&data_" * 400).strip()
        edge_data = {
            "resume_title": None,
            "job_title": "",
            "company_name": 12345,
            "created_at": None,
            "overall_ats_score": None,
            "job_match_score": "invalid-score",
            "keyword_match_score": 72,
            "quality_score": float("nan"),
            "summary": huge_string + "\x00\x0b\x1f",
            "keywords": "not-a-list",
            "issues": ["not-a-dict", {"category": None, "severity": None, "title": None, "description": huge_string}],
            "recommendations": [None, {"section": None, "title": "", "action_item": huge_string}],
        }

        PDFReportService.generate_analysis_pdf(edge_data, out_pdf)
        text, links, page_count = _extract_pdf_text_and_links(out_pdf)
        assert page_count >= 1
        assert links == []
        assert "ResumeIQ AI" in text

    def test_legitimate_end_to_end_analysis_and_download(self, client: TestClient):
        signup = client.post(
            "/api/auth/signup",
            json={"email": "pdf-legit@example.com", "password": "StrongPassword123!", "full_name": "Alex"},
        )
        assert signup.status_code == 200
        headers = {"Authorization": f"Bearer {signup.json()['access_token']}"}

        analysis = client.post(
            "/api/analysis",
            json={
                "resume_text": (
                    "ALEX O'REILLY & PARTNERS\n"
                    "alex@example.com | (415) 555-0199\n"
                    "SUMMARY\nBackend engineer specializing in Python, FastAPI & PostgreSQL <distributed>.\n"
                    "EXPERIENCE\nBuilt APIs serving 1M+ requests.\n"
                    "SKILLS\nPython, FastAPI, PostgreSQL, Docker\n"
                    "EDUCATION\nB.S. Computer Science"
                ),
                "resume_filename": "Alex O'Reilly <v2>.txt",
                "job_title": "Senior Backend & API Engineer",
                "job_company": "Smith & Sons",
                "job_text": "Seeking Python, FastAPI, PostgreSQL, Redis, Kubernetes & AWS expertise.",
            },
            headers=headers,
        )
        assert analysis.status_code == 200, analysis.text
        analysis_id = analysis.json()["id"]

        pdf_resp = client.get(f"/api/reports/{analysis_id}/pdf", headers=headers)
        assert pdf_resp.status_code == 200
        assert pdf_resp.content.startswith(b"%PDF-")

        doc = fitz.open(stream=pdf_resp.content, filetype="pdf")
        try:
            extracted = _normalize_ws("\n".join(p.get_text() for p in doc))
        finally:
            doc.close()
        assert "Senior Backend & API Engineer" in extracted
        assert "Smith & Sons" in extracted
        assert "Alex O'Reilly <v2>.txt" in extracted


class TestRecruiterLeaderboardPDFHardening:
    def test_recruiter_leaderboard_escapes_candidate_and_job_markup(self, tmp_path):
        out_pdf = str(tmp_path / "recruiter_leaderboard.pdf")
        candidates = [
            {
                "rank": "1<script>",
                "candidate_name": "<para>Eve</para> O'Malicious & <img src=x>",
                "email": "<a href='https://evil.attacker'>eve@example.com</a>",
                "ats_score": 91.5,
                "match_score": 88.0,
                "strengths": [
                    "<b>Strong</b> Python & <font color='red'>FastAPI</font>",
                    "Unclosed <tag & 'quotes' \"ok\"",
                ],
                "concerns": [
                    "<link href='bad'>Missing AWS</link> & <unclosed",
                    "X" * 2000,
                ],
            },
            {
                "rank": None,
                "candidate_name": None,
                "email": None,
                "ats_score": None,
                "match_score": "bad",
                "strengths": None,
                "concerns": [None, ""],
            },
        ]

        PDFReportService.generate_recruiter_leaderboard_pdf(
            job_title="<b>Staff</b> & <script>SWE</script>",
            company="<font size=40>Acme & Co</font>",
            candidates=candidates,
            output_path=out_pdf,
        )

        raw_text, links, page_count = _extract_pdf_text_and_links(out_pdf)
        text = _normalize_ws(raw_text)
        compact = "".join(raw_text.split())

        assert page_count >= 1
        assert links == []
        assert "<b>Staff</b> & <script>SWE</script>" in text
        assert "<font size=40>Acme & Co</font>" in text
        assert "<para>Eve</para> O'Malicious & <img src=x>" in text
        assert "<ahref='https://evil.attacker'>eve@example.com</a>" in compact
        assert "#1<script>" in compact
        assert "<b>Strong</b> Python & <font color='red'>FastAPI</font>" in text
        assert "<link href='bad'>Missing AWS</link> & <unclosed" in text
        assert "&lt;" not in text

    def test_recruiter_export_pdf_endpoint_with_markup_resume(self, client: TestClient, db_session):
        rec = User(
            id=str(uuid.uuid4()),
            email="pdf-recruiter@example.com",
            hashed_password=get_password_hash("RecruiterPass123!"),
            full_name="Recruiter",
            plan="enterprise",
            is_recruiter=True,
        )
        db_session.add(rec)
        db_session.commit()

        login = client.post(
            "/api/recruiter/auth/login",
            json={"email": "pdf-recruiter@example.com", "password": "RecruiterPass123!"},
        )
        assert login.status_code == 200
        headers = {"Authorization": f"Bearer {login.json()['access_token']}"}

        job = client.post(
            "/api/recruiter/jobs",
            json={
                "title": "Lead <Python> & Cloud Eng",
                "company": "R&D <Labs>",
                "description": "Python FastAPI AWS <Kubernetes>",
            },
            headers=headers,
        ).json()

        cand_txt = (
            "<b>Jane</b> & <script>alert(1)</script>\n"
            "jane.doe@example.com | (415) 555-0100\n"
            "EXPERIENCE\nPython FastAPI Kubernetes AWS <para>broken\n"
            "EDUCATION\nB.S. Computer Science"
        )
        batch = client.post(
            "/api/recruiter/screen-batch",
            data={"job_id": job["id"]},
            files=[("files", ("jane_markup.txt", io.BytesIO(cand_txt.encode("utf-8")), "text/plain"))],
            headers=headers,
        )
        assert batch.status_code == 200, batch.text

        export_resp = client.get(f"/api/recruiter/export/pdf?job_id={job['id']}", headers=headers)
        assert export_resp.status_code == 200
        assert export_resp.content.startswith(b"%PDF-")

        doc = fitz.open(stream=export_resp.content, filetype="pdf")
        try:
            text = _normalize_ws("\n".join(p.get_text() for p in doc))
            links = [link for p in doc for link in p.get_links()]
        finally:
            doc.close()

        assert links == []
        assert "Lead <Python> & Cloud Eng" in text
        assert "R&D <Labs>" in text
