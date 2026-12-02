"""쪽 정리 테스트."""

import pymupdf
import pytest

from pdf_toolkit.core.common import EncryptedInputError, ToolkitError
from pdf_toolkit.core.organize import organize_pages

from .conftest import make_pdf


def _read(path):
    with pymupdf.open(path) as d:
        return [(p.get_text().strip(), p.rotation) for p in d]


def test_reorder_rotate_delete(plain_pdf):
    out = organize_pages(plain_pdf, [(2, 0), (0, -90)])  # 2쪽 삭제
    assert out.name == "plain_쪽정리.pdf"
    assert _read(out) == [("Page 3", 0), ("Page 1", 270)]
    assert _read(plain_pdf) == [("Page 1", 0), ("Page 2", 0), ("Page 3", 0)]  # 원본 그대로


def test_extract(plain_pdf):
    out = organize_pages(plain_pdf, [(1, 180)], "추출")
    assert out.name == "plain_추출.pdf" and _read(out) == [("Page 2", 180)]


def test_errors(plain_pdf, aes_pdf):
    with pytest.raises(ToolkitError, match="저장할 쪽이 없습니다"):
        organize_pages(plain_pdf, [])
    with pytest.raises(ToolkitError, match="잘못된 쪽"):
        organize_pages(plain_pdf, [(3, 0)])
    with pytest.raises(ToolkitError, match="두 번"):
        organize_pages(plain_pdf, [(0, 0), (0, 90)])
    with pytest.raises(EncryptedInputError):
        organize_pages(aes_pdf, [(0, 0)])


def test_window_thumbnails(qtbot, tmp_path):
    from pdf_toolkit.gui.main_window import MainWindow

    big = make_pdf(tmp_path / "큰 문서.pdf", pages=120)
    win = MainWindow()
    qtbot.addWidget(win)
    win.select_tool("쪽 정리")
    panel = win.panel
    win.files.add_paths([big])
    qtbot.waitUntil(lambda: panel.grid.count() == 120, timeout=5000)  # 칸은 바로, 그림은 백그라운드
    qtbot.waitUntil(lambda: panel.loaded == 120, timeout=30000)

    panel.grid.item(0).setSelected(True)
    panel.rotate(90)
    panel.grid.item(1).setSelected(True)
    panel.delete_selected()  # 1쪽(회전)·2쪽 선택 → 둘 다 삭제
    assert panel.grid.count() == 118
    panel.reset()
    assert panel.grid.count() == 120 and panel.options()["pages"][0] == (0, 0)

    panel.grid.item(4).setSelected(True)
    panel.rotate(-90)
    panel.extract.setChecked(True)
    win.same_dir.setChecked(True)
    win.start()
    qtbot.waitUntil(lambda: win.worker is None, timeout=10000)
    assert win._results[0][1] is True
    assert _read(tmp_path / "큰 문서_추출.pdf") == [("Page 5", 270)]
