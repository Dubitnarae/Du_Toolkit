"""문서 사진 펴기: 휴대폰으로 비스듬히 찍은 종이의 네 모서리를 찾아 반듯하게 펴고, 스캔처럼 다듬어 PDF·그림으로 저장한다."""

from __future__ import annotations

import threading
from pathlib import Path

import numpy as np
from PIL import Image

from du_toolkit.core.common import Progress, ToolkitError, check_cancel, output_path
from du_toolkit.core.image_common import open_image, save_like

LOOKS = ("컬러", "회색", "흑백(스캔처럼)")
FIND_SIZE = 1000  # 모서리는 이 크기로 줄인 그림에서 찾는다(빠르고 잡티에 덜 흔들림)


class NoPaperError(ToolkitError):
    """종이 테두리를 못 찾음."""


def find_corners(im: Image.Image) -> np.ndarray:
    """종이 네 모서리(원본 px, 왼위·오른위·오른아래·왼아래 순 4×2)를 찾는다."""
    import cv2

    scale = min(1.0, FIND_SIZE / max(im.size))
    small = np.asarray(im.convert("L").resize((max(1, round(im.width * scale)), max(1, round(im.height * scale)))))
    edges = cv2.Canny(cv2.GaussianBlur(small, (5, 5), 0), 50, 150)
    edges = cv2.dilate(edges, np.ones((3, 3), np.uint8))
    contours, _ = cv2.findContours(edges, cv2.RETR_LIST, cv2.CHAIN_APPROX_SIMPLE)
    area = small.shape[0] * small.shape[1]
    for c in sorted(contours, key=cv2.contourArea, reverse=True)[:10]:
        quad = cv2.approxPolyDP(c, 0.02 * cv2.arcLength(c, True), True)
        if len(quad) == 4 and cv2.isContourConvex(quad) and cv2.contourArea(quad) > 0.2 * area:
            return _order(quad.reshape(4, 2).astype(np.float32) / scale)
    raise NoPaperError("종이 테두리를 찾지 못했습니다. 종이와 다른 색 바닥에 놓고 네 모서리가 다 나오게 찍어 주세요.")


def _order(pts: np.ndarray) -> np.ndarray:
    """점 넷을 왼위·오른위·오른아래·왼아래 순으로."""
    s, d = pts.sum(axis=1), np.diff(pts, axis=1).ravel()
    return np.array([pts[s.argmin()], pts[d.argmin()], pts[s.argmax()], pts[d.argmax()]], dtype=np.float32)


def flatten_page(im: Image.Image, look: str = "컬러") -> Image.Image:
    """모서리를 찾아 반듯하게 편 뒤 고른 모양(컬러·회색·흑백)으로 다듬는다."""
    import cv2

    tl, tr, br, bl = corners = find_corners(im)
    w = round(max(np.linalg.norm(tr - tl), np.linalg.norm(br - bl)))
    h = round(max(np.linalg.norm(bl - tl), np.linalg.norm(br - tr)))
    target = np.array([[0, 0], [w - 1, 0], [w - 1, h - 1], [0, h - 1]], dtype=np.float32)
    matrix = cv2.getPerspectiveTransform(corners, target)
    flat = cv2.warpPerspective(np.asarray(im.convert("RGB")), matrix, (w, h), flags=cv2.INTER_CUBIC)
    m = max(2, round(min(w, h) * 0.005))  # 테두리에 걸친 바닥색 줄을 잘라 냄
    flat = np.ascontiguousarray(flat[m:h - m, m:w - m])
    if look == "컬러":
        return Image.fromarray(flat)
    gray = cv2.cvtColor(flat, cv2.COLOR_RGB2GRAY)
    if look == "회색":
        return Image.fromarray(gray)
    # 그림자·조명 차이를 이기려고 주변 밝기 기준으로 흑백을 가른다
    block = max(15, (min(flat.shape[:2]) // 30) | 1)
    return Image.fromarray(cv2.adaptiveThreshold(gray, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY, block, 15))


def scan_photo(
    src: Path,
    look: str = "컬러",
    fmt: str = "PDF",
    out_dir: Path | None = None,
    progress: Progress | None = None,
    cancel: threading.Event | None = None,
) -> Path:
    """사진 한 장을 펴서 '원본_스캔.pdf'(A4 크기에 맞춘 해상도) 또는 원본 형식 그림으로 저장한다."""
    check_cancel(cancel)
    im = open_image(src)
    flat = flatten_page(im, look)
    check_cancel(cancel)
    if fmt == "PDF":
        out = output_path(src, "스캔", out_dir)
        dpi = max(flat.size) / 11.69  # 긴 쪽이 A4 긴 쪽(297mm)이 되게
        flat.save(out, "PDF", resolution=dpi)
    else:
        out = save_like(flat, im, src, "스캔", out_dir)
    if progress:
        progress(1, 1)
    return out
