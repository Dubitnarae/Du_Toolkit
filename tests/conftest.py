"""테스트용 PDF를 코드로 만든다. 바이너리 샘플은 커밋하지 않는다."""

from __future__ import annotations

from pathlib import Path

import pikepdf
import pymupdf
import pytest

TEST_PASSWORD = "test1234"


def make_pdf(path: Path, pages: int = 3) -> Path:
    """쪽마다 'Page N' 글자가 있는 PDF를 만든다."""
    doc = pymupdf.open()
    for i in range(pages):
        doc.new_page().insert_text((72, 72), f"Page {i + 1}")
    doc.save(path)
    doc.close()
    return path


def _encrypt(src: Path, dst: Path, enc: pikepdf.Encryption) -> Path:
    with pikepdf.open(src) as pdf:
        pdf.save(dst, encryption=enc)
    return dst


@pytest.fixture
def plain_pdf(tmp_path: Path) -> Path:
    """일반 3쪽 PDF."""
    return make_pdf(tmp_path / "plain.pdf")


@pytest.fixture
def aes_pdf(tmp_path: Path, plain_pdf: Path) -> Path:
    """AES-256 열기 암호 PDF."""
    enc = pikepdf.Encryption(owner=TEST_PASSWORD, user=TEST_PASSWORD, R=6)
    return _encrypt(plain_pdf, tmp_path / "aes.pdf", enc)


@pytest.fixture
def rc4_pdf(tmp_path: Path, plain_pdf: Path) -> Path:
    """구형 RC4 열기 암호 PDF."""
    enc = pikepdf.Encryption(owner=TEST_PASSWORD, user=TEST_PASSWORD, R=4, aes=False, metadata=False)
    return _encrypt(plain_pdf, tmp_path / "rc4.pdf", enc)


@pytest.fixture
def korean_pdf(tmp_path: Path) -> Path:
    """한글과 공백이 든 경로의 PDF."""
    folder = tmp_path / "업무 자료"
    folder.mkdir()
    return make_pdf(folder / "견적서 (최종).pdf")


@pytest.fixture
def fake_pdf(tmp_path: Path) -> Path:
    """확장자만 .pdf인 가짜 파일 (DRM 문서 대용)."""
    path = tmp_path / "drm.pdf"
    path.write_bytes(b"DRMONE\x00\x01" + bytes(range(256)) * 4)
    return path
