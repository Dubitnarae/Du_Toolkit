"""병합 테스트."""

import pikepdf
import pymupdf
import pytest

from pdf_toolkit.core.common import EncryptedInputError, NotPdfError, ToolkitError
from pdf_toolkit.core.merge import merge_pdfs

from .conftest import make_pdf


def _texts(path):
    with pymupdf.open(path) as doc:
        return [p.get_text().strip() for p in doc]


def test_merge_in_order(tmp_path, plain_pdf, korean_pdf):
    two = make_pdf(tmp_path / "two.pdf", 2)
    out = merge_pdfs([two, plain_pdf, korean_pdf])
    assert out.name == "two_병합.pdf"
    assert _texts(out) == ["Page 1", "Page 2", "Page 1", "Page 2", "Page 3", "Page 1", "Page 2", "Page 3"]


def test_merge_name_and_out_dir(tmp_path, plain_pdf, korean_pdf):
    out_dir = tmp_path / "결과 폴더"
    out_dir.mkdir()
    a = merge_pdfs([korean_pdf, plain_pdf], "합본 최종.pdf", out_dir)
    b = merge_pdfs([korean_pdf, plain_pdf], "합본 최종", out_dir)
    assert (a, b) == (out_dir / "합본 최종.pdf", out_dir / "합본 최종_1.pdf")


def test_encrypted_stops_with_name(plain_pdf, aes_pdf):
    with pytest.raises(EncryptedInputError, match="aes.pdf"):
        merge_pdfs([plain_pdf, aes_pdf])
    assert not list(plain_pdf.parent.glob("*_병합*"))


def test_permission_only_merges(tmp_path, plain_pdf):
    perm = tmp_path / "권한만.pdf"
    with pikepdf.open(plain_pdf) as pdf:
        pdf.save(perm, encryption=pikepdf.Encryption(owner="o", user="", R=6, allow=pikepdf.Permissions(extract=False)))
    assert len(_texts(merge_pdfs([plain_pdf, perm]))) == 6


def test_errors(plain_pdf, fake_pdf):
    with pytest.raises(NotPdfError, match="drm.pdf"):
        merge_pdfs([plain_pdf, fake_pdf])
    with pytest.raises(ToolkitError, match="2개 이상"):
        merge_pdfs([plain_pdf])
    with pytest.raises(ToolkitError, match="쓸 수 없습니다"):
        merge_pdfs([plain_pdf, plain_pdf], "a/b")
