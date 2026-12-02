"""문서 정보 테스트."""

import pikepdf
import pytest

from pdf_toolkit.core.common import EncryptedInputError, NotPdfError
from pdf_toolkit.core.metadata import date_text, read_metadata, write_metadata


@pytest.fixture
def info_pdf(plain_pdf):
    """제목·작성자·날짜와 XMP가 든 PDF."""
    with pikepdf.open(plain_pdf, allow_overwriting_input=True) as pdf:
        pdf.docinfo["/Title"] = "사내 견적서"
        pdf.docinfo["/Author"] = "홍길동"
        pdf.docinfo["/CreationDate"] = "D:20261202123000+09'00'"
        with pdf.open_metadata(set_pikepdf_as_editor=False) as meta:
            meta.load_from_docinfo(pdf.docinfo)
        pdf.save(plain_pdf)
    return plain_pdf


def test_read(info_pdf):
    info = read_metadata(info_pdf)
    assert info["/Title"] == "사내 견적서" and info["/Author"] == "홍길동"
    assert date_text(info["/CreationDate"]) == "2026-12-02 12:30"


def test_erase_all(info_pdf):
    before = info_pdf.read_bytes()
    out = write_metadata(info_pdf, None)
    assert out.name == "plain_정보수정.pdf"
    with pikepdf.open(out) as pdf:
        assert "/Info" not in pdf.trailer and "/Metadata" not in pdf.Root
        assert len(pdf.pages) == 3
    assert read_metadata(out) == {}
    assert info_pdf.read_bytes() == before


def test_change_only_given(info_pdf):
    out = write_metadata(info_pdf, {"/Title": "새 제목", "/Author": "  "})
    info = read_metadata(out)
    assert info["/Title"] == "새 제목"
    assert "/Author" not in info  # 빈 값은 지움
    assert "/CreationDate" in info  # 손대지 않은 항목은 그대로
    with pikepdf.open(out) as pdf, pdf.open_metadata() as meta:
        assert meta.get("dc:title") == "새 제목"  # XMP에 옛 제목이 남지 않음
        assert "홍길동" not in str(meta)


def test_date_text():
    assert date_text("D:2026") == "2026"
    assert date_text("이상한 값") == "이상한 값"


def test_encrypted_and_fake(aes_pdf, fake_pdf):
    with pytest.raises(EncryptedInputError):
        write_metadata(aes_pdf, None)
    with pytest.raises(NotPdfError):
        read_metadata(fake_pdf)


def test_window(qtbot, info_pdf):
    from pdf_toolkit.gui.main_window import MainWindow

    win = MainWindow()
    qtbot.addWidget(win)
    win.select_tool("문서 정보")
    win.files.add_paths([info_pdf])
    qtbot.waitUntil(lambda: win.panel.edits["/Title"].text() == "사내 견적서", timeout=5000)
    assert win.panel.dates["/CreationDate"].text() == "2026-12-02 12:30"
    win.panel.edit.setChecked(True)
    win.panel.edits["/Title"].setText("고친 제목")
    win._notify_files()  # 목록 알림이 다시 와도 고친 칸은 남는다
    assert win.panel.options() == {"changes": {"/Title": "고친 제목"}}
    win.same_dir.setChecked(True)
    win.start()
    qtbot.waitUntil(lambda: win.worker is None, timeout=10000)
    assert win._results[0][1] is True
    assert read_metadata(info_pdf.with_name("plain_정보수정.pdf"))["/Title"] == "고친 제목"
