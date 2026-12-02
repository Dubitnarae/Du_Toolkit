"""core/common.py와 테스트 fixture 확인."""

import threading

import pikepdf
import pytest

from pdf_toolkit.core.common import CancelledError, check_cancel, output_path

from .conftest import TEST_PASSWORD


def test_output_path_same_folder(plain_pdf):
    assert output_path(plain_pdf, "암호해제") == plain_pdf.parent / "plain_암호해제.pdf"


def test_output_path_collision_adds_number(plain_pdf):
    first = output_path(plain_pdf, "병합")
    first.write_bytes(b"x")
    second = output_path(plain_pdf, "병합")
    assert second.name == "plain_병합_1.pdf"
    second.write_bytes(b"x")
    assert output_path(plain_pdf, "병합").name == "plain_병합_2.pdf"


def test_output_path_other_folder_and_suffix(korean_pdf, tmp_path):
    out = output_path(korean_pdf, "이미지", tmp_path, suffix="")
    assert out == tmp_path / "견적서 (최종)_이미지"


def test_check_cancel():
    ev = threading.Event()
    check_cancel(None)
    check_cancel(ev)
    ev.set()
    with pytest.raises(CancelledError):
        check_cancel(ev)


def test_fixtures(plain_pdf, aes_pdf, rc4_pdf, korean_pdf, fake_pdf):
    with pikepdf.open(plain_pdf) as pdf:
        assert len(pdf.pages) == 3 and not pdf.is_encrypted
    for enc in (aes_pdf, rc4_pdf):
        with pytest.raises(pikepdf.PasswordError):
            pikepdf.open(enc)
        with pikepdf.open(enc, password=TEST_PASSWORD) as pdf:
            assert pdf.is_encrypted and len(pdf.pages) == 3
    with pikepdf.open(korean_pdf) as pdf:
        assert len(pdf.pages) == 3
    with pytest.raises(pikepdf.PdfError):
        pikepdf.open(fake_pdf)
