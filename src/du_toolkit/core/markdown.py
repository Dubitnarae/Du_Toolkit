"""문서 → Markdown. 한글·PDF·Word·Excel 은 kordoc(Node.js), PowerPoint·HTML·CSV 는 MarkItDown 으로 바꾼다.

kordoc 실행과 인터넷 차단은 core/kordoc.py.
OCR 은 끈다(켜면 kordoc 이 인터넷에서 모델을 받으려 함). 스캔 PDF 는 먼저 'OCR (글자 인식)' 도구를 쓴다.
"""

from __future__ import annotations

import io
import threading
import zipfile
from pathlib import Path

from du_toolkit.core import kordoc
from du_toolkit.core.common import FileLockedError, Progress, ToolkitError, check_cancel, output_path
from du_toolkit.core.ebook import read_text

KORDOC_EXTENSIONS = (".hwp", ".hwpx", ".hml", ".pdf", ".docx", ".xlsx", ".odt")
MARKITDOWN_EXTENSIONS = (".pptx", ".html", ".htm", ".csv")
MARKDOWN_EXTENSIONS = KORDOC_EXTENSIONS + MARKITDOWN_EXTENSIONS


def _kordoc(src: Path, cancel: threading.Event | None) -> str:
    """kordoc 을 돌려 화면 출력(Markdown)을 받는다. OCR 은 끈다(켜면 인터넷에서 모델을 받으려 함)."""
    return kordoc.run([str(src), "--silent", "--ocr-mode", "off"], src.name, read=[src], cancel=cancel).out


def _markitdown(src: Path) -> str:
    """MarkItDown 으로 바꾼다. CSV 는 메모장 'ANSI'(CP949)도 읽히게 글자 인코딩을 먼저 정한다."""
    from markitdown import MarkItDown, StreamInfo

    if src.suffix.lower() == ".pptx" and not zipfile.is_zipfile(src):  # 아니면 MarkItDown 이 글자 파일로 읽어 버림
        raise ToolkitError(f"PowerPoint 파일이 아닙니다(DRM 문서일 수 있음): {src.name}")
    md = MarkItDown(enable_plugins=False)
    try:
        if src.suffix.lower() == ".csv":
            data = read_text(src).encode("utf-8")
            return md.convert_stream(io.BytesIO(data), stream_info=StreamInfo(extension=".csv", charset="utf-8")).markdown
        return md.convert_local(src).markdown
    except Exception:
        raise ToolkitError(f"열 수 없는 파일입니다(손상되었거나 암호·DRM 문서일 수 있음): {src.name}") from None


def to_markdown(
    src: Path,
    out_dir: Path | None = None,
    progress: Progress | None = None,
    cancel: threading.Event | None = None,
) -> Path:
    """'원본이름_MD.md'(UTF-8)로 저장한다."""
    check_cancel(cancel)
    ext = src.suffix.lower()
    if ext in KORDOC_EXTENSIONS:
        text = _kordoc(src, cancel)
    elif ext in MARKITDOWN_EXTENSIONS:
        text = _markitdown(src)
    else:
        raise ToolkitError(f"지원하지 않는 형식입니다: {src.name}")
    if not text.strip():
        hint = " 스캔한 PDF 라면 먼저 'OCR (글자 인식)' 도구로 글자를 넣으세요." if ext == ".pdf" else ""
        raise ToolkitError(f"읽을 글자가 없습니다: {src.name}.{hint}")
    check_cancel(cancel)
    out = output_path(src, "MD", out_dir, suffix=".md")
    try:
        out.write_text(text, encoding="utf-8")
    except PermissionError:
        raise FileLockedError() from None
    if progress:
        progress(1, 1)
    return out
