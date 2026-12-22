"""문서 → Markdown. 한글·PDF·Word·Excel 은 kordoc(Node.js), PowerPoint·HTML·CSV 는 MarkItDown 으로 바꾼다.

kordoc 실행과 인터넷 차단은 core/kordoc.py.
kordoc 의 OCR 은 끈다(켜면 인터넷에서 모델을 받으려 함). 글자 없는 PDF 쪽은 이 프로그램의 OCR(core/ocr.py)로 먼저 글자를 넣는다.
"""

from __future__ import annotations

import io
import re
import tempfile
import threading
import zipfile
from pathlib import Path

from du_toolkit.core import kordoc
from du_toolkit.core.common import (
    CancelledError, FileLockedError, PageRangeError, Progress, ToolkitError, check_cancel, open_doc, output_path,
)
from du_toolkit.core.ebook import read_text
from du_toolkit.core.ocr import NothingToOcrError, ocr_pdf

KORDOC_EXTENSIONS = (".hwp", ".hwpx", ".hml", ".pdf", ".docx", ".xlsx", ".odt")
MARKITDOWN_EXTENSIONS = (".pptx", ".html", ".htm", ".csv")
MARKDOWN_EXTENSIONS = KORDOC_EXTENSIONS + MARKITDOWN_EXTENSIONS


_IMAGE_REF = re.compile(r"^!\[[^\]]*\]\(image_\d+\.\w+\)[ \t]*\r?\n?", re.M)
_RANGE = re.compile(r"^(\d+)?\s*(-)?\s*(\d+)?$")


def kordoc_pages(text: str) -> str:
    """'1-3, 5, 8-'(1부터)를 kordoc 의 -p 값으로. kordoc 은 끝 없는 범위를 몰라서 '8-' 는 '8-99999'."""
    parts = []
    for raw in text.split(","):
        m = _RANGE.match(raw.strip())
        if not m or not (m.group(1) or m.group(3)) or (m.group(1) and m.group(3) and not m.group(2)):
            raise PageRangeError(f"쪽 범위를 알 수 없습니다: '{raw.strip()}'. 예: 1-3,5,8-")
        a, dash, b = m.groups()
        if not dash:
            parts.append(a)
        else:
            lo, hi = int(a or 1), int(b or 99999)
            if lo < 1 or hi < lo:
                raise PageRangeError(f"쪽 범위가 잘못되었습니다: '{raw.strip()}'")
            parts.append(f"{lo}-{hi}")
    return ",".join(parts)


def _needs_ocr(src: Path) -> bool:
    """글자 없는 쪽이 있는 PDF 인지."""
    doc = open_doc(src)
    try:
        return any(not page.get_text().strip() for page in doc)
    finally:
        doc.close()


def _kordoc(src: Path, pages: str, auto_ocr: bool, progress: Progress | None, cancel: threading.Event | None) -> str:
    """kordoc 으로 바꾼다. 글자 없는 PDF 쪽은 임시 폴더에 OCR 사본을 만들어 그것을 읽힌다."""
    extra = ["-p", kordoc_pages(pages)] if pages.strip() else []
    with tempfile.TemporaryDirectory() as tmp:
        target = src
        if src.suffix.lower() == ".pdf" and auto_ocr and _needs_ocr(src):
            try:
                target, _ = ocr_pdf(src, Path(tmp), progress, cancel)
            except NothingToOcrError:
                pass
        args = [str(target), "--silent", "--ocr-mode", "off", *extra]
        text = kordoc.run(args, src.name, read=[target], cancel=cancel).out
    return _IMAGE_REF.sub("", text)  # 그림 파일은 꺼내지 않으므로 없는 그림을 가리키는 줄은 뺀다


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


def convert(
    src: Path,
    pages: str = "",
    auto_ocr: bool = True,
    progress: Progress | None = None,
    cancel: threading.Event | None = None,
) -> str:
    """파일 하나를 Markdown 글로 바꾼다. 쪽 범위는 PDF·한글·Word 에만 쓰인다."""
    check_cancel(cancel)
    ext = src.suffix.lower()
    if ext in KORDOC_EXTENSIONS:
        text = _kordoc(src, pages, auto_ocr, progress, cancel)
    elif ext in MARKITDOWN_EXTENSIONS:
        text = _markitdown(src)
    else:
        raise ToolkitError(f"지원하지 않는 형식입니다: {src.name}")
    if not text.strip():
        hint = " 'OCR 먼저'를 켜거나 'OCR (글자 인식)' 도구로 글자를 넣으세요." if ext == ".pdf" else ""
        raise ToolkitError(f"읽을 글자가 없습니다: {src.name}.{hint}")
    return text


def _save(out: Path, text: str) -> Path:
    """UTF-8 로 저장한다."""
    try:
        out.write_text(text, encoding="utf-8")
    except PermissionError:
        raise FileLockedError() from None
    return out


def to_markdown(
    src: Path,
    out_dir: Path | None = None,
    progress: Progress | None = None,
    cancel: threading.Event | None = None,
    pages: str = "",
    auto_ocr: bool = True,
) -> Path:
    """'원본이름_MD.md'(UTF-8)로 저장한다."""
    text = convert(src, pages, auto_ocr, progress, cancel)
    check_cancel(cancel)
    out = _save(output_path(src, "MD", out_dir, suffix=".md"), text)
    if progress:
        progress(1, 1)
    return out


def combine_markdown(
    paths: list[Path],
    name: str = "합친문서",
    out_dir: Path | None = None,
    progress: Progress | None = None,
    cancel: threading.Event | None = None,
    pages: str = "",
    auto_ocr: bool = True,
) -> tuple[Path, list[str]]:
    """여러 파일을 바꿔 '이름.md' 하나로 합친다. 실패한 파일은 건너뛰고 (결과, 실패 목록)을 돌려준다."""
    if pages.strip():
        kordoc_pages(pages)  # 잘못된 범위는 파일마다 실패하기 전에 한 번에 알린다
    parts: list[str] = []
    fails: list[str] = []
    for i, src in enumerate(paths):
        try:
            text = convert(src, pages, auto_ocr, None, cancel)
            parts.append(f"# 파일: {src.name}\n\n{text.strip()}\n")
        except CancelledError:
            raise
        except ToolkitError as e:
            fails.append(f"{src.name}: {e}")
        if progress:
            progress(i + 1, len(paths))
    if not parts:
        raise ToolkitError("바꾼 파일이 없습니다 — " + "; ".join(fails))
    safe = re.sub(r'[\\/:*?"<>|]', "_", name.strip()) or "합친문서"
    out = output_path(paths[0].parent / f"{safe}.md", "", out_dir, suffix=".md")
    return _save(out, "\n---\n\n".join(parts)), fails
