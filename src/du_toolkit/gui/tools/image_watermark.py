"""'이미지 워터마크' 도구 패널."""

from __future__ import annotations

from pathlib import Path
from typing import Any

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

from du_toolkit.core.image_common import IMAGE_IN
from du_toolkit.core.image_watermark import COLORS, POSITIONS, apply_watermark, watermark_image
from du_toolkit.gui.image_preview import ImagePreview
from du_toolkit.gui.main_window import settings
from du_toolkit.gui.tools import OptionsPanel, Tool
from du_toolkit.gui.tools.image_resize import _spin

KEY = "image_watermark/"
LOGO_FILTER = "이미지 (" + " ".join("*" + e for e in IMAGE_IN) + ")"


class ImageWatermarkPanel(OptionsPanel):
    """글자/로고, 크기·색·진하기·각도·위치. 마지막 값을 기억한다. 옆에 미리보기."""

    def __init__(self) -> None:
        super().__init__()
        s = settings()
        self.is_text = QRadioButton("글자")
        self.is_image = QRadioButton("로고 이미지")
        (self.is_image if s.value(KEY + "kind", "텍스트") == "이미지" else self.is_text).setChecked(True)
        group = QButtonGroup(self)
        group.addButton(self.is_text)
        group.addButton(self.is_image)
        kind_row = QHBoxLayout()
        kind_row.addWidget(self.is_text)
        kind_row.addWidget(self.is_image)
        kind_row.addStretch(1)
        self.text = QLineEdit(str(s.value(KEY + "text", "© 회사 이름")))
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
        self.size = _spin(3, 100, int(s.value(KEY + "size", 30)), " % (그림 너비 대비)")
        self.opacity = _spin(5, 100, int(s.value(KEY + "opacity", 40)), " %")
        self.angle = _spin(-180, 180, int(s.value(KEY + "angle", 0)), "°")
        self.position = QComboBox()
        self.position.addItems(POSITIONS)
        self.position.setCurrentText(str(s.value(KEY + "position", "오른쪽 아래")))

        form = QFormLayout()
        form.addRow("종류:", kind_row)
        form.addRow("글자:", self.text)
        form.addRow("색:", self.color)
        form.addRow("로고:", image_row)
        form.addRow("크기:", self.size)
        form.addRow("진하기:", self.opacity)
        form.addRow("각도:", self.angle)
        form.addRow("위치:", self.position)
        self.text_widgets = (self.text, self.color)
        self.image_widgets = (self.image, browse)
        self.preview = ImagePreview()
        row = QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)
        row.addLayout(form, 1)
        row.addWidget(self.preview, 2)  # 남는 공간은 미리보기에

        self.is_text.toggled.connect(self._update)
        for w in (self.text, self.image):
            w.textChanged.connect(self._update)
        for w in (self.color, self.position):
            w.currentTextChanged.connect(self._update)
        for w in (self.size, self.opacity, self.angle):
            w.valueChanged.connect(self._update)
        self._update()

    def _browse(self) -> None:
        f, _ = QFileDialog.getOpenFileName(self, "로고 이미지 고르기", self.image.text(), LOGO_FILTER)
        if f:
            self.image.setText(f)

    def _opts(self) -> dict[str, Any]:
        return {
            "kind": "텍스트" if self.is_text.isChecked() else "이미지",
            "text": self.text.text(),
            "image": self.image.text(),
            "color": self.color.currentText(),
            "size": self.size.value(),
            "opacity": self.opacity.value(),
            "angle": self.angle.value(),
            "position": self.position.currentText(),
        }

    def _update(self) -> None:
        text = self.is_text.isChecked()
        for w in self.text_widgets:
            w.setEnabled(text)
        for w in self.image_widgets:
            w.setEnabled(not text)
        opts = self._opts()
        self.preview.set_draw(lambda im, _s: apply_watermark(im, opts))

    def set_files(self, files: list[Path]) -> None:
        self.preview.set_source(files[0] if files else None)

    def options(self) -> dict[str, Any]:
        opts = self._opts()
        for key, value in opts.items():
            settings().setValue(KEY + key, value)
        return opts


def _run(path, out_dir, options, progress, cancel):
    return watermark_image(path, options, out_dir, progress, cancel)


TOOL = Tool(name="이미지 워터마크", category="편집", extensions=IMAGE_IN, run=_run,
            make_panel=ImageWatermarkPanel, order=60, group="이미지")
