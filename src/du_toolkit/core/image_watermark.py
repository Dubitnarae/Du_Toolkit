"""이미지 워터마크(글자·로고), 밈(위·아래 흰 글씨 검은 테두리)."""

from __future__ import annotations

import os
import threading
from functools import cache
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw, ImageFont

from du_toolkit.core.common import Progress, ToolkitError, check_cancel
from du_toolkit.core.image_common import open_image, save_like
from du_toolkit.core.watermark import COLORS, GAP

POSITIONS = ("가운데", "오른쪽 아래", "왼쪽 아래", "오른쪽 위", "왼쪽 위", "바둑판")
MARGIN = 0.03  # 가장자리 여백: 짧은 변 대비


@cache
def font_path(heavy: bool = False) -> str | None:
    """굵은 한글 글꼴 파일. Pretendard가 없으면 맑은 고딕 Bold(모든 Windows에 있음)."""
    names = (["Pretendard-ExtraBold.otf"] if heavy else []) + ["Pretendard-Bold.otf", "malgunbd.ttf"]
    dirs = [Path(os.environ.get("WINDIR", r"C:\Windows")) / "Fonts",
            Path(os.environ.get("LOCALAPPDATA", "")) / "Microsoft" / "Windows" / "Fonts"]
    return next((str(d / n) for n in names for d in dirs if (d / n).is_file()), None)


def _font(size: int, heavy: bool = False) -> ImageFont.FreeTypeFont:
    path = font_path(heavy)
    if path is None:
        raise ToolkitError("굵은 한글 글꼴(맑은 고딕 Bold)을 찾지 못했습니다.")
    return ImageFont.truetype(path, max(1, size))


def make_mark(opts: dict[str, Any], base_width: int) -> Image.Image:
    """워터마크 그림(RGBA): 너비 = 그림 너비 × size%, 진하기·각도 적용."""
    target = max(1, round(base_width * opts["size"] / 100))
    if opts["kind"] == "텍스트":
        text = opts["text"].strip()
        if not text:
            raise ToolkitError("워터마크 글자를 입력하세요.")
        probe = _font(100).getbbox(text)
        font = _font(round(100 * target / max(1, probe[2] - probe[0])))
        l, t, r, b = font.getbbox(text)
        mark = Image.new("RGBA", (r - l, b - t), (0, 0, 0, 0))
        color = tuple(round(c * 255) for c in COLORS[opts["color"]])
        ImageDraw.Draw(mark).text((-l, -t), text, font=font, fill=color + (255,))
    else:
        if not opts["image"].strip():
            raise ToolkitError("로고 이미지를 고르세요.")
        logo = open_image(Path(opts["image"])).convert("RGBA")
        mark = logo.resize((target, max(1, round(logo.height * target / logo.width))), Image.Resampling.LANCZOS)
    a = mark.getchannel("A").point(lambda v: v * opts["opacity"] // 100)
    mark.putalpha(a)
    if opts["angle"]:
        mark = mark.rotate(opts["angle"], resample=Image.Resampling.BICUBIC, expand=True)
    return mark


def apply_watermark(im: Image.Image, opts: dict[str, Any]) -> Image.Image:
    """그림에 워터마크를 찍은 새 그림. 원래 투명이 없으면 RGB로 돌려준다."""
    mark = make_mark(opts, im.width)
    base = im.convert("RGBA")
    W, H = base.size
    w, h = mark.size
    m = round(min(W, H) * MARGIN)
    pos = opts["position"]
    if pos == "바둑판":
        sx, sy = round(w * (1 + GAP)) or 1, round(h * (1 + GAP)) or 1
        spots = [(x, y) for y in range(-h // 2, H, sy) for x in range(-w // 2 + (y // sy % 2) * sx // 2, W, sx)]
    else:
        x = {"가운데": (W - w) // 2, "왼쪽": m, "오른쪽": W - w - m}
        y = {"가운데": (H - h) // 2, "위": m, "아래": H - h - m}
        sides = pos.split() if pos != "가운데" else ["가운데", "가운데"]
        spots = [(x[sides[0]], y[sides[1]])]
    layer = Image.new("RGBA", base.size, (0, 0, 0, 0))
    for spot in spots:
        layer.alpha_composite(mark, (max(spot[0], 0), max(spot[1], 0)), (max(-spot[0], 0), max(-spot[1], 0)))
    out = Image.alpha_composite(base, layer)
    return out if "A" in im.getbands() else out.convert("RGB")


def apply_meme(im: Image.Image, opts: dict[str, Any]) -> Image.Image:
    """위·아래 글씨(흰 글씨, 검은 테두리). size = 글자 높이(그림 높이 대비 %), 너비를 넘으면 줄인다."""
    top, bottom = opts["top"].strip(), opts["bottom"].strip()
    if not top and not bottom:
        raise ToolkitError("위나 아래 글자를 입력하세요.")
    out = im.convert("RGBA")
    W, H = out.size
    draw = ImageDraw.Draw(out)
    m = round(min(W, H) * MARGIN)
    for text, anchor, y in ((top, "mt", m), (bottom, "md", H - m)):
        if not text:
            continue
        size = max(8, round(H * opts["size"] / 100))
        font = _font(size, heavy=True)
        width = draw.textlength(text, font=font)
        if width > W - 2 * m:  # 길면 한 줄에 들어가게 줄인다
            font = _font(int(size * (W - 2 * m) / width), heavy=True)
        stroke = max(1, round(font.size / 12))
        draw.text((W / 2, y), text, font=font, anchor=anchor, fill="white", stroke_width=stroke, stroke_fill="black")
    return out if "A" in im.getbands() else out.convert("RGB")


def _edit(src: Path, task: str, fn, opts, out_dir, progress, cancel) -> Path:
    check_cancel(cancel)
    im = open_image(src)
    path = save_like(fn(im, opts), im, src, task, out_dir)
    if progress:
        progress(1, 1)
    return path


def watermark_image(src: Path, opts: dict[str, Any], out_dir: Path | None = None,
                    progress: Progress | None = None, cancel: threading.Event | None = None) -> Path:
    """워터마크를 넣어 '원본_워터마크'로 저장한다."""
    return _edit(src, "워터마크", apply_watermark, opts, out_dir, progress, cancel)


def meme_image(src: Path, opts: dict[str, Any], out_dir: Path | None = None,
               progress: Progress | None = None, cancel: threading.Event | None = None) -> Path:
    """밈 글씨를 넣어 '원본_밈'으로 저장한다."""
    return _edit(src, "밈", apply_meme, opts, out_dir, progress, cancel)
