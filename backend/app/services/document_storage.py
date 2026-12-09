import io
import os
import re
import uuid
import zipfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, Optional, Tuple

import pymupdf as fitz
from docx import Document
from fastapi import HTTPException, UploadFile, status
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.core.config import settings

ALLOWED_RESUME_EXTENSIONS = {".pdf", ".docx", ".txt"}

CANONICAL_MIME_TYPES: Dict[str, str] = {
    ".pdf": "application/pdf",
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    ".txt": "text/plain",
}

SAFE_DOWNLOAD_CONTENT_TYPES: Dict[str, str] = {
    ".pdf": "application/pdf",
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    ".txt": "text/plain; charset=utf-8",
    ".csv": "text/csv; charset=utf-8",
}

ALLOWED_STORAGE_CATEGORIES = {"resumes", "reports", "exports"}

_BINARY_MAGIC_PREFIXES = (
    b"%PDF-",
    b"PK\x03\x04",
    b"MZ",
    b"\x7fELF",
    b"\x89PNG",
    b"\xff\xd8\xff",
    b"GIF8",
    b"Rar!",
    b"\x1f\x8b",
)

_MAX_DOCX_UNCOMPRESSED_BYTES = 50 * 1024 * 1024
_READ_CHUNK_SIZE = 64 * 1024
_CSV_FORMULA_PREFIXES = ("=", "+", "-", "@", "\t", "\r")


@dataclass
class ValidatedUpload:
    display_name: str
    ext: str
    mime_type: str
    content: bytes


class DocumentStorageService:
    """Centralized private file storage, validation, and secure download helper."""

    @staticmethod
    def get_storage_root() -> Path:
        root = Path(settings.UPLOAD_DIR).resolve()
        os.makedirs(root, exist_ok=True)
        return root

    @staticmethod
    def get_max_upload_bytes() -> int:
        mb = max(1, settings.MAX_FILE_SIZE_MB or 10)
        return mb * 1024 * 1024

    @staticmethod
    def validate_identifier(value: str, label: str = "resource identifier") -> str:
        if not value or not isinstance(value, str):
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"Invalid {label}.")
        if "\x00" in value or "/" in value or "\\" in value or ".." in value:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Invalid {label}: path traversal characters are not allowed.",
            )
        return value.strip()

    @staticmethod
    def validate_and_sanitize_upload_filename(raw_filename: Optional[str]) -> Tuple[str, str]:
        if not raw_filename or not isinstance(raw_filename, str) or not raw_filename.strip():
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Filename is required.")

        cleaned = raw_filename.strip()
        if "\x00" in cleaned or "/" in cleaned or "\\" in cleaned or ".." in cleaned:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid filename: path traversal characters are not allowed.",
            )

        ext = Path(cleaned).suffix.lower()
        if ext not in ALLOWED_RESUME_EXTENSIONS:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Unsupported file format '{ext}'. Please upload a PDF, DOCX, or TXT file.",
            )

        stem = Path(cleaned).stem
        safe_stem = re.sub(r"[^A-Za-z0-9._ -]+", "_", stem).strip(" .") or "resume"
        safe_stem = safe_stem[:100]
        return f"{safe_stem}{ext}", ext

    @staticmethod
    def sanitize_download_filename(raw_name: Optional[str], fallback_stem: str, ext: str) -> str:
        leaf = (raw_name or "").replace("\\", "/").split("/")[-1].strip()
        stem = Path(leaf).stem if leaf else ""
        safe_stem = re.sub(r"[^A-Za-z0-9._ -]+", "_", stem).strip(" .")
        if not safe_stem:
            safe_stem = re.sub(r"[^A-Za-z0-9._-]+", "_", fallback_stem).strip(" .") or "document"
        safe_stem = safe_stem[:100]
        normalized_ext = ext if ext.startswith(".") else f".{ext}"
        return f"{safe_stem}{normalized_ext}"

    @staticmethod
    def validate_file_content(content: bytes, ext: str) -> None:
        if not content:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Uploaded file is empty.")

        if ext == ".pdf":
            header_slice = content[:64].lstrip(b" \t\r\n")
            if not header_slice.startswith(b"%PDF-"):
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail="Malformed or invalid PDF document: missing PDF signature.",
                )
            doc = None
            try:
                doc = fitz.open(stream=content, filetype="pdf")
                if len(doc) < 1:
                    raise ValueError("PDF contains no pages")
                # Trigger basic page access to catch structural corruption early
                _ = doc[0].get_text()
            except Exception:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail="Malformed or unreadable PDF document.",
                )
            finally:
                if doc is not None:
                    doc.close()

        elif ext == ".docx":
            if not content[:4].startswith(b"PK\x03\x04"):
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail="Malformed or invalid DOCX document: invalid archive header.",
                )
            try:
                with zipfile.ZipFile(io.BytesIO(content)) as zf:
                    names = zf.namelist()
                    if "word/document.xml" not in names:
                        raise ValueError("Missing word/document.xml")
                    total_uncompressed = sum(info.file_size for info in zf.infolist())
                    if total_uncompressed > _MAX_DOCX_UNCOMPRESSED_BYTES:
                        raise ValueError("Expanded archive exceeds limit")
                doc = Document(io.BytesIO(content))
                _ = len(doc.paragraphs)
            except Exception:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail="Malformed or unreadable DOCX document.",
                )

        elif ext == ".txt":
            if b"\x00" in content:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail="Malformed or binary content is not allowed for TXT uploads.",
                )
            head = content.lstrip()[:16]
            if any(head.startswith(sig) for sig in _BINARY_MAGIC_PREFIXES):
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail="Binary content does not match TXT file format.",
                )
            try:
                decoded = content.decode("utf-8-sig")
            except UnicodeDecodeError:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail="TXT file must be valid UTF-8 encoded text.",
                )
            if not decoded.strip():
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail="Uploaded text document contains no readable text.",
                )
        else:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Unsupported file format '{ext}'.",
            )

    @classmethod
    async def read_and_validate_upload(
        cls,
        upload_file: UploadFile,
        max_bytes: Optional[int] = None,
    ) -> ValidatedUpload:
        display_name, ext = cls.validate_and_sanitize_upload_filename(upload_file.filename)
        limit = max_bytes if max_bytes is not None else cls.get_max_upload_bytes()

        chunks = []
        total = 0
        while True:
            chunk = await upload_file.read(_READ_CHUNK_SIZE)
            if not chunk:
                break
            total += len(chunk)
            if total > limit:
                max_mb = max(1, settings.MAX_FILE_SIZE_MB or 10)
                raise HTTPException(
                    status_code=413,
                    detail=f"File size exceeds maximum limit of {max_mb}MB.",
                )
            chunks.append(chunk)

        content = b"".join(chunks)
        cls.validate_file_content(content, ext)

        return ValidatedUpload(
            display_name=display_name,
            ext=ext,
            mime_type=CANONICAL_MIME_TYPES[ext],
            content=content,
        )

    @classmethod
    def new_storage_path(cls, category: str, ext: str, stem: Optional[str] = None) -> Path:
        if category not in ALLOWED_STORAGE_CATEGORIES:
            raise ValueError(f"Unsupported storage category: {category}")
        root = cls.get_storage_root()
        target_dir = (root / category).resolve()
        if not target_dir.is_relative_to(root):
            raise ValueError("Invalid storage directory")
        os.makedirs(target_dir, exist_ok=True)

        safe_stem = re.sub(r"[^A-Za-z0-9_-]+", "", stem) if stem else ""
        if not safe_stem:
            safe_stem = uuid.uuid4().hex
        normalized_ext = ext if ext.startswith(".") else f".{ext}"
        candidate = (target_dir / f"{safe_stem}{normalized_ext}").resolve()
        if not candidate.is_relative_to(root) or candidate.parent != target_dir:
            raise ValueError("Invalid generated storage path")
        return candidate

    @classmethod
    def save_private_bytes(cls, content: bytes, category: str, ext: str, stem: Optional[str] = None) -> str:
        target = cls.new_storage_path(category=category, ext=ext, stem=stem)
        with open(target, "wb") as f:
            f.write(content)
        return str(target)

    @classmethod
    def resolve_stored_path(cls, stored_path: Optional[str]) -> Optional[Path]:
        if not stored_path or not isinstance(stored_path, str):
            return None
        cleaned = stored_path.strip()
        if not cleaned or "\x00" in cleaned:
            return None

        raw_path = Path(cleaned)
        if ".." in raw_path.parts:
            return None

        root = cls.get_storage_root()
        candidates = []

        if raw_path.is_absolute():
            candidates.append(raw_path.resolve())
        else:
            candidates.append((root / raw_path).resolve())
            normalized = cleaned.replace("\\", "/").lstrip("./")
            if normalized.startswith("uploads/"):
                stripped = normalized[len("uploads/"):]
                if stripped:
                    candidates.append((root / stripped).resolve())
            candidates.append((Path.cwd() / raw_path).resolve())

        for candidate in candidates:
            if candidate == root:
                continue
            if candidate.is_relative_to(root) and candidate.is_file():
                return candidate

        return None

    @classmethod
    def copy_stored_file(cls, source_path: Optional[str], category: str, ext: str) -> Optional[str]:
        resolved = cls.resolve_stored_path(source_path)
        if not resolved:
            return None
        with open(resolved, "rb") as f:
            content = f.read()
        return cls.save_private_bytes(content=content, category=category, ext=ext)

    @classmethod
    def delete_stored_file_if_unreferenced(
        cls,
        db: Session,
        stored_path: Optional[str],
        exclude_resume_id: Optional[str] = None,
    ) -> None:
        resolved = cls.resolve_stored_path(stored_path)
        if not resolved:
            return

        from app.models.models import Resume, Report

        query = db.query(Resume).filter(Resume.file_path == stored_path)
        if exclude_resume_id:
            query = query.filter(Resume.id != exclude_resume_id)
        if query.first() is not None:
            return
        if db.query(Report).filter(Report.file_path == stored_path).first() is not None:
            return

        try:
            os.remove(resolved)
        except OSError:
            pass

    @staticmethod
    def build_security_headers() -> Dict[str, str]:
        return {
            "X-Content-Type-Options": "nosniff",
            "Cache-Control": "private, no-store",
            "Content-Security-Policy": "default-src 'none'; sandbox",
        }

    @classmethod
    def build_private_file_response(
        cls,
        file_path: Path,
        download_name: str,
        ext: str,
        background=None,
    ) -> FileResponse:
        normalized_ext = ext.lower() if ext.startswith(".") else f".{ext.lower()}"
        media_type = SAFE_DOWNLOAD_CONTENT_TYPES.get(normalized_ext, "application/octet-stream")
        safe_name = cls.sanitize_download_filename(download_name, "document", normalized_ext)
        return FileResponse(
            path=str(file_path),
            media_type=media_type,
            filename=safe_name,
            content_disposition_type="attachment",
            headers=cls.build_security_headers(),
            background=background,
        )

    @staticmethod
    def sanitize_csv_cell(value: Any) -> str:
        text = "" if value is None else str(value)
        if text and text[0] in _CSV_FORMULA_PREFIXES:
            return f"'{text}"
        return text
