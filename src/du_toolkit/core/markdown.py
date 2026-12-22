"""문서 → Markdown. 한글·PDF·Word·Excel 은 kordoc(Node.js), PowerPoint·HTML·CSV 는 MarkItDown 으로 바꾼다.

kordoc 은 `node --permission` 으로 띄워 인터넷·파일 쓰기·다른 프로그램 실행을 막고, 읽기는 kordoc 폴더와 원본 파일만 허락한다.
OCR 은 끈다(켜면 kordoc 이 인터넷에서 모델을 받으려 함). 스캔 PDF 는 먼저 'OCR (글자 인식)' 도구를 쓴다.
"""

from __future__ import annotations

import io
import os
import subprocess
import threading
import time
import zipfile
from pathlib import Path

from du_toolkit.core.common import CancelledError, FileLockedError, Progress, ToolkitError, check_cancel, output_path
from du_toolkit.core.ebook import read_text

KORDOC_EXTENSIONS = (".hwp", ".hwpx", ".hml", ".pdf", ".docx", ".xlsx", ".odt")
MARKITDOWN_EXTENSIONS = (".pptx", ".html", ".htm", ".csv")
MARKDOWN_EXTENSIONS = KORDOC_EXTENSIONS + MARKITDOWN_EXTENSIONS
TIMEOUT = 600  # 초. 한 파일이 이보다 오래 걸리면 멈춘 것으로 본다


def kordoc_dir() -> Path:
    """node.exe 와 node_modules 가 든 폴더. exe 안이면 함께 든 것, 개발 중이면 prepare_kordoc.ps1 이 만든 것."""
    bundled = Path(__file__).resolve().parents[1] / "kordoc"
    if (bundled / "node.exe").is_file():
        return bundled
    return Path(os.environ.get("LOCALAPPDATA", "")) / "Du_Toolkit_build" / "kordoc"


def kordoc_command(src: Path) -> list[str]:
    """인터넷을 막은 kordoc 실행 명령."""
    d = kordoc_dir()
    return [
        str(d / "node.exe"), "--permission", f"--allow-fs-read={d}\\*", f"--allow-fs-read={src}", "--allow-worker",
        str(d / "node_modules" / "kordoc" / "dist" / "cli.js"), str(src), "--silent", "--ocr-mode", "off",
    ]


def _kordoc(src: Path, cancel: threading.Event | None) -> str:
    """kordoc 을 돌려 화면 출력(Markdown)을 받는다. 취소·시간 초과면 프로세스를 끝낸다."""
    if not (kordoc_dir() / "node.exe").is_file():
        raise ToolkitError("kordoc 이 설치되어 있지 않습니다(프로그램을 다시 설치하세요).")
    proc = subprocess.Popen(
        kordoc_command(src), stdout=subprocess.PIPE, stderr=subprocess.PIPE, stdin=subprocess.DEVNULL,
        creationflags=subprocess.CREATE_NO_WINDOW,
    )
    deadline = time.monotonic() + TIMEOUT
    while True:
        try:
            out, err = proc.communicate(timeout=0.5)
            break
        except subprocess.TimeoutExpired:
            if (cancel is not None and cancel.is_set()) or time.monotonic() > deadline:
                proc.kill()
                proc.communicate()
                if cancel is not None and cancel.is_set():
                    raise CancelledError() from None
                raise ToolkitError(f"{TIMEOUT // 60}분 안에 끝나지 않아 멈췄습니다: {src.name}") from None
    if proc.returncode != 0:
        lines = [x for x in err.decode("utf-8", errors="replace").splitlines() if x.strip()]
        reason = lines[-1].strip() if lines else f"종료 코드 {proc.returncode}"
        raise ToolkitError(f"바꾸지 못했습니다({reason}): {src.name}")
    return out.decode("utf-8", errors="replace")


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
