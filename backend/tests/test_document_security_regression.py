"""
Phase 1, Step 2 — Private File Storage & Document Access Security Regression Tests.

Covers:
1. Public /uploads access is unavailable (404).
2. Unauthenticated document downloads are rejected (401).
3. User A cannot download User B's resume (403).
4. User A cannot download User B's PDF report (403).
5. Recruiter cannot access documents outside their authorized scope (403).
6. Path traversal attempts are rejected at upload, route params, and stored paths.
7. Unsupported file types & spoofed MIME types are rejected (400/422).
8. Oversized uploads are rejected (413).
9. Malformed documents fail safely (422) without residue.
10. Legitimate owners can upload and download supported PDF/DOCX/TXT & report PDFs.
11. Missing or orphaned ownership records (user_id IS NULL) do not grant access (403).
12. Existing legitimate document metadata remains intact across duplicate/download operations.
"""

import io
import os
import uuid
from pathlib import Path

from fastapi.testclient import TestClient

from app.core.config import settings
from app.core.security import get_password_hash
from app.models.models import Analysis, JobDescription, Report, Resume, User


def _signup_user(client: TestClient, email: str, password: str = "StrongPass123!"):
    resp = client.post(
        "/api/auth/signup",
        json={"email": email, "password": password, "full_name": email.split("@")[0]},
    )
    assert resp.status_code == 200, resp.text
    data = resp.json()
    return data["user"], {"Authorization": f"Bearer {data['access_token']}"}


def _create_recruiter_and_login(client: TestClient, db_session, email: str):
    rec = User(
        id=str(uuid.uuid4()),
        email=email,
        hashed_password=get_password_hash("RecruiterPass123!"),
        full_name="Recruiter User",
        plan="enterprise",
        is_recruiter=True,
    )
    db_session.add(rec)
    db_session.commit()
    login = client.post(
        "/api/recruiter/auth/login",
        json={"email": email, "password": "RecruiterPass123!"},
    )
    assert login.status_code == 200, login.text
    return login.json()["user"], {"Authorization": f"Bearer {login.json()['access_token']}"}


def _upload_txt_resume(client: TestClient, headers: dict, text: str, filename: str = "resume.txt"):
    resp = client.post(
        "/api/resumes/upload",
        files={"file": (filename, io.BytesIO(text.encode("utf-8")), "text/plain")},
        data={"title": "Candidate Resume"},
        headers=headers,
    )
    assert resp.status_code == 200, resp.text
    return resp.json()


class TestPublicExposureAndAuthDownload:
    def test_1_public_uploads_mount_is_unavailable(self, client: TestClient, synthetic_resume_text):
        _, headers = _signup_user(client, "public-check@example.com")
        uploaded = _upload_txt_resume(client, headers, synthetic_resume_text, "secret_cv.txt")

        # Even knowing exact uploaded filenames inside UPLOAD_DIR returns 404
        resumes_dir = Path(settings.UPLOAD_DIR) / "resumes"
        stored_files = list(resumes_dir.glob("*"))
        assert len(stored_files) >= 1

        for path_probe in [
            "/uploads/secret_cv.txt",
            f"/uploads/resumes/{stored_files[0].name}",
            "/uploads/",
        ]:
            resp = client.get(path_probe)
            assert resp.status_code == 404, f"Unexpected /uploads exposure on {path_probe}: {resp.status_code}"

        # Cleanup reference check
        assert uploaded["file_name"] == "secret_cv.txt"

    def test_2_unauthenticated_document_downloads_rejected(self, client: TestClient):
        for route in [
            "/api/resumes/some-id/download",
            "/api/reports/some-id/pdf",
            "/api/reports/some-id",
            "/api/recruiter/candidates/some-id/resume",
            "/api/recruiter/export/csv",
            "/api/recruiter/export/pdf",
        ]:
            resp = client.get(route)
            assert resp.status_code == 401, f"Expected 401 on GET {route}, got {resp.status_code}"


class TestDocumentOwnershipAndRecruiterScope:
    def test_3_and_4_user_a_cannot_download_user_b_resume_or_report(
        self, client: TestClient, db_session, synthetic_pdf_file
    ):
        user_a, headers_a = _signup_user(client, "doc-owner-a@example.com")
        _, headers_b = _signup_user(client, "doc-attacker-b@example.com")

        with open(synthetic_pdf_file, "rb") as f:
            upload_resp = client.post(
                "/api/resumes/upload",
                files={"file": ("alice_private.pdf", f, "application/pdf")},
                data={"title": "Alice Private PDF"},
                headers=headers_a,
            )
        assert upload_resp.status_code == 200, upload_resp.text
        resume_id = upload_resp.json()["id"]

        # Create job + analysis (generates PDF report) for User A
        analysis_resp = client.post(
            "/api/analysis",
            json={
                "resume_id": resume_id,
                "job_title": "Backend Engineer",
                "job_company": "Acme",
                "job_text": "Python FastAPI PostgreSQL",
            },
            headers=headers_a,
        )
        assert analysis_resp.status_code == 200, analysis_resp.text
        analysis_id = analysis_resp.json()["id"]

        # User B cannot download User A's resume or PDF report or report metadata
        assert client.get(f"/api/resumes/{resume_id}/download", headers=headers_b).status_code == 403
        assert client.get(f"/api/reports/{analysis_id}/pdf", headers=headers_b).status_code == 403
        assert client.get(f"/api/reports/{analysis_id}", headers=headers_b).status_code == 403

        # User B cannot hit User A's analysis even via recruiter route (and isn't a recruiter -> 403)
        assert client.get(f"/api/recruiter/candidates/{analysis_id}/resume", headers=headers_b).status_code == 403

        # Metadata never leaks raw filesystem path
        meta_a = client.get(f"/api/reports/{analysis_id}", headers=headers_a)
        assert meta_a.status_code == 200
        meta_json = meta_a.json()
        assert "file_path" not in meta_json
        assert meta_json["download_url"] == f"/api/reports/{analysis_id}/pdf"

        # User A still has DB linkage intact
        db_resume = db_session.query(Resume).filter(Resume.id == resume_id).first()
        assert db_resume is not None and str(db_resume.user_id) == user_a["id"]

    def test_5_recruiter_cannot_access_documents_outside_scope(
        self, client: TestClient, db_session, synthetic_pdf_file
    ):
        _, headers_rec1 = _create_recruiter_and_login(client, db_session, "scope-rec1@co.com")
        _, headers_rec2 = _create_recruiter_and_login(client, db_session, "scope-rec2@co.com")
        _, headers_cand = _signup_user(client, "nonrec-cand@example.com")

        job1 = client.post(
            "/api/recruiter/jobs",
            json={"title": "Security Eng", "company": "Acme", "description": "Python FastAPI Security"},
            headers=headers_rec1,
        )
        assert job1.status_code == 200
        job1_id = job1.json()["id"]

        with open(synthetic_pdf_file, "rb") as f:
            batch = client.post(
                "/api/recruiter/screen-batch",
                data={"job_id": job1_id},
                files=[("files", ("candidate_jane.pdf", f, "application/pdf"))],
                headers=headers_rec1,
            )
        assert batch.status_code == 200, batch.text
        analysis_id = batch.json()["candidates"][0]["analysis_id"]

        # Recruiter 1 can download candidate resume & exports
        ok_res = client.get(f"/api/recruiter/candidates/{analysis_id}/resume", headers=headers_rec1)
        assert ok_res.status_code == 200
        assert ok_res.headers.get("x-content-type-options") == "nosniff"
        assert ok_res.content.startswith(b"%PDF-")

        # Recruiter 2 & non-recruiter candidate cannot access Recruiter 1's candidate resume or exports
        assert client.get(f"/api/recruiter/candidates/{analysis_id}/resume", headers=headers_rec2).status_code == 403
        assert client.get(f"/api/recruiter/candidates/{analysis_id}/resume", headers=headers_cand).status_code == 403
        assert client.get(f"/api/recruiter/export/csv?job_id={job1_id}", headers=headers_rec2).status_code == 403
        assert client.get(f"/api/recruiter/export/pdf?job_id={job1_id}", headers=headers_rec2).status_code == 403


class TestUploadValidationAndPathTraversal:
    def test_6_path_traversal_attempts_rejected(self, client: TestClient, db_session, synthetic_resume_text):
        user, headers = _signup_user(client, "traversal@example.com")

        for evil_name in [
            "../../outside.txt",
            "..\\..\\outside.txt",
            "folder/sub/resume.txt",
        ]:
            resp = client.post(
                "/api/resumes/upload",
                files={"file": (evil_name, io.BytesIO(synthetic_resume_text.encode("utf-8")), "text/plain")},
                headers=headers,
            )
            assert resp.status_code == 400, f"Traversal filename accepted: {evil_name}"

        nul_resp = client.post(
            "/api/resumes/upload",
            files={"file": ("resume.txt\x00.pdf", io.BytesIO(synthetic_resume_text.encode("utf-8")), "text/plain")},
            headers=headers,
        )
        assert nul_resp.status_code in (400, 422)

        # Identifier traversal on download routes
        assert client.get("/api/resumes/..%2Fmain.py/download", headers=headers).status_code in (400, 404)
        assert client.get("/api/reports/..%2F..%2F.env/pdf", headers=headers).status_code in (400, 404)

        # Stored DB path escaping storage root cannot read host files
        outside_file = Path(__file__).resolve()
        evil_resume = Resume(
            id=str(uuid.uuid4()),
            user_id=user["id"],
            title="Tampered Path",
            file_name="tampered.txt",
            file_path=str(outside_file),
            file_size=100,
            file_type="text/plain",
            raw_text="tampered",
        )
        db_session.add(evil_resume)
        db_session.commit()

        dl_resp = client.get(f"/api/resumes/{evil_resume.id}/download", headers=headers)
        assert dl_resp.status_code == 404

    def test_7_unsupported_and_spoofed_file_types_rejected(self, client: TestClient, synthetic_resume_text):
        _, headers = _signup_user(client, "formats@example.com")

        for fname, content in [
            ("payload.exe", b"MZ\x90\x00binary"),
            ("page.html", b"<html><script>alert(1)</script></html>"),
            ("image.svg", b"<svg onload=alert(1)></svg>"),
            ("legacy.doc", b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"),
        ]:
            resp = client.post(
                "/api/resumes/upload",
                files={"file": (fname, io.BytesIO(content), "application/pdf")},  # Spoofed client MIME
                headers=headers,
            )
            assert resp.status_code == 400

        # Spoofed allowed extensions with wrong magic bytes -> 422
        assert (
            client.post(
                "/api/resumes/upload",
                files={"file": ("fake.pdf", io.BytesIO(synthetic_resume_text.encode("utf-8")), "application/pdf")},
                headers=headers,
            ).status_code
            == 422
        )
        assert (
            client.post(
                "/api/resumes/upload",
                files={"file": ("fake.docx", io.BytesIO(b"not-a-zip-archive"), "application/vnd.openxmlformats-officedocument.wordprocessingml.document")},
                headers=headers,
            ).status_code
            == 422
        )
        assert (
            client.post(
                "/api/resumes/upload",
                files={"file": ("fake.txt", io.BytesIO(b"MZ\x90\x00\x00\x01binary"), "text/plain")},
                headers=headers,
            ).status_code
            == 422
        )

    def test_8_oversized_uploads_rejected(self, client: TestClient, db_session, monkeypatch):
        _, headers = _signup_user(client, "oversized@example.com")
        _, rec_headers = _create_recruiter_and_login(client, db_session, "oversize-rec@co.com")
        monkeypatch.setattr(settings, "MAX_FILE_SIZE_MB", 1)

        too_big = b"A" * (1024 * 1024 + 512)
        resp = client.post(
            "/api/resumes/upload",
            files={"file": ("huge.txt", io.BytesIO(too_big), "text/plain")},
            headers=headers,
        )
        assert resp.status_code == 413

        job = client.post(
            "/api/recruiter/jobs",
            json={"title": "Eng", "company": "Co", "description": "Python"},
            headers=rec_headers,
        ).json()
        batch_resp = client.post(
            "/api/recruiter/screen-batch",
            data={"job_id": job["id"]},
            files=[("files", ("huge_cand.txt", io.BytesIO(too_big), "text/plain"))],
            headers=rec_headers,
        )
        assert batch_resp.status_code == 413

    def test_9_malformed_documents_fail_safely(self, client: TestClient, db_session):
        user, headers = _signup_user(client, "malformed@example.com")

        corrupt_pdf = b"%PDF-1.4\n1 0 obj\n<< /Broken >>\ncorrupt-stream"
        pdf_resp = client.post(
            "/api/resumes/upload",
            files={"file": ("corrupt.pdf", io.BytesIO(corrupt_pdf), "application/pdf")},
            headers=headers,
        )
        assert pdf_resp.status_code == 422

        corrupt_docx = b"PK\x03\x04corrupt-zip-body"
        docx_resp = client.post(
            "/api/resumes/upload",
            files={"file": ("corrupt.docx", io.BytesIO(corrupt_docx), "application/octet-stream")},
            headers=headers,
        )
        assert docx_resp.status_code == 422

        empty_txt = b"   \n\t  "
        txt_resp = client.post(
            "/api/resumes/upload",
            files={"file": ("blank.txt", io.BytesIO(empty_txt), "text/plain")},
            headers=headers,
        )
        assert txt_resp.status_code == 422

        # No partial DB rows created
        assert db_session.query(Resume).filter(Resume.user_id == user["id"]).count() == 0


class TestLegitimateDocumentLifecycleAndOrphans:
    def test_10_and_12_owner_upload_download_duplicate_and_metadata(
        self,
        client: TestClient,
        db_session,
        synthetic_pdf_file,
        synthetic_docx_file,
        synthetic_resume_text,
    ):
        user, headers = _signup_user(client, "legit-docs@example.com")

        # 1) PDF upload + download + security headers
        with open(synthetic_pdf_file, "rb") as f:
            pdf_bytes = f.read()
        up_pdf = client.post(
            "/api/resumes/upload",
            files={"file": ("Alex Resume (2026).pdf", io.BytesIO(pdf_bytes), "application/octet-stream")},
            data={"title": "My PDF Resume"},
            headers=headers,
        )
        assert up_pdf.status_code == 200, up_pdf.text
        pdf_meta = up_pdf.json()
        assert pdf_meta["file_type"] == "application/pdf"  # Canonical MIME, not spoofed octet-stream
        assert pdf_meta["file_size"] == len(pdf_bytes)

        dl_pdf = client.get(f"/api/resumes/{pdf_meta['id']}/download", headers=headers)
        assert dl_pdf.status_code == 200
        assert dl_pdf.content == pdf_bytes
        assert dl_pdf.headers.get("x-content-type-options") == "nosniff"
        assert "private" in dl_pdf.headers.get("cache-control", "")
        assert "attachment" in dl_pdf.headers.get("content-disposition", "")

        # 2) DOCX upload + download
        with open(synthetic_docx_file, "rb") as f:
            docx_bytes = f.read()
        up_docx = client.post(
            "/api/resumes/upload",
            files={"file": ("alex.docx", io.BytesIO(docx_bytes), "application/vnd.openxmlformats-officedocument.wordprocessingml.document")},
            headers=headers,
        )
        assert up_docx.status_code == 200, up_docx.text
        dl_docx = client.get(f"/api/resumes/{up_docx.json()['id']}/download", headers=headers)
        assert dl_docx.status_code == 200
        assert dl_docx.content == docx_bytes
        assert dl_docx.headers.get("x-content-type-options") == "nosniff"

        # 3) TXT upload + duplicate + delete safety
        up_txt = _upload_txt_resume(client, headers, synthetic_resume_text, "notes.txt")
        dup = client.post(f"/api/resumes/{up_txt['id']}/duplicate", headers=headers)
        assert dup.status_code == 200
        dup_id = dup.json()["id"]

        # Deleting the duplicate leaves the original's file intact and downloadable
        del_dup = client.delete(f"/api/resumes/{dup_id}", headers=headers)
        assert del_dup.status_code == 200
        orig_dl = client.get(f"/api/resumes/{up_txt['id']}/download", headers=headers)
        assert orig_dl.status_code == 200
        assert orig_dl.content.decode("utf-8") == synthetic_resume_text

        # 4) Report PDF generation & download
        an = client.post(
            "/api/analysis",
            json={
                "resume_id": pdf_meta["id"],
                "job_title": "Staff Backend",
                "job_company": "Stripe",
                "job_text": "Python FastAPI AWS PostgreSQL",
            },
            headers=headers,
        )
        assert an.status_code == 200, an.text
        an_id = an.json()["id"]
        rep_dl = client.get(f"/api/reports/{an_id}/pdf", headers=headers)
        assert rep_dl.status_code == 200
        assert rep_dl.content.startswith(b"%PDF-")
        assert rep_dl.headers.get("x-content-type-options") == "nosniff"

        # Verify stored paths are inside isolated storage_root
        row = db_session.query(Resume).filter(Resume.id == pdf_meta["id"]).first()
        assert row is not None and row.user_id == user["id"]
        assert Path(str(row.file_path)).resolve().is_relative_to(Path(settings.UPLOAD_DIR).resolve())

    def test_11_orphaned_records_do_not_grant_access(self, client: TestClient, db_session):
        _, headers = _signup_user(client, "orphan-tester@example.com")
        _, rec_headers = _create_recruiter_and_login(client, db_session, "orphan-rec@co.com")

        reports_dir = Path(settings.UPLOAD_DIR) / "resumes"
        os.makedirs(reports_dir, exist_ok=True)
        orphan_file = reports_dir / "orphan_secret.txt"
        orphan_file.write_text("Legacy orphaned PII resume", encoding="utf-8")

        orphan_resume = Resume(
            id=str(uuid.uuid4()),
            user_id=None,
            title="Orphan Resume",
            file_name="orphan.txt",
            file_path=str(orphan_file),
            file_size=26,
            file_type="text/plain",
            raw_text="Legacy orphaned PII resume",
        )
        orphan_job = JobDescription(
            id=str(uuid.uuid4()),
            user_id=None,
            title="Orphan Job",
            company="OldCo",
            raw_text="Python",
        )
        orphan_analysis = Analysis(
            id=str(uuid.uuid4()),
            user_id=None,
            resume_id=orphan_resume.id,
            job_id=orphan_job.id,
            overall_ats_score=80.0,
            job_match_score=80.0,
            keyword_match_score=80.0,
            quality_score=80.0,
            summary="Orphan summary",
        )
        orphan_report = Report(
            id=str(uuid.uuid4()),
            user_id=None,
            analysis_id=orphan_analysis.id,
            file_path=str(orphan_file),
            format="pdf",
        )
        db_session.add_all([orphan_resume, orphan_job, orphan_analysis, orphan_report])
        db_session.commit()

        assert client.get(f"/api/resumes/{orphan_resume.id}", headers=headers).status_code == 403
        assert client.get(f"/api/resumes/{orphan_resume.id}/download", headers=headers).status_code == 403
        assert client.get(f"/api/reports/{orphan_analysis.id}", headers=headers).status_code == 403
        assert client.get(f"/api/reports/{orphan_analysis.id}/pdf", headers=headers).status_code == 403
        assert client.get(f"/api/recruiter/candidates/{orphan_analysis.id}/resume", headers=rec_headers).status_code == 403

    def test_recruiter_exports_sanitize_csv_formulas_and_stream_pdf(
        self, client: TestClient, db_session
    ):
        _, rec_headers = _create_recruiter_and_login(client, db_session, "export-rec@co.com")
        job = client.post(
            "/api/recruiter/jobs",
            json={"title": "Data Eng", "company": "Acme", "description": "Python SQL"},
            headers=rec_headers,
        ).json()

        payload = "=CMD|'/C calc'!A0\nPython SQL Backend Engineer\nemail@example.com\n"
        batch = client.post(
            "/api/recruiter/screen-batch",
            data={"job_id": job["id"]},
            files=[("files", ("formula_cand.txt", io.BytesIO(payload.encode("utf-8")), "text/plain"))],
            headers=rec_headers,
        )
        assert batch.status_code == 200, batch.text

        csv_resp = client.get(f"/api/recruiter/export/csv?job_id={job['id']}", headers=rec_headers)
        assert csv_resp.status_code == 200
        assert csv_resp.headers.get("x-content-type-options") == "nosniff"
        csv_text = csv_resp.content.decode("utf-8")
        # Formula-triggering candidate line/name cannot start unescaped with '='
        assert "\n=CMD" not in csv_text and ",=CMD" not in csv_text

        pdf_resp = client.get(f"/api/recruiter/export/pdf?job_id={job['id']}", headers=rec_headers)
        assert pdf_resp.status_code == 200
        assert pdf_resp.headers.get("x-content-type-options") == "nosniff"
        assert pdf_resp.content.startswith(b"%PDF-")
