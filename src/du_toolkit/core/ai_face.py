"""얼굴 흐림: YuNet으로 얼굴을 찾아 흐리게 하거나 모자이크."""

from __future__ import annotations

import threading
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

from du_toolkit.core.ai_common import session
from du_toolkit.core.common import Progress, check_cancel
from du_toolkit.core.image_common import open_image, save_like

SIZE = 640  # YuNet 2023mar 입력 크기(고정)
SCORE = 0.6  # 놓치는 것보다 더 가리는 쪽으로 낮게
NMS = 0.3
TILE_LONG = 2560  # 조각으로 찾을 때 긴 변(이보다 크면 줄여서 — 속도)
STYLES = ("흐림", "모자이크")
Box = tuple[float, float, float, float]


def _nms(boxes: np.ndarray, scores: np.ndarray) -> list[int]:
    order, keep = scores.argsort()[::-1], []
    while order.size:
        i = order[0]
        keep.append(int(i))
        xx0 = np.maximum(boxes[i, 0], boxes[order[1:], 0])
        yy0 = np.maximum(boxes[i, 1], boxes[order[1:], 1])
        xx1 = np.minimum(boxes[i, 2], boxes[order[1:], 2])
        yy1 = np.minimum(boxes[i, 3], boxes[order[1:], 3])
        inter = np.clip(xx1 - xx0, 0, None) * np.clip(yy1 - yy0, 0, None)
        area = (boxes[:, 2] - boxes[:, 0]) * (boxes[:, 3] - boxes[:, 1])
        iou = inter / (area[i] + area[order[1:]] - inter + 1e-9)
        order = order[1:][iou <= NMS]
    return keep


def _run(sess, im: Image.Image) -> dict[str, np.ndarray]:
    """640 안에 들어가는 그림 한 장(왼쪽 위에 붙이고 나머지는 검정)을 돌린다."""
    canvas = np.zeros((SIZE, SIZE, 3), np.float32)
    canvas[: im.height, : im.width] = np.asarray(im, np.float32)[:, :, ::-1]  # BGR, 0~255 그대로
    names = [o.name for o in sess.get_outputs()]
    return dict(zip(names, sess.run(None, {"input": canvas.transpose(2, 0, 1)[None]})))


def detect_faces(im: Image.Image, progress: Progress | None = None, cancel: threading.Event | None = None) -> list[Box]:
    """얼굴 상자(왼, 위, 오른, 아래 px) 목록, 왼쪽부터.

    전체를 640px로 줄여 한 번 찾고, 큰 사진은 긴 변 최대 TILE_LONG px로 줄여 640 조각(겹침)마다 한 번 더 찾는다
    (단체 사진의 작은 얼굴용).
    """
    sess = session("face", progress, cancel)
    rgb = im.convert("RGB")
    boxes, scores = [], []

    def scan(img: Image.Image, s: float, ox: int = 0, oy: int = 0) -> None:
        b, sc = decode(_run(sess, img))
        boxes.append((b + [ox, oy, ox, oy]) / s)
        scores.append(sc)

    s = SIZE / max(im.size)
    scan(rgb.resize((max(1, round(im.width * s)), max(1, round(im.height * s))), Image.Resampling.BILINEAR), s)
    if max(im.size) > SIZE * 1.5:
        s2 = min(1.0, TILE_LONG / max(im.size))
        big = rgb.resize((round(im.width * s2), round(im.height * s2)), Image.Resampling.BILINEAR) if s2 < 1 else rgb
        step = SIZE * 3 // 4
        for y in range(0, max(1, big.height - SIZE // 4), step):
            for x in range(0, max(1, big.width - SIZE // 4), step):
                check_cancel(cancel)
                scan(big.crop((x, y, min(x + SIZE, big.width), min(y + SIZE, big.height))), s2, x, y)
    allb, alls = np.concatenate(boxes), np.concatenate(scores)
    W, H = im.size
    found = [tuple(float(v) for v in allb[i]) for i in _nms(allb, alls)]
    return sorted(((max(0.0, a), max(0.0, b), min(W, c), min(H, d)) for a, b, c, d in found), key=lambda f: f[0])


def decode(out: dict[str, np.ndarray]) -> tuple[np.ndarray, np.ndarray]:
    """YuNet 출력(stride 8·16·32의 cls·obj·bbox)을 입력 그림 px 상자와 점수로."""
    boxes, scores = [], []
    for stride in (8, 16, 32):
        cols = SIZE // stride
        cls, obj, bb = out[f"cls_{stride}"][0, :, 0], out[f"obj_{stride}"][0, :, 0], out[f"bbox_{stride}"][0]
        score = np.sqrt(np.clip(cls, 0, 1) * np.clip(obj, 0, 1))
        idx = np.nonzero(score >= SCORE)[0]
        r, c = idx // cols, idx % cols
        cx, cy = (c + bb[idx, 0]) * stride, (r + bb[idx, 1]) * stride
        w, h = np.exp(bb[idx, 2]) * stride, np.exp(bb[idx, 3]) * stride
        boxes.append(np.stack([cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2], 1))
        scores.append(score[idx])
    return np.concatenate(boxes).reshape(-1, 4), np.concatenate(scores)


def blur_boxes(im: Image.Image, boxes: list[Box], style: str = "흐림") -> Image.Image:
    """상자마다 조금 넓혀 타원으로 흐리게(또는 모자이크) 한 새 그림."""
    out = im.copy()
    for x0, y0, x1, y1 in boxes:
        pw, ph = (x1 - x0) * 0.15, (y1 - y0) * 0.15
        box = (max(0, int(x0 - pw)), max(0, int(y0 - ph)), min(im.width, int(x1 + pw) + 1), min(im.height, int(y1 + ph) + 1))
        w, h = box[2] - box[0], box[3] - box[1]
        if w < 2 or h < 2:
            continue
        part = im.crop(box)
        if style == "모자이크":
            n = max(1, max(w, h) // 8)  # 한 변에 약 8칸
            part = part.resize((max(1, w // n), max(1, h // n)), Image.Resampling.BILINEAR).resize((w, h), Image.Resampling.NEAREST)
        else:
            part = part.filter(ImageFilter.GaussianBlur(max(w, h) / 6))
        mask = Image.new("L", (w, h), 0)
        ImageDraw.Draw(mask).ellipse((0, 0, w - 1, h - 1), fill=255)
        out.paste(part, box[:2], mask if style == "흐림" else None)
    return out


def chosen_boxes(found: list[Box], size: tuple[int, int], edit: dict | None) -> list[Box]:
    """찾은 얼굴에서 뺀 것(skip: 번호)을 빼고, 끌어 그린 상자(add: 그림 비율 0~1)를 더한다."""
    edit = edit or {}
    skip = set(edit.get("skip", []))
    W, H = size
    return [b for i, b in enumerate(found) if i not in skip] + [(a * W, b * H, c * W, d * H) for a, b, c, d in edit.get("add", [])]


def blur_faces_image(
    src: Path,
    opts: dict[str, Any],
    out_dir: Path | None = None,
    progress: Progress | None = None,
    cancel: threading.Event | None = None,
) -> tuple[Path, int]:
    """얼굴을 흐려 '원본_얼굴흐림'으로 저장한다. opts: style, edits({경로: {skip, add}}). (경로, 가린 수)."""
    check_cancel(cancel)
    im = open_image(src)
    boxes = chosen_boxes(detect_faces(im, progress, cancel), im.size, opts.get("edits", {}).get(str(src)))
    check_cancel(cancel)
    path = save_like(blur_boxes(im, boxes, opts["style"]), im, src, "얼굴흐림", out_dir)
    return path, len(boxes)
