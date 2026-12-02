"""암호 해제 테스트."""

import pikepdf
import pytest

from pdf_toolkit.core.common import NotPdfError, WrongPasswordError
from pdf_toolkit.core.unlock import NotEncryptedError, unlock_pdf
from pdf_toolkit.gui.tools import all_tools

from .conftest import TEST_PASSWORD


def _assert_open_without_password(path, pages=3):
    with pikepdf.open(path) as pdf:
        assert not pdf.is_encrypted and len(pdf.pages) == pages


@pytest.mark.parametrize("fixture", ["aes_pdf", "rc4_pdf"])
def test_unlock(request, fixture):
    src = request.getfixturevalue(fixture)
    before = src.read_bytes()
    out = unlock_pdf(src, TEST_PASSWORD)
    assert out.name == f"{src.stem}_암호해제.pdf"
    _assert_open_without_password(out)
    assert src.read_bytes() == before  # 원본은 그대로


def test_permission_only(tmp_path, plain_pdf):
    src = tmp_path / "권한만.pdf"
    enc = pikepdf.Encryption(owner="owner-pw", user="", R=6, allow=pikepdf.Permissions(extract=False, print_highres=False))
    with pikepdf.open(plain_pdf) as pdf:
        pdf.save(src, encryption=enc)
    out = unlock_pdf(src, "")
    _assert_open_without_password(out)


def test_wrong_password_not_leaked(aes_pdf):
    secret = "틀린비번-9876"
    with pytest.raises(WrongPasswordError) as e:
        unlock_pdf(aes_pdf, secret)
    assert str(e.value) == "비밀번호가 틀렸습니다."
    assert secret not in str(e.value)
    assert not list(aes_pdf.parent.glob("*_암호해제*"))


def test_not_encrypted(plain_pdf):
    with pytest.raises(NotEncryptedError, match="열기 암호 없음"):
        unlock_pdf(plain_pdf, TEST_PASSWORD)
    assert not list(plain_pdf.parent.glob("*_암호해제*"))


def test_not_pdf(fake_pdf):
    with pytest.raises(NotPdfError, match="DRM"):
        unlock_pdf(fake_pdf, TEST_PASSWORD)


def test_korean_path_and_out_dir(tmp_path, korean_pdf):
    enc_src = korean_pdf.with_name("견적서 (암호).pdf")
    with pikepdf.open(korean_pdf) as pdf:
        pdf.save(enc_src, encryption=pikepdf.Encryption(owner=TEST_PASSWORD, user=TEST_PASSWORD, R=6))
    out_dir = tmp_path / "결과 폴더"
    out_dir.mkdir()
    out = unlock_pdf(enc_src, TEST_PASSWORD, out_dir)
    assert out == out_dir / "견적서 (암호)_암호해제.pdf"
    _assert_open_without_password(out)


def test_name_collision(aes_pdf):
    a = unlock_pdf(aes_pdf, TEST_PASSWORD)
    b = unlock_pdf(aes_pdf, TEST_PASSWORD)
    assert (a.name, b.name) == ("aes_암호해제.pdf", "aes_암호해제_1.pdf")


def test_window_unlock(qtbot, aes_pdf, plain_pdf):
    from pdf_toolkit.gui.main_window import MainWindow

    win = MainWindow()
    qtbot.addWidget(win)
    assert "암호 해제" in [t.name for t in all_tools()]
    win.select_tool("암호 해제")
    win.panel.password.setText(TEST_PASSWORD)
    win.files.add_paths([aes_pdf, plain_pdf])
    win.same_dir.setChecked(True)
    win.start()
    qtbot.waitUntil(lambda: win.worker is None, timeout=10000)
    assert [(n, ok) for n, ok, _ in win._results] == [("aes.pdf", True), ("plain.pdf", False)]
    assert TEST_PASSWORD not in win.log.toPlainText()
