"""'분할' 도구 패널."""

from __future__ import annotations

from typing import Any

from PySide6.QtWidgets import QButtonGroup, QHBoxLayout, QLineEdit, QRadioButton, QSpinBox

from pdf_toolkit.core.split import split_pdf
from pdf_toolkit.gui.tools import OptionsPanel, Tool


class SplitPanel(OptionsPanel):
    """나누는 방식: 범위 지정 / N쪽마다 / 한 쪽씩."""

    def __init__(self) -> None:
        super().__init__()
        self.by_range = QRadioButton("범위 지정")
        self.by_every = QRadioButton("N쪽마다")
        self.by_single = QRadioButton("한 쪽씩")
        self.by_range.setChecked(True)
        group = QButtonGroup(self)
        for b in (self.by_range, self.by_every, self.by_single):
            group.addButton(b)
        self.ranges = QLineEdit()
        self.ranges.setPlaceholderText("예: 1-3,5,8-  (쉼표마다 파일 하나, 8-는 끝까지)")
        self.every = QSpinBox()
        self.every.setRange(1, 9999)
        self.every.setValue(2)
        self.every.setSuffix("쪽마다")
        row = QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)
        row.addWidget(self.by_range)
        row.addWidget(self.ranges, 1)
        row.addWidget(self.by_every)
        row.addWidget(self.every)
        row.addWidget(self.by_single)
        self.by_range.toggled.connect(self.ranges.setEnabled)
        self.by_every.toggled.connect(self.every.setEnabled)
        self.every.setEnabled(False)

    def options(self) -> dict[str, Any]:
        if self.by_range.isChecked():
            return {"mode": "range", "value": self.ranges.text()}
        if self.by_every.isChecked():
            return {"mode": "every", "value": str(self.every.value())}
        return {"mode": "single", "value": ""}


def _run(path, out_dir, options, progress, cancel):
    return split_pdf(path, options["mode"], options["value"], out_dir, progress, cancel)


TOOL = Tool(name="분할", category="합치기·나누기", extensions=(".pdf",), run=_run, make_panel=SplitPanel, order=30)
