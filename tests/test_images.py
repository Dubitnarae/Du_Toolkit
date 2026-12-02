"""PDF → 이미지, 이미지 → PDF 테스트."""

import pymupdf
import pytest

from pdf_toolkit.core.common import EncryptedInputError, NotPdfError, PageRangeError, ToolkitError
from pdf_toolkit.core.images import A4, images_to_pdf, pdf_to_images

from .conftest import make_pdf


def _make_image(path, w, h):
    """w×h 픽셀 이미지를 만든다(확장자로 형식 결정)."""
    pix = pymupdf.Pixmap(pymupdf.csRGB, pymupdf.IRect(0, 0, w, h), False)
    pix.clear_with(200)
    pix.set_dpi(72, 72)  # 72dpi면 1픽셀 = 1pt
    pix.save(path)
    return path


def test_pdf_to_png_all_pages(plain_pdf):
    calls = []
    folder = pdf_to_images(plain_pdf, progress=lambda d, t: calls.append((d, t)))
    assert folder.name == "plain_이미지"
    assert sorted(f.name for f in folder.iterdir()) == ["p001.png", "p002.png", "p003.png"]
    assert calls == [(1, 3), (2, 3), (3, 3)]  # 쪽 단위 진행률


@pytest.mark.parametrize("dpi", [150, 200, 300])
def test_dpi_sets_pixel_size(plain_pdf, dpi):
    folder = pdf_to_images(plain_pdf, "jpg", dpi, "2")
    [f] = list(folder.iterdir())
    assert f.name == "p002.jpg"
    pix = pymupdf.Pixmap(f)
    with pymupdf.open(plain_pdf) as doc:
        assert abs(pix.width - doc[0].rect.width * dpi / 72) <= 1


def test_page_range_dedup_and_korean_out_dir(tmp_path, korean_pdf):
    out_dir = tmp_path / "결과 폴더"
    out_dir.mkdir()
    folder = pdf_to_images(korean_pdf, pages="1-2,2-3", out_dir=out_dir)
    assert folder == out_dir / "견적서 (최종)_이미지"
    assert sorted(f.name for f in folder.iterdir()) == ["p001.png", "p002.png", "p003.png"]


def test_pdf_to_images_errors(plain_pdf, aes_pdf, fake_pdf):
    with pytest.raises(PageRangeError, match="4쪽은 없습니다"):
        pdf_to_images(plain_pdf, pages="4")
    with pytest.raises(EncryptedInputError, match="aes.pdf"):
        pdf_to_images(aes_pdf)
    with pytest.raises(NotPdfError):
        pdf_to_images(fake_pdf)
    assert not list(plain_pdf.parent.glob("*_이미지*"))


def test_many_pages_numbering(tmp_path):
    folder = pdf_to_images(make_pdf(tmp_path / "big.pdf", 1200), dpi=150, pages="1000-")
    assert sorted(f.name for f in folder.iterdir())[0] == "p1000.png"


def test_images_to_pdf_original(tmp_path):
    a = _make_image(tmp_path / "세로.png", 200, 300)
    b = _make_image(tmp_path / "가로.jpg", 400, 100)
    out = images_to_pdf([a, b])
    assert out.name == "세로_PDF.pdf"
    with pymupdf.open(out) as doc:
        assert [(round(p.rect.width), round(p.rect.height)) for p in doc] == [(200, 300), (400, 100)]


def test_images_to_pdf_a4_and_name(tmp_path):
    a = _make_image(tmp_path / "a.png", 200, 300)
    b = _make_image(tmp_path / "b.jpeg", 400, 100)
    out = images_to_pdf([a, b], "a4", "스캔 묶음")
    assert out.name == "스캔 묶음.pdf"
    with pymupdf.open(out) as doc:
        assert doc[0].rect == A4
        assert (doc[1].rect.width, doc[1].rect.height) == (A4.height, A4.width)  # 가로 이미지는 가로 A4


def test_multi_page_tiff(tmp_path):
    src = make_pdf(tmp_path / "m.pdf", 2)
    tif = tmp_path / "multi.tif"
    with pymupdf.open(src) as doc:
        pix = [p.get_pixmap(dpi=50) for p in doc]
    # PyMuPDF는 여러 쪽 TIFF를 쓰지 못하므로 Pillow가 있을 때만 시험한다
    pil = pytest.importorskip("PIL.Image")
    imgs = [pil.frombytes("RGB", (p.width, p.height), p.samples) for p in pix]
    imgs[0].save(tif, save_all=True, append_images=imgs[1:])
    with pymupdf.open(images_to_pdf([tif])) as out:
        assert out.page_count == 2


def test_images_to_pdf_errors(tmp_path):
    bad = tmp_path / "깨진.png"
    bad.write_bytes(b"not an image")
    with pytest.raises(ToolkitError, match="깨진.png"):
        images_to_pdf([bad])
    with pytest.raises(ToolkitError, match="쓸 수 없습니다"):
        images_to_pdf([_make_image(tmp_path / "ok.png", 10, 10)], name="a:b")


def test_window_images(qtbot, plain_pdf, tmp_path):
    from pdf_toolkit.gui.main_window import MainWindow

    win = MainWindow()
    qtbot.addWidget(win)
    win.same_dir.setChecked(True)
    win.select_tool("PDF → 이미지")
    win.panel.pages.setText("1")
    win.files.add_paths([plain_pdf])
    win.start()
    qtbot.waitUntil(lambda: win.worker is None, timeout=10000)
    assert [ok for _, ok, _ in win._results] == [True]

    win.select_tool("이미지 → PDF")
    win.files.list.clear()
    win.files.add_paths([tmp_path / "plain_이미지" / "p001.png"])
    win.start()
    qtbot.waitUntil(lambda: win.worker is None, timeout=10000)
    assert [ok for _, ok, _ in win._results] == [True]
    assert (tmp_path / "plain_이미지" / "p001_PDF.pdf").exists()
