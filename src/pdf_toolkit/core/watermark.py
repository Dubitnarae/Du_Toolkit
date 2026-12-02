"""워터마크: 텍스트나 이미지를 투명도·각도를 주어 쪽 가운데나 바둑판으로 넣는다.

워터마크를 1쪽짜리 작은 PDF로 한 번 만들고, 쪽마다 show_pdf_page로 찍는다(같은 개체를 다시 써서 파일이 덜 커진다).
"""

from __future__ import annotations

import math
import threading
from pathlib import Path

import pymupdf

from pdf_toolkit.core.common import FileLockedError, Progress, ToolkitError, check_cancel, open_doc, output_path
from pdf_toolkit.core.page_numbers import target_pages

KINDS = ("텍스트", "이미지")
LAYOUTS = ("가운데", "바둑판")
COLORS = {"회색": (0.5, 0.5, 0.5), "빨강": (0.8, 0, 0), "파랑": (0, 0.25, 0.8), "검정": (0, 0, 0)}
GAP = 0.15  # 바둑판 간격: 돌린 상자의 긴 변의 몇 배를 띄울지


def make_stamp(opts: dict) -> pymupdf.Document:
    """워터마크 1쪽 문서를 만든다. 투명도는 여기서 넣는다."""
    alpha = opts["opacity"] / 100
    stamp = pymupdf.open()
    if opts["kind"] == "텍스트":
        text = opts["text"].strip()
        if not text:
            raise ToolkitError("워터마크 글자를 입력하세요.")
        font = pymupdf.Font("korea")  # PDF 기본 글꼴에는 한글이 없다
        size = opts["size"]
        page = stamp.new_page(width=font.text_length(text, size), height=(font.ascender - font.descender) * size)
        # 'korea' 이름만 쓰면 내장되지 않은 참조 글꼴이 들어가 잰 너비와 그려지는 너비가 달라진다 → 글꼴을 직접 넣고 쓴 글자만 남김
        writer = pymupdf.TextWriter(page.rect, opacity=alpha, color=COLORS[opts["color"]])
        writer.append((0, font.ascender * size), text, font=font, fontsize=size)
        writer.write_text(page)
        stamp.subset_fonts()
        return stamp
    if not opts["image"].strip():
        raise ToolkitError("워터마크 이미지를 고르세요.")
    try:
        pix = pymupdf.Pixmap(opts["image"])
    except Exception:
        raise ToolkitError(f"워터마크 이미지를 읽을 수 없습니다: {Path(opts['image']).name}") from None
    if pix.colorspace is None or pix.colorspace.n != 3:
        pix = pymupdf.Pixmap(pymupdf.csRGB, pix)
    if not pix.alpha:
        pix = pymupdf.Pixmap(pix, 1)
    if alpha < 1:  # 이미지의 원래 투명 부분은 그대로 두고 전체를 더 옅게
        pix.set_alpha(bytes(int(a * alpha) for a in pix.samples[pix.n - 1 :: pix.n]))
    page = stamp.new_page(width=pix.width, height=pix.height)
    page.insert_image(page.rect, pixmap=pix)
    return stamp


def place_stamp(page: pymupdf.Page, stamp: pymupdf.Document, opts: dict) -> None:
    """보이는 화면 기준으로 가운데 또는 바둑판으로 찍는다. 각도는 양수면 시계 반대 방향."""
    r = page.rect
    src = stamp[0].rect
    if opts["kind"] == "이미지":  # 이미지는 쪽 너비의 몇 %로
        w = r.width * opts["scale"] / 100
        h = w * src.height / src.width
    else:
        w, h = src.width, src.height
    a = math.radians(opts["angle"])
    bw = abs(w * math.cos(a)) + abs(h * math.sin(a))  # 돌린 뒤 차지하는 상자
    bh = abs(w * math.sin(a)) + abs(h * math.cos(a))
    if opts["layout"] == "가운데":
        centers = [(r.width / 2, r.height / 2)]
    else:
        gap = max(bw, bh) * GAP  # 가로로 긴 글자도 줄 사이가 붙지 않게 긴 쪽 기준
        sx, sy = bw + gap, bh + gap
        nx, ny = math.ceil(r.width / sx / 2) + 1, math.ceil(r.height / sy / 2) + 1
        centers = [
            (r.width / 2 + i * sx + (sx / 2 if j % 2 else 0), r.height / 2 + j * sy)  # 줄마다 반 칸 밀기
            for j in range(-ny, ny + 1)
            for i in range(-nx, nx + 1)
        ]
        centers = [(x, y) for x, y in centers if -bw / 2 < x < r.width + bw / 2 and -bh / 2 < y < r.height + bh / 2]
    for x, y in centers:
        box = pymupdf.Rect(x - bw / 2, y - bh / 2, x + bw / 2, y + bh / 2)
        # 회전된 쪽: 자리는 회전 전 좌표로 바꾸고, 각도에 쪽 회전을 더한다(실험으로 확인)
        page.show_pdf_page(box * page.derotation_matrix, stamp, 0, rotate=page.rotation + opts["angle"])


def add_watermark(
    src: Path,
    opts: dict,
    out_dir: Path | None = None,
    progress: Progress | None = None,
    cancel: threading.Event | None = None,
) -> Path:
    """워터마크를 넣은 사본을 '원본이름_워터마크.pdf'로 저장한다.

    opts: kind(KINDS), text, image(경로), size(pt), color(COLORS 키), opacity(%), angle(도),
    layout(LAYOUTS), scale(이미지 너비, 쪽 너비의 %), pages(범위, 비면 전체).
    """
    with make_stamp(opts) as stamp, open_doc(src) as doc:
        pages = target_pages(doc.page_count, opts.get("pages", ""))
        for nth, index in enumerate(pages):
            check_cancel(cancel)
            place_stamp(doc[index], stamp, opts)
            if progress:
                progress(nth + 1, len(pages))
        out = output_path(src, "워터마크", out_dir)
        try:
            doc.save(out, garbage=3, deflate=True)
        except PermissionError:
            raise FileLockedError() from None
    return out
