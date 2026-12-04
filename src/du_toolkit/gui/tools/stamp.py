"""'서명·도장' 도구 패널."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pymupdf
from PySide6.QtWidgets import QComboBox, QFileDialog, QFormLayout, QHBoxLayout, QLineEdit, QPushButton

from du_toolkit.core.stamp import POSITIONS, WHICH, add_stamp, place_image, stamp_pages
from du_toolkit.core.watermark import make_stamp
from du_toolkit.gui.main_window import settings
from du_toolkit.gui.preview import PagePreview
from du_toolkit.gui.tools import OptionsPanel, Tool
from du_toolkit.gui.tools.page_numbers import _spin
from du_toolkit.gui.tools.watermark import IMAGE_FILTER

KEY = "stamp/"


class StampPanel(OptionsPanel):
    """이미지·위치·너비·여백·넣을 쪽. 범위 말고는 마지막 값을 기억한다. 옆에 넣을 첫 쪽 미리보기."""

    def __init__(self) -> None:
        super().__init__()
        s = settings()
        self.image = QLineEdit(str(s.value(KEY + "image", "")))
        self.image.setPlaceholderText("배경이 투명한 PNG를 권장")
        browse = QPushButton("찾아보기…")
        browse.clicked.connect(self._browse)
        image_row = QHBoxLayout()
        image_row.addWidget(self.image, 1)
        image_row.addWidget(browse)
        self.position = QComboBox()
        self.position.addItems(POSITIONS)
        self.position.setCurrentText(str(s.value(KEY + "position", POSITIONS[0])))
        self.width = _spin(5, 300, int(s.value(KEY + "width", 30)), " mm")
        self.margin = _spin(0, 200, int(s.value(KEY + "margin", 15)), " mm")
        self.which = QComboBox()
        self.which.addItems(WHICH)
        self.which.setCurrentText(str(s.value(KEY + "which", "첫 쪽")))
        self.pages = QLineEdit()
        self.pages.setPlaceholderText("예: 1,3-")
        which_row = QHBoxLayout()
        which_row.addWidget(self.which)
        which_row.addWidget(self.pages, 1)

        form = QFormLayout()
        form.addRow("이미지:", image_row)
        form.addRow("위치:", self.position)
        form.addRow("너비:", self.width)
        form.addRow("가장자리 여백:", self.margin)
        form.addRow("넣을 쪽:", which_row)
        self.preview = PagePreview()
        row = QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)
        row.addLayout(form, 1)
        row.addWidget(self.preview, 2)  # 남는 공간은 미리보기에

        for w in (self.image, self.pages):
            w.textChanged.connect(self._update)
        for w in (self.position, self.which):
            w.currentTextChanged.connect(self._update)
        for w in (self.width, self.margin):
            w.valueChanged.connect(self._update)
        self._update()

    def _browse(self) -> None:
        f, _ = QFileDialog.getOpenFileName(self, "서명·도장 이미지 고르기", self.image.text(), IMAGE_FILTER)
        if f:
            self.image.setText(f)

    def _opts(self) -> dict[str, Any]:
        return {
            "image": self.image.text(),
            "position": self.position.currentText(),
            "width": self.width.value(),
            "margin": self.margin.value(),
            "which": self.which.currentText(),
            "pages": self.pages.text(),
        }

    def _update(self) -> None:
        self.pages.setEnabled(self.which.currentText() == "범위 지정")
        opts = self._opts()

        def draw(doc: pymupdf.Document) -> int:
            first = stamp_pages(doc.page_count, opts["which"], opts["pages"])[0]
            with make_stamp({"kind": "이미지", "image": opts["image"], "opacity": 100}) as image:
                place_image(doc[first], image, opts)
            return first

        self.preview.set_draw(draw)

    def set_files(self, files: list[Path]) -> None:
        self.preview.set_source(files[0] if files else None)

    def options(self) -> dict[str, Any]:
        opts = self._opts()
        for key, value in opts.items():
            if key != "pages":
                settings().setValue(KEY + key, value)
        return opts


def _run(path, out_dir, options, progress, cancel):
    return add_stamp(path, options, out_dir, progress, cancel)


TOOL = Tool(name="서명·도장", category="편집", extensions=(".pdf",), run=_run, make_panel=StampPanel, order=80)
