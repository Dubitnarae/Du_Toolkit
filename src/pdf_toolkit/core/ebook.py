"""TXT·EPUB → PDF. PyMuPDF(MuPDF)가 글을 A4에 흘려 넣는다. 한글은 MuPDF 안의 대체 글꼴로 나온다."""

from __future__ import annotations

import threading
from pathlib import Path

import pymupdf

from pdf_toolkit.core.common import FileLockedError, NotPdfError, Progress, ToolkitError, check_cancel, output_path

EBOOK_EXTENSIONS = (".txt", ".epub")


def read_text(src: Path) -> str:
    """텍스트 파일을 읽는다. UTF-8(BOM 포함)이 아니면 메모장 'ANSI' 한글(CP949)로 본다."""
    data = src.read_bytes()
    for enc in ("utf-8-sig", "cp949"):
        try:
            return data.decode(enc)
        except UnicodeDecodeError:
            pass
    return data.decode("utf-8", errors="replace")


def ebook_to_pdf(
    src: Path,
    fontsize: float = 11,
    out_dir: Path | None = None,
    progress: Progress | None = None,
    cancel: threading.Event | None = None,
) -> Path:
    """'원본이름_PDF.pdf'로 저장한다."""
    check_cancel(cancel)
    out = output_path(src, "PDF", out_dir)
    ext = src.suffix.lower()
    try:
        if ext == ".txt":
            doc = pymupdf.open(stream=read_text(src).encode("utf-8"), filetype="txt")
        elif ext == ".epub":
            doc = pymupdf.open(src, filetype="epub")
        else:
            raise ToolkitError(f"TXT·EPUB 파일이 아닙니다: {src.name}")
    except ToolkitError:
        raise
    except Exception:
        raise NotPdfError(f"열 수 없는 파일입니다(손상되었거나 DRM 전자책일 수 있음): {src.name}") from None
    try:
        doc.layout(rect=pymupdf.paper_rect("a4"), fontsize=fontsize)
        check_cancel(cancel)
        pdf = pymupdf.open("pdf", doc.convert_to_pdf())
    finally:
        doc.close()
    try:
        if pdf.page_count == 0:
            raise ToolkitError(f"내용이 없습니다: {src.name}")
        check_cancel(cancel)
        try:
            pdf.save(out, garbage=3, deflate=True)
        except PermissionError:
            raise FileLockedError() from None
    finally:
        pdf.close()
    if progress:
        progress(1, 1)
    return out
