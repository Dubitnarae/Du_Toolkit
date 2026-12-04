"""'크기 조절' 도구 패널."""

from __future__ import annotations

from typing import Any

from PySide6.QtWidgets import QButtonGroup, QCheckBox, QHBoxLayout, QLabel, QRadioButton, QSpinBox

from du_toolkit.core.image_common import IMAGE_IN
from du_toolkit.core.image_resize import resize_image
from du_toolkit.gui.main_window import settings
from du_toolkit.gui.tools import OptionsPanel, Tool


def _spin(lo: int, hi: int, value: int, suffix: str) -> QSpinBox:
    s = QSpinBox()
    s.setRange(lo, hi)
    s.setValue(value)
    s.setSuffix(suffix)
    return s


class ResizePanel(OptionsPanel):
    """% 또는 가로·세로 px. 마지막 값을 기억한다."""

    def __init__(self) -> None:
        super().__init__()
        st = settings()
        self.by_pct = QRadioButton("비율")
        self.by_px = QRadioButton("크기 지정")
        group = QButtonGroup(self)
        group.addButton(self.by_pct)
        group.addButton(self.by_px)
        (self.by_px if st.value("resize/mode", "%") == "px" else self.by_pct).setChecked(True)
        self.percent = _spin(1, 1000, int(st.value("resize/percent", 50)), " %")
        self.width = _spin(0, 30000, int(st.value("resize/width", 1920)), " px")
        self.height = _spin(0, 30000, int(st.value("resize/height", 0)), " px")
        self.keep = QCheckBox("비율 고정(그 안에 맞춤)")
        self.keep.setChecked(st.value("resize/keep", True, bool))
        self.width.setSpecialValueText("자동")
        self.height.setSpecialValueText("자동")
        row = QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)
        for w in (self.by_pct, self.percent, self.by_px, QLabel("가로"), self.width, QLabel("세로"), self.height, self.keep):
            row.addWidget(w)
        row.addStretch(1)

    def options(self) -> dict[str, Any]:
        o = {"mode": "px" if self.by_px.isChecked() else "%", "percent": self.percent.value(),
             "width": self.width.value(), "height": self.height.value(), "keep_ratio": self.keep.isChecked()}
        st = settings()
        for k in ("mode", "percent", "width", "height"):
            st.setValue(f"resize/{k}", o[k])
        st.setValue("resize/keep", o["keep_ratio"])
        return o


def _run(path, out_dir, options, progress, cancel):
    return resize_image(path, options, out_dir, progress, cancel)


TOOL = Tool(name="크기 조절", category="기본", extensions=IMAGE_IN, run=_run,
            make_panel=ResizePanel, order=20, group="이미지")
