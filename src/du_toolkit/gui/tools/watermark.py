"""'워터마크' 도구 패널."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pymupdf
from PySide6.QtWidgets import (
    QButtonGroup,
    QComboBox,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QLineEdit,
    QPushButton,
    QRadioButton,
)

from du_toolkit.core.page_numbers import target_pages
from du_toolkit.core.watermark import COLORS, LAYOUTS, add_watermark, make_stamp, place_stamp
from du_toolkit.gui.main_window import settings
from du_toolkit.gui.preview import PagePreview
from du_toolkit.gui.tools import OptionsPanel, Tool
from du_toolkit.gui.tools.page_numbers import _spin

KEY = "watermark/"
IMAGE_FILTER = "이미지 (*.png *.jpg *.jpeg *.bmp *.tif *.tiff)"


class WatermarkPanel(OptionsPanel):
    """텍스트/이미지, 크기·색·투명도·각도·배치·쪽 범위. 범위 말고는 마지막 값을 기억한다. 옆에 미리보기."""

    def __init__(self) -> None:
        super().__init__()
        s = settings()
        self.is_text = QRadioButton("텍스트")
        self.is_image = QRadioButton("이미지")
        (self.is_image if s.value(KEY + "kind", "텍스트") == "이미지" else self.is_text).setChecked(True)
        group = QButtonGroup(self)
        group.addButton(self.is_text)
        group.addButton(self.is_image)
        kind_row = QHBoxLayout()
        kind_row.addWidget(self.is_text)
        kind_row.addWidget(self.is_image)
        kind_row.addStretch(1)

        self.text = QLineEdit(str(s.value(KEY + "text", "대외비")))
        self.size = _spin(8, 300, int(s.value(KEY + "size", 60)), " pt")
        self.color = QComboBox()
        self.color.addItems(COLORS)
        self.color.setCurrentText(str(s.value(KEY + "color", "회색")))
        self.image = QLineEdit(str(s.value(KEY + "image", "")))
        self.image.setPlaceholderText("PNG(투명 배경)를 권장")
        browse = QPushButton("찾아보기…")
        browse.clicked.connect(self._browse)
        image_row = QHBoxLayout()
        image_row.addWidget(self.image, 1)
        image_row.addWidget(browse)
        self.scale = _spin(5, 100, int(s.value(KEY + "scale", 50)), " % (쪽 너비 대비)")
        self.opacity = _spin(5, 100, int(s.value(KEY + "opacity", 30)), " %")
        self.angle = _spin(-180, 180, int(s.value(KEY + "angle", 45)), "°")
        self.layout_box = QComboBox()
        self.layout_box.addItems(LAYOUTS)
        self.layout_box.setCurrentText(str(s.value(KEY + "layout", "가운데")))
        self.pages = QLineEdit()
        self.pages.setPlaceholderText("비우면 전체. 예: 1-3,5")

        form = QFormLayout()
        form.addRow("종류:", kind_row)
        form.addRow("글자:", self.text)
        form.addRow("글자 크기:", self.size)
        form.addRow("색:", self.color)
        form.addRow("이미지:", image_row)
        form.addRow("이미지 크기:", self.scale)
        form.addRow("진하기:", self.opacity)
        form.addRow("각도:", self.angle)
        form.addRow("배치:", self.layout_box)
        form.addRow("넣을 쪽:", self.pages)
        self.text_widgets = (self.text, self.size, self.color)
        self.image_widgets = (self.image, browse, self.scale)
        self.preview = PagePreview()
        row = QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)
        row.addLayout(form, 1)
        row.addWidget(self.preview, 2)  # 남는 공간은 미리보기에

        self.is_text.toggled.connect(self._update)
        for w in (self.text, self.image, self.pages):
            w.textChanged.connect(self._update)
        for w in (self.color, self.layout_box):
            w.currentTextChanged.connect(self._update)
        for w in (self.size, self.scale, self.opacity, self.angle):
            w.valueChanged.connect(self._update)
        self._update()

    def _browse(self) -> None:
        f, _ = QFileDialog.getOpenFileName(self, "워터마크 이미지 고르기", self.image.text(), IMAGE_FILTER)
        if f:
            self.image.setText(f)

    def _opts(self) -> dict[str, Any]:
        return {
            "kind": "텍스트" if self.is_text.isChecked() else "이미지",
            "text": self.text.text(),
            "image": self.image.text(),
            "size": self.size.value(),
            "color": self.color.currentText(),
            "opacity": self.opacity.value(),
            "angle": self.angle.value(),
            "layout": self.layout_box.currentText(),
            "scale": self.scale.value(),
            "pages": self.pages.text(),
        }

    def _update(self) -> None:
        text = self.is_text.isChecked()
        for w in self.text_widgets:
            w.setEnabled(text)
        for w in self.image_widgets:
            w.setEnabled(not text)
        opts = self._opts()

        def draw(doc: pymupdf.Document) -> int:
            first = target_pages(doc.page_count, opts["pages"])[0]
            with make_stamp(opts) as stamp:
                place_stamp(doc[first], stamp, opts)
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
    return add_watermark(path, options, out_dir, progress, cancel)


TOOL = Tool(name="워터마크", category="편집", extensions=(".pdf",), run=_run, make_panel=WatermarkPanel, order=75)
