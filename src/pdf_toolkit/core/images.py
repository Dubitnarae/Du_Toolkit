"""PDF → 이미지, 이미지 → PDF."""

from __future__ import annotations

import threading
from pathlib import Path

import pymupdf

from pdf_toolkit.core.common import (
    FileLockedError,
    Progress,
    ToolkitError,
    check_cancel,
    open_doc,
    output_path,
    parse_page_ranges,
)

IMAGE_EXTENSIONS = (".png", ".jpg", ".jpeg", ".bmp", ".tif", ".tiff")
A4 = pymupdf.paper_rect("a4")
JPG_QUALITY = 90


def pdf_to_images(
    src: Path,
    fmt: str = "png",
    dpi: int = 150,
    pages: str = "",
    out_dir: Path | None = None,
    progress: Progress | None = None,
    cancel: threading.Event | None = None,
) -> Path:
    """쪽마다 이미지로 바꿔 '원본이름_이미지' 폴더에 p001.png 형식으로 저장하고 그 폴더를 돌려준다."""
    check_cancel(cancel)
    with open_doc(src) as doc:
        if pages.strip():
            # 겹친 범위의 같은 쪽은 한 번만 (같은 이름 파일이 두 번 생기지 않게)
            numbers = list(dict.fromkeys(n for g in parse_page_ranges(pages, doc.page_count) for n in g))
        else:
            numbers = list(range(doc.page_count))
        folder = output_path(src, "이미지", out_dir, suffix="")
        folder.mkdir(parents=True)
        width = max(3, len(str(doc.page_count)))
        for i, n in enumerate(numbers):
            check_cancel(cancel)
            pix = doc[n].get_pixmap(dpi=dpi)  # 한 쪽씩 그리고 바로 버린다
            out = folder / f"p{n + 1:0{width}d}.{fmt}"
            try:
                if fmt == "jpg":
                    pix.save(out, jpg_quality=JPG_QUALITY)
                else:
                    pix.save(out)
            except PermissionError:
                raise FileLockedError() from None
            del pix
            if progress:
                progress(i + 1, len(numbers))
    return folder


def images_to_pdf(
    srcs: list[Path],
    page_size: str = "original",
    name: str = "",
    out_dir: Path | None = None,
    progress: Progress | None = None,
    cancel: threading.Event | None = None,
) -> Path:
    """이미지를 목록 순서대로 PDF 하나로 만든다. page_size='a4'면 비율을 지켜 A4(가로 이미지는 가로 A4)에 맞춘다."""
    if not srcs:
        raise ToolkitError("이미지를 넣으세요.")
    name = name.strip().removesuffix(".pdf").removesuffix(".PDF")
    if any(c in name for c in r'\/:*?"<>|'):
        raise ToolkitError(r'파일 이름에 \ / : * ? " < > | 는 쓸 수 없습니다.')
    folder = out_dir if out_dir is not None else srcs[0].parent
    out = output_path(folder / name, "", folder) if name else output_path(srcs[0], "PDF", out_dir)

    with pymupdf.open() as doc:
        for i, src in enumerate(srcs):
            check_cancel(cancel)
            try:
                with pymupdf.open(src) as img:
                    pdf_bytes = img.convert_to_pdf()  # 여러 쪽 TIFF는 쪽마다 들어간다
            except Exception:  # 형식 오류(FzErrorFormat 등)는 RuntimeError가 아니다
                raise ToolkitError(f"이미지를 열 수 없습니다: {src.name}") from None
            with pymupdf.open("pdf", pdf_bytes) as one:
                if page_size == "a4":
                    for page in one:
                        r = page.rect
                        size = pymupdf.Rect(0, 0, A4.height, A4.width) if r.width > r.height else A4
                        doc.new_page(width=size.width, height=size.height).show_pdf_page(size, one, page.number)
                else:
                    doc.insert_pdf(one)
            if progress:
                progress(i + 1, len(srcs) + 1)
        check_cancel(cancel)
        try:
            doc.save(out, garbage=3, deflate=True)
        except PermissionError:
            raise FileLockedError() from None
    if progress:
        progress(1, 1)
    return out
