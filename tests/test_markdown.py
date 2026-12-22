"""문서 → Markdown 테스트. kordoc 부분은 scripts/prepare_kordoc.ps1 로 준비돼 있어야 돈다(build.ps1 이 먼저 준비함)."""

from __future__ import annotations

import subprocess
import threading
from pathlib import Path

import pymupdf
import pytest

from du_toolkit.core.common import CancelledError, ToolkitError
from du_toolkit.core.kordoc import kordoc_dir
from du_toolkit.core.markdown import combine_markdown, kordoc_pages, to_markdown

needs_kordoc = pytest.mark.skipif(not (kordoc_dir() / "node.exe").is_file(), reason="kordoc 준비 안 됨(prepare_kordoc.ps1)")
ROWS = [["로트", "D50", "판정"], ["M1-1218", "23.4", "합격"], ["M2-1219", "31.0", "불합격"]]


def _table_pdf(path: Path) -> Path:
    """선 있는 한글 표 PDF."""
    doc = pymupdf.open()
    page = doc.new_page()
    for i, row in enumerate(ROWS):
        for j, cell in enumerate(row):
            x, y = 72 + j * 120, 100 + i * 25
            page.draw_rect(pymupdf.Rect(x, y, x + 120, y + 25))
            page.insert_text((x + 5, y + 17), cell, fontname="korea", fontsize=11)
    doc.save(path)
    return path


@needs_kordoc
def test_pdf_table(tmp_path: Path) -> None:
    out = to_markdown(_table_pdf(tmp_path / "한글 표.pdf"))
    assert out.name == "한글 표_MD.md"
    assert "| M2-1219 | 31.0 | 불합격 |" in out.read_text(encoding="utf-8")


@needs_kordoc
def test_hwpx(tmp_path: Path) -> None:
    md = tmp_path / "보고서.md"
    md.write_text("# 분말 시험\n\n| 로트 | 판정 |\n|---|---|\n| M1-1218 | 합격 |\n", encoding="utf-8")
    d = kordoc_dir()
    hwpx = tmp_path / "보고서.hwpx"
    subprocess.run([str(d / "node.exe"), str(d / "node_modules/kordoc/dist/cli.js"), "generate", str(md), "-o", str(hwpx)],
                   check=True, capture_output=True)
    text = to_markdown(hwpx).read_text(encoding="utf-8")
    assert "분말 시험" in text and "| M1-1218 | 합격 |" in text


@needs_kordoc
def test_network_blocked() -> None:
    """같은 권한 옵션의 node 는 인터넷에 접속하지 못한다."""
    script = "fetch('https://example.com').then(()=>console.log('OPEN')).catch(e=>console.log(e.code||e.cause?.code))"
    out = subprocess.run([str(kordoc_dir() / "node.exe"), "--permission", "-e", script], capture_output=True, text=True, timeout=60)
    assert "ERR_ACCESS_DENIED" in out.stdout


@needs_kordoc
def test_scanned_pdf_hint(tmp_path: Path) -> None:
    doc = pymupdf.open()
    doc.new_page().draw_rect(pymupdf.Rect(50, 50, 200, 200), fill=(0, 0, 0))
    doc.save(tmp_path / "스캔.pdf")
    with pytest.raises(ToolkitError, match="OCR"):
        to_markdown(tmp_path / "스캔.pdf", auto_ocr=False)


@needs_kordoc
def test_cancel(tmp_path: Path) -> None:
    cancel = threading.Event()
    cancel.set()
    with pytest.raises(CancelledError):
        to_markdown(_table_pdf(tmp_path / "a.pdf"), cancel=cancel)


def test_not_pptx(tmp_path: Path) -> None:
    fake = tmp_path / "가짜.pptx"
    fake.write_bytes(b"not a pptx")
    with pytest.raises(ToolkitError):
        to_markdown(fake)


def test_pptx_table(tmp_path: Path) -> None:
    from pptx import Presentation
    from pptx.util import Inches

    prs = Presentation()
    slide = prs.slides.add_slide(prs.slide_layouts[5])
    slide.shapes.title.text = "분말 시험 결과"
    table = slide.shapes.add_table(3, 3, Inches(1), Inches(2), Inches(6), Inches(1.5)).table
    for i, row in enumerate(ROWS):
        for j, cell in enumerate(row):
            table.cell(i, j).text = cell
    prs.save(tmp_path / "발표.pptx")
    text = to_markdown(tmp_path / "발표.pptx").read_text(encoding="utf-8")
    assert "# 분말 시험 결과" in text and "| M2-1219 | 31.0 | 불합격 |" in text


def test_csv_cp949(tmp_path: Path) -> None:
    src = tmp_path / "목록.csv"
    src.write_bytes("로트,D50\nM1-1218,23.4\n".encode("cp949"))
    text = to_markdown(src).read_text(encoding="utf-8")
    assert "| 로트 | D50 |" in text and "| M1-1218 | 23.4 |" in text


def test_permission_flags(tmp_path: Path) -> None:
    """인터넷·작업자 스레드·다른 프로그램 실행을 허락하는 옵션이 없다."""
    from du_toolkit.core.kordoc import kordoc_command

    cmd = " ".join(kordoc_command(["x"], read=[tmp_path / "a.pdf"], write=[tmp_path]))
    assert "--permission" in cmd
    assert not any(f in cmd for f in ("--allow-net", "--allow-worker", "--allow-child-process", "--allow-addons"))
    assert f"--allow-fs-write={tmp_path}\\*" in cmd


def _scan_pdf(path: Path, text: str) -> Path:
    """글자를 그림으로만 가진(스캔한 것 같은) PDF."""
    with pymupdf.open() as src:
        src.new_page().insert_text((72, 100), text, fontname="korea", fontsize=28)
        pix = src[0].get_pixmap(dpi=200)
    with pymupdf.open() as doc:
        page = doc.new_page()
        page.insert_image(page.rect, pixmap=pix)
        doc.save(path)
    return path


@needs_kordoc
def test_scanned_pdf_auto_ocr(tmp_path: Path) -> None:
    text = to_markdown(_scan_pdf(tmp_path / "스캔.pdf", "분말 시험 결과")).read_text(encoding="utf-8")
    assert "결과" in text and "![image]" not in text


@needs_kordoc
def test_pages(tmp_path: Path) -> None:
    doc = pymupdf.open()
    for i in range(5):
        doc.new_page().insert_text((72, 72), f"쪽{i + 1} 내용", fontname="korea")
    doc.save(tmp_path / "다섯쪽.pdf")
    text = to_markdown(tmp_path / "다섯쪽.pdf", pages="2, 4-").read_text(encoding="utf-8")
    assert "쪽2" in text and "쪽4" in text and "쪽5" in text and "쪽1" not in text and "쪽3" not in text


def test_kordoc_pages() -> None:
    assert kordoc_pages("1-3, 5, 8-") == "1-3,5,8-99999"
    assert kordoc_pages("-3") == "1-3"
    for bad in ("a", "3-1", "1 2", ""):
        with pytest.raises(ToolkitError):
            kordoc_pages(bad)


@needs_kordoc
def test_combine(tmp_path: Path) -> None:
    csv = tmp_path / "목록.csv"
    csv.write_bytes("로트,D50\nM1-1218,23.4\n".encode("cp949"))
    bad = tmp_path / "가짜.pptx"
    bad.write_bytes(b"x")
    (tmp_path / "out").mkdir()
    out, fails = combine_markdown([_table_pdf(tmp_path / "표.pdf"), csv, bad], "모음", tmp_path / "out")
    text = out.read_text(encoding="utf-8")
    assert out.name == "모음.md" and out.parent.name == "out"
    assert "# 파일: 표.pdf" in text and "# 파일: 목록.csv" in text and "| M1-1218 | 23.4 |" in text
    assert len(fails) == 1 and "가짜.pptx" in fails[0]


def test_combine_all_fail(tmp_path: Path) -> None:
    bad = tmp_path / "가짜.pptx"
    bad.write_bytes(b"x")
    with pytest.raises(ToolkitError, match="바꾼 파일이 없습니다"):
        combine_markdown([bad])
