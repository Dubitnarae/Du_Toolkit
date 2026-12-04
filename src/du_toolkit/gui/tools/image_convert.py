"""'형식 변환' 도구 패널."""

from __future__ import annotations

from typing import Any

from PySide6.QtWidgets import QComboBox, QHBoxLayout, QLabel

from du_toolkit.core.image_common import FORMATS, IMAGE_IN
from du_toolkit.core.image_resize import convert_image
from du_toolkit.gui.main_window import settings
from du_toolkit.gui.tools import OptionsPanel, Tool


class ConvertPanel(OptionsPanel):
    """바꿀 형식 하나. 마지막 선택을 기억한다."""

    def __init__(self) -> None:
        super().__init__()
        self.fmt = QComboBox()
        self.fmt.addItems(list(FORMATS))
        self.fmt.setCurrentText(str(settings().value("convert/format", "JPG")))
        row = QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)
        row.addWidget(QLabel("바꿀 형식:"))
        row.addWidget(self.fmt)
        row.addWidget(QLabel("HEIC도 열 수 있습니다. 투명한 부분은 JPG·BMP에서 흰 배경이 됩니다."))
        row.addStretch(1)

    def options(self) -> dict[str, Any]:
        settings().setValue("convert/format", self.fmt.currentText())
        return {"format": self.fmt.currentText()}


def _run(path, out_dir, options, progress, cancel):
    return convert_image(path, options["format"], out_dir, progress, cancel)


TOOL = Tool(name="형식 변환", category="기본", extensions=IMAGE_IN, run=_run,
            make_panel=ConvertPanel, order=30, group="이미지")
