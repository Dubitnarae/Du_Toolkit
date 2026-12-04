"""'자르기' 도구 패널."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pymupdf
from PySide6.QtWidgets import QFormLayout, QHBoxLayout, QLabel, QLineEdit, QVBoxLayout

from du_toolkit.core.crop import crop_pdf, keep_rect
from du_toolkit.core.page_numbers import target_pages
from du_toolkit.gui.main_window import settings
from du_toolkit.gui.preview import PagePreview
from du_toolkit.gui.tools import OptionsPanel, Tool
from du_toolkit.gui.tools.page_numbers import _spin

KEY = "crop/"
SIDES = {"top": "위", "bottom": "아래", "left": "왼쪽", "right": "오른쪽"}


def mark_cut(page: pymupdf.Page, opts: dict) -> None:
    """미리보기용: 잘려 나갈 부분을 회색으로 덮고 자를 선을 빨갛게 그린다(메모리에서만)."""
    keep = keep_rect(page, opts)
    r = page.rect
    shape = page.new_shape()
    for strip in (
        pymupdf.Rect(0, 0, r.width, keep.y0),
        pymupdf.Rect(0, keep.y1, r.width, r.height),
        pymupdf.Rect(0, keep.y0, keep.x0, keep.y1),
        pymupdf.Rect(keep.x1, keep.y0, r.width, keep.y1),
    ):
        if not strip.is_empty:
            shape.draw_rect(strip * page.derotation_matrix)  # 그리기는 회전 전 좌표
    shape.finish(color=None, fill=(0.3, 0.3, 0.3), fill_opacity=0.45)
    shape.draw_rect(keep * page.derotation_matrix)
    shape.finish(color=(0.9, 0, 0), width=1.5)
    shape.commit()


class CropPanel(OptionsPanel):
    """네 여백(mm)과 쪽 범위. 여백은 기억한다. 옆에 잘릴 부분 미리보기."""

    def __init__(self) -> None:
        super().__init__()
        s = settings()
        self.margins = {k: _spin(0, 1000, int(s.value(KEY + k, 10)), " mm") for k in SIDES}
        self.pages = QLineEdit()
        self.pages.setPlaceholderText("비우면 전체. 예: 1-3,5")
        form = QFormLayout()
        for k, label in SIDES.items():
            form.addRow(f"{label}:", self.margins[k])
        form.addRow("자를 쪽:", self.pages)
        note = QLabel("잘린 부분은 안 보이게 될 뿐 파일 안에 남습니다. 내용을 지우려면 '가리기'를 쓰세요.")
        note.setWordWrap(True)
        left = QVBoxLayout()
        left.addLayout(form)
        left.addWidget(note)
        left.addStretch(1)
        self.preview = PagePreview()
        row = QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)
        row.addLayout(left, 1)
        row.addWidget(self.preview, 2)  # 남는 공간은 미리보기에
        for w in self.margins.values():
            w.valueChanged.connect(self._update)
        self.pages.textChanged.connect(self._update)
        self._update()

    def _opts(self) -> dict[str, Any]:
        return {**{k: w.value() for k, w in self.margins.items()}, "pages": self.pages.text()}

    def _update(self) -> None:
        opts = self._opts()

        def draw(doc: pymupdf.Document) -> int:
            first = target_pages(doc.page_count, opts["pages"])[0]
            mark_cut(doc[first], opts)
            return first

        self.preview.set_draw(draw)

    def set_files(self, files: list[Path]) -> None:
        self.preview.set_source(files[0] if files else None)

    def options(self) -> dict[str, Any]:
        opts = self._opts()
        for k in SIDES:
            settings().setValue(KEY + k, opts[k])
        return opts


def _run(path, out_dir, options, progress, cancel):
    return crop_pdf(path, options, out_dir, progress, cancel)


TOOL = Tool(name="자르기", category="편집", extensions=(".pdf",), run=_run, make_panel=CropPanel, order=85)
