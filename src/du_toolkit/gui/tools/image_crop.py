"""'이미지 자르기' 도구 패널: 여백 숫자, 가운데 비율, 미리보기에서 끌어 그리기."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw
from PySide6.QtWidgets import QButtonGroup, QComboBox, QFormLayout, QHBoxLayout, QLabel, QRadioButton, QVBoxLayout

from du_toolkit.core.image_common import IMAGE_IN
from du_toolkit.core.image_transform import RATIOS, crop_box, crop_image
from du_toolkit.gui.image_preview import ImagePreview
from du_toolkit.gui.main_window import settings
from du_toolkit.gui.tools import OptionsPanel, Tool
from du_toolkit.gui.tools.image_resize import _spin

KEY = "image_crop/"
SIDES = {"top": "위", "bottom": "아래", "left": "왼쪽", "right": "오른쪽"}


def mark_crop(im: Image.Image, scale: float, opts: dict) -> Image.Image:
    """미리보기용: 잘려 나갈 부분을 어둡게, 남길 영역을 빨간 선으로."""
    full = (round(im.width / scale), round(im.height / scale))
    box = [round(v * scale) for v in crop_box(full, opts)]
    shade = Image.new("RGBA", im.size, (40, 40, 40, 150))
    shade.paste((0, 0, 0, 0), tuple(box))
    out = Image.alpha_composite(im.convert("RGBA"), shade)
    ImageDraw.Draw(out).rectangle((box[0], box[1], box[2] - 1, box[3] - 1), outline=(230, 0, 0, 255), width=2)
    return out


class ImageCropPanel(OptionsPanel):
    """세 방식 중 하나. 여백·비율은 기억한다."""

    def __init__(self) -> None:
        super().__init__()
        s = settings()
        self.by_margin = QRadioButton("여백 잘라내기")
        self.by_ratio = QRadioButton("가운데 비율")
        self.by_box = QRadioButton("직접 그리기")
        group = QButtonGroup(self)
        for b in (self.by_margin, self.by_ratio, self.by_box):
            group.addButton(b)
            b.toggled.connect(self._update)
        self.margins = {k: _spin(0, 30000, int(s.value(KEY + k, 0)), " px") for k in SIDES}
        for sp in self.margins.values():
            sp.valueChanged.connect(lambda _v: (self.by_margin.setChecked(True), self._update()))
        self.ratio = QComboBox()
        self.ratio.addItems(list(RATIOS))
        self.ratio.setCurrentText(str(s.value(KEY + "ratio", "1:1")))
        self.ratio.currentTextChanged.connect(lambda _t: (self.by_ratio.setChecked(True), self._update()))
        self.box: tuple[float, float, float, float] = (0.1, 0.1, 0.9, 0.9)

        form = QFormLayout()
        form.addRow(self.by_margin)
        for k, label in SIDES.items():
            form.addRow(f"    {label}:", self.margins[k])
        form.addRow(self.by_ratio, self.ratio)
        form.addRow(self.by_box)
        note = QLabel("오른쪽 미리보기에서 끌어 상자를 그리면 '직접 그리기'가 됩니다.\n"
                      "여러 장이면 같은 비율 자리로 자릅니다.")
        note.setWordWrap(True)
        left = QVBoxLayout()
        left.addLayout(form)
        left.addWidget(note)
        left.addStretch(1)
        self.preview = ImagePreview()
        self.preview.boxed.connect(self._on_boxed)
        row = QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)
        row.addLayout(left, 1)
        row.addWidget(self.preview, 2)  # 남는 공간은 미리보기에
        (self.by_ratio if s.value(KEY + "mode", "margin") == "ratio" else self.by_margin).setChecked(True)

    def _on_boxed(self, box: tuple) -> None:
        self.box = box
        self.by_box.setChecked(True)
        self._update()

    def _opts(self) -> dict[str, Any]:
        mode = "box" if self.by_box.isChecked() else "ratio" if self.by_ratio.isChecked() else "margin"
        o: dict[str, Any] = {k: sp.value() for k, sp in self.margins.items()}
        o.update(mode=mode, ratio=self.ratio.currentText(), box=self.box)
        return o

    def _update(self) -> None:
        opts = self._opts()
        self.preview.set_draw(lambda im, scale: mark_crop(im, scale, opts))

    def set_files(self, files: list[Path]) -> None:
        self.preview.set_source(files[0] if files else None)

    def options(self) -> dict[str, Any]:
        o = self._opts()
        s = settings()
        for k in SIDES:
            s.setValue(KEY + k, o[k])
        s.setValue(KEY + "ratio", o["ratio"])
        s.setValue(KEY + "mode", o["mode"] if o["mode"] != "box" else "margin")  # 끌어 그린 상자는 그림마다 달라 기억 안 함
        return o


def _run(path, out_dir, options, progress, cancel):
    return crop_image(path, options, out_dir, progress, cancel)


TOOL = Tool(name="이미지 자르기", category="편집", extensions=IMAGE_IN, run=_run,
            make_panel=ImageCropPanel, order=40, group="이미지")
