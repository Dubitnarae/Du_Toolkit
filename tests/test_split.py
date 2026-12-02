"""분할 테스트."""

import pymupdf
import pytest

from pdf_toolkit.core.common import EncryptedInputError, NotPdfError, PageRangeError
from pdf_toolkit.core.split import split_pdf

from .conftest import make_pdf


def _result(folder):
    out = {}
    for f in sorted(folder.iterdir()):
        with pymupdf.open(f) as doc:
            out[f.name] = [p.get_text().strip() for p in doc]
    return out


def test_split_range(tmp_path):
    src = make_pdf(tmp_path / "doc.pdf", 10)
    folder = split_pdf(src, "range", "1-3,5,8-")
    assert folder == tmp_path / "doc_분할"
    assert _result(folder) == {
        "doc_1-3쪽.pdf": ["Page 1", "Page 2", "Page 3"],
        "doc_5쪽.pdf": ["Page 5"],
        "doc_8-10쪽.pdf": ["Page 8", "Page 9", "Page 10"],
    }


def test_split_every(tmp_path):
    src = make_pdf(tmp_path / "doc.pdf", 5)
    assert list(_result(split_pdf(src, "every", "2"))) == ["doc_1-2쪽.pdf", "doc_3-4쪽.pdf", "doc_5쪽.pdf"]


def test_split_single_korean_out_dir(tmp_path, korean_pdf):
    out_dir = tmp_path / "결과 폴더"
    out_dir.mkdir()
    folder = split_pdf(korean_pdf, "single", "", out_dir)
    assert folder == out_dir / "견적서 (최종)_분할"
    assert _result(folder)["견적서 (최종)_2쪽.pdf"] == ["Page 2"]
    assert split_pdf(korean_pdf, "single", "", out_dir).name == "견적서 (최종)_분할_1"


def test_split_errors(plain_pdf, aes_pdf, fake_pdf):
    with pytest.raises(PageRangeError, match="5쪽은 없습니다"):
        split_pdf(plain_pdf, "range", "1,5")
    with pytest.raises(PageRangeError):
        split_pdf(plain_pdf, "every", "0")
    with pytest.raises(EncryptedInputError):
        split_pdf(aes_pdf)
    with pytest.raises(NotPdfError):
        split_pdf(fake_pdf)
    assert not list(plain_pdf.parent.glob("*_분할*"))  # 잘못된 입력이면 폴더도 만들지 않음


def test_window_merge_and_split(qtbot, plain_pdf, korean_pdf):
    from pdf_toolkit.gui.main_window import MainWindow

    win = MainWindow()
    qtbot.addWidget(win)
    win.same_dir.setChecked(True)
    win.select_tool("병합")
    win.files.add_paths([plain_pdf, korean_pdf])
    win.start()
    qtbot.waitUntil(lambda: win.worker is None, timeout=10000)
    assert [ok for _, ok, _ in win._results] == [True]

    win.select_tool("분할")
    win.panel.ranges.setText("2-")
    win.files.add_paths([plain_pdf])
    win.start()
    qtbot.waitUntil(lambda: win.worker is None, timeout=10000)
    assert all(ok for _, ok, _ in win._results)
    assert (plain_pdf.parent / "plain_분할" / "plain_2-3쪽.pdf").exists()
