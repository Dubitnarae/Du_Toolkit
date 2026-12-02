"""암호 설정 테스트."""

import pikepdf
import pytest

from pdf_toolkit.core.common import EncryptedInputError, NotPdfError, ToolkitError
from pdf_toolkit.core.protect import protect_pdf

PW = "새암호-1234"


def test_protect(plain_pdf):
    before = plain_pdf.read_bytes()
    out = protect_pdf(plain_pdf, PW)
    assert out.name == "plain_암호설정.pdf"
    with pytest.raises(pikepdf.PasswordError):
        pikepdf.open(out)
    with pytest.raises(pikepdf.PasswordError):
        pikepdf.open(out, password="틀림")
    with pikepdf.open(out, password=PW) as pdf:
        assert pdf.is_encrypted and len(pdf.pages) == 3
        assert pdf.encryption.R == 6  # AES-256
    assert plain_pdf.read_bytes() == before


def test_owner_password(plain_pdf):
    out = protect_pdf(plain_pdf, PW, "관리자암호")
    with pikepdf.open(out, password="관리자암호") as pdf:
        assert len(pdf.pages) == 3


def test_empty_password(plain_pdf):
    with pytest.raises(ToolkitError, match="열기 암호를 입력"):
        protect_pdf(plain_pdf, "")


def test_already_encrypted(aes_pdf):
    with pytest.raises(EncryptedInputError) as e:
        protect_pdf(aes_pdf, PW)
    assert PW not in str(e.value)


def test_not_pdf(fake_pdf):
    with pytest.raises(NotPdfError):
        protect_pdf(fake_pdf, PW)


def test_window_mismatch(qtbot, plain_pdf):
    from pdf_toolkit.gui.main_window import MainWindow

    win = MainWindow()
    qtbot.addWidget(win)
    win.select_tool("암호 설정")
    win.panel.open_pw.setText(PW)
    win.panel.confirm_pw.setText(PW + "x")
    win.files.add_paths([plain_pdf])
    win.same_dir.setChecked(True)
    win.start()
    qtbot.waitUntil(lambda: win.worker is None, timeout=10000)
    assert win._results[0][1] is False and "다릅니다" in win._results[0][2]
    assert PW not in win.log.toPlainText()
    win.panel.confirm_pw.setText(PW)
    win.start()
    qtbot.waitUntil(lambda: win.worker is None, timeout=10000)
    assert win._results[0][1] is True
