import uuid
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from app.api.deps import get_db, get_current_user
from app.core.rate_limit import rate_limit_export
from app.models.models import Report, Analysis, Resume, JobDescription, User
from app.schemas.schemas import ReportOut
from app.services.document_storage import DocumentStorageService
from app.services.pdf_report_service import PDFReportService

router = APIRouter(prefix="/reports", tags=["Reports"])


@router.get("/{analysis_id}/pdf", dependencies=[rate_limit_export])
def download_report_pdf(
    analysis_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    analysis_id = DocumentStorageService.validate_identifier(analysis_id, "analysis_id")
    analysis = db.query(Analysis).filter(Analysis.id == analysis_id).first()
    if not analysis:
        raise HTTPException(status_code=404, detail="Analysis report not found")
    if not analysis.user_id or str(analysis.user_id) != str(current_user.id):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized to access this report")

    job = db.query(JobDescription).filter(JobDescription.id == analysis.job_id).first()
    report = db.query(Report).filter(Report.analysis_id == analysis_id).order_by(Report.created_at.desc()).first()

    resolved_pdf = (
        DocumentStorageService.resolve_stored_path(str(report.file_path))
        if report and report.file_path
        else None
    )

    if not resolved_pdf:
        resume = db.query(Resume).filter(Resume.id == analysis.resume_id).first()
        pdf_path = str(
            DocumentStorageService.new_storage_path(
                category="reports",
                ext=".pdf",
                stem=f"{analysis_id}_report",
            )
        )
        analysis_data = {
            "overall_ats_score": analysis.overall_ats_score,
            "job_match_score": analysis.job_match_score,
            "keyword_match_score": analysis.keyword_match_score,
            "quality_score": analysis.quality_score,
            "summary": analysis.summary,
            "resume_title": resume.title if resume else "Resume.pdf",
            "job_title": job.title if job else "Role",
            "company_name": job.company if job else "Company",
            "keywords": [{"keyword": k.keyword, "category": k.category} for k in analysis.keywords],
            "issues": [{"severity": i.severity, "category": i.category, "title": i.title, "description": i.description, "recommendation": i.recommendation} for i in analysis.issues],
            "recommendations": [{"section": r.section, "title": r.title, "action_item": r.action_item} for r in analysis.recommendations],
            "created_at": analysis.created_at.isoformat()
        }
        PDFReportService.generate_analysis_pdf(analysis_data, pdf_path)

        if report:
            setattr(report, "file_path", pdf_path)
            if not report.user_id:
                setattr(report, "user_id", str(current_user.id))
        else:
            db.add(Report(
                id=str(uuid.uuid4()),
                user_id=str(current_user.id),
                analysis_id=analysis_id,
                file_path=pdf_path,
                format="pdf"
            ))
        db.commit()

        resolved_pdf = DocumentStorageService.resolve_stored_path(pdf_path)
        if not resolved_pdf:
            raise HTTPException(status_code=500, detail="Failed to render PDF report")

    company_label = str(job.company) if job and job.company else "Report"
    return DocumentStorageService.build_private_file_response(
        file_path=resolved_pdf,
        download_name=f"ResumeIQ_Analysis_{company_label}",
        ext=".pdf",
    )


@router.get("/{analysis_id}", response_model=ReportOut)
def get_report_meta(
    analysis_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    analysis_id = DocumentStorageService.validate_identifier(analysis_id, "analysis_id")
    report = db.query(Report).filter(Report.analysis_id == analysis_id).first()
    if not report:
        raise HTTPException(status_code=404, detail="Report metadata not found")
    analysis = db.query(Analysis).filter(Analysis.id == analysis_id).first()
    owner_id = report.user_id or (analysis.user_id if analysis else None)
    if not owner_id or str(owner_id) != str(current_user.id):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized to access this report")
    return ReportOut(
        id=str(report.id),
        analysis_id=str(report.analysis_id),
        format=str(report.format or "pdf"),
        download_url=f"/api/reports/{analysis_id}/pdf",
        created_at=report.created_at,
    )
