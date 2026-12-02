"""압축 테스트."""

import os

import pymupdf
import pytest

from pdf_toolkit.core.common import EncryptedInputError
from pdf_toolkit.core.compress import NotSmallerError, compress_pdf


@pytest.fixture
def image_pdf(tmp_path):
    """A4 한 쪽에 고해상도(약 240dpi) 잡음 이미지가 든 PDF."""
    w = h = 2000
    pix = pymupdf.Pixmap(pymupdf.csRGB, w, h, os.urandom(w * h * 3), 0)
    doc = pymupdf.open()
    page = doc.new_page()
    page.insert_image(page.rect, pixmap=pix)
    path = tmp_path / "사진 문서.pdf"
    doc.save(path, deflate=True)
    doc.close()
    return path


def test_compress_smaller(image_pdf):
    before = image_pdf.read_bytes()
    sizes = {}
    for preset in ("강", "중", "약"):
        out = compress_pdf(image_pdf, preset)
        sizes[preset] = out.stat().st_size
        with pymupdf.open(out) as d:
            assert d.page_count == 1
    assert sizes["강"] < sizes["중"] < sizes["약"] < len(before)
    assert image_pdf.read_bytes() == before
    assert not list(image_pdf.parent.glob("*.tmp"))


def test_not_smaller(tmp_path, plain_pdf):
    src = tmp_path / "이미 최적화.pdf"
    with pymupdf.open(plain_pdf) as d:
        d.save(src, garbage=4, deflate=True, clean=True)
    with pytest.raises(NotSmallerError, match="저장하지 않았습니다"):
        compress_pdf(src)
    assert not list(tmp_path.glob("*_압축*")) and not list(tmp_path.glob("*.tmp"))


def test_encrypted(aes_pdf):
    with pytest.raises(EncryptedInputError):
        compress_pdf(aes_pdf)


def test_window_shows_sizes(qtbot, image_pdf):
    from pdf_toolkit.gui.main_window import MainWindow

    win = MainWindow()
    qtbot.addWidget(win)
    win.select_tool("압축")
    win.files.add_paths([image_pdf])
    win.same_dir.setChecked(True)
    win.start()
    qtbot.waitUntil(lambda: win.worker is None, timeout=20000)
    assert win._results[0][1] is True and "% 감소" in win._results[0][2]
