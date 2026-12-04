"""'쪽 번호' 도구 패널."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pymupdf
from PySide6.QtWidgets import QComboBox, QFormLayout, QHBoxLayout, QLineEdit, QSpinBox

from du_toolkit.core.page_numbers import FORMATS, POSITIONS, add_page_numbers, number_page, target_pages
from du_toolkit.gui.main_window import settings
from du_toolkit.gui.preview import PagePreview
from du_toolkit.gui.tools import OptionsPanel, Tool


def _spin(lo: int, hi: int, value: int, suffix: str) -> QSpinBox:
    s = QSpinBox()
    s.setRange(lo, hi)
    s.setValue(value)
    s.setSuffix(suffix)
    return s


class PageNumbersPanel(OptionsPanel):
    """위치·형식·시작 번호·크기·여백·쪽 범위. 범위 말고는 마지막 값을 기억한다. 옆에 첫 번호 쪽 미리보기."""

    def __init__(self) -> None:
        super().__init__()
        s = settings()
        self.position = QComboBox()
        self.position.addItems(POSITIONS)
        self.position.setCurrentText(str(s.value("page_numbers/position", POSITIONS[0])))
        self.format = QComboBox()
        self.format.addItems(FORMATS)
        self.format.setCurrentText(str(s.value("page_numbers/format", "1")))
        self.start = _spin(0, 99999, 1, "")
        self.size = _spin(6, 72, int(s.value("page_numbers/size", 10)), " pt")
        self.margin = _spin(0, 100, int(s.value("page_numbers/margin", 10)), " mm")
        self.pages = QLineEdit()
        self.pages.setPlaceholderText("비우면 전체. 예: 2- (표지 빼기)")
        form = QFormLayout()
        form.addRow("위치:", self.position)
        form.addRow("형식:", self.format)
        form.addRow("시작 번호:", self.start)
        form.addRow("글자 크기:", self.size)
        form.addRow("여백:", self.margin)
        form.addRow("넣을 쪽:", self.pages)
        self.preview = PagePreview()
        row = QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)
        row.addLayout(form, 1)
        row.addWidget(self.preview, 2)  # 남는 공간은 미리보기에
        for w in (self.position, self.format):
            w.currentTextChanged.connect(self._update_preview)
        for w in (self.start, self.size, self.margin):
            w.valueChanged.connect(self._update_preview)
        self.pages.textChanged.connect(self._update_preview)
        self._update_preview()

    def _opts(self) -> dict[str, Any]:
        return {
            "position": self.position.currentText(),
            "format": self.format.currentText(),
            "start": self.start.value(),
            "size": self.size.value(),
            "margin": self.margin.value(),
            "pages": self.pages.text(),
        }

    def _update_preview(self) -> None:
        opts = self._opts()

        def draw(doc: pymupdf.Document) -> int:
            pages = target_pages(doc.page_count, opts["pages"])
            number_page(doc, pages[0], 0, len(pages), opts)
            return pages[0]

        self.preview.set_draw(draw)

    def set_files(self, files: list[Path]) -> None:
        self.preview.set_source(files[0] if files else None)

    def options(self) -> dict[str, Any]:
        opts = self._opts()
        for key in ("position", "format", "size", "margin"):
            settings().setValue(f"page_numbers/{key}", opts[key])
        return opts


def _run(path, out_dir, options, progress, cancel):
    return add_page_numbers(path, options, out_dir, progress, cancel)


TOOL = Tool(name="쪽 번호", category="편집", extensions=(".pdf",), run=_run, make_panel=PageNumbersPanel, order=70)
