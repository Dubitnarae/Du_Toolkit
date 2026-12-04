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


# ---- 이미지 탭 ----
def _noise_image(w: int = 800, h: int = 600):
    """잡음이 섞인 사진 같은 RGB 이미지(압축 효과가 나도록)."""
    import os

    from PIL import Image

    base = Image.linear_gradient("L").resize((w, h)).convert("RGB")
    noise = Image.frombytes("RGB", (w, h), os.urandom(w * h * 3))
    return Image.blend(base, noise, 0.3)


@pytest.fixture
def photo_jpg(tmp_path):
    """800×600 JPG(품질 100), EXIF 방향 6(오른쪽으로 90° 돌려 볼 사진)과 촬영 기기 정보."""
    im = _noise_image()
    exif = im.getexif()
    exif[0x0112] = 6
    exif[0x010F] = "TestCam"
    path = tmp_path / "현장 사진.jpg"
    im.save(path, "JPEG", quality=100, exif=exif.tobytes())
    return path


@pytest.fixture
def photo_png(tmp_path):
    """반투명 부분이 있는 400×300 PNG."""
    im = _noise_image(400, 300).convert("RGBA")
    im.putalpha(200)
    path = tmp_path / "로고.png"
    im.save(path, "PNG")
    return path


@pytest.fixture
def photo_heic(tmp_path):
    """300×200 HEIC."""
    from pillow_heif import register_heif_opener

    register_heif_opener()
    path = tmp_path / "아이폰.heic"
    _noise_image(300, 200).save(path, "HEIF")
    return path


def need_model(key: str) -> None:
    """실제 AI 모델이 이 PC에 받아져 있을 때만 시험한다(GitHub Actions에서는 건너뜀)."""
    from du_toolkit.core.ai_common import has_model

    if not has_model(key):
        pytest.skip(f"AI 모델 '{key}'이 없어 건너뜀")
