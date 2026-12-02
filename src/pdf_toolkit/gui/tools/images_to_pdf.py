"""'이미지 → PDF' 도구 패널."""

from __future__ import annotations

from typing import Any

from PySide6.QtWidgets import QButtonGroup, QHBoxLayout, QLabel, QLineEdit, QRadioButton

from pdf_toolkit.core.images import IMAGE_EXTENSIONS, images_to_pdf
from pdf_toolkit.gui.tools import OptionsPanel, Tool


class ImagesToPdfPanel(OptionsPanel):
    """쪽 크기와 결과 파일 이름."""

    def __init__(self) -> None:
        super().__init__()
        self.original = QRadioButton("이미지 크기 그대로")
        self.a4 = QRadioButton("A4에 맞춤")
        self.original.setChecked(True)
        group = QButtonGroup(self)
        group.addButton(self.original)
        group.addButton(self.a4)
        self.name = QLineEdit()
        self.name.setPlaceholderText("비우면 '첫파일이름_PDF.pdf' — 목록 순서대로")
        row = QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)
        row.addWidget(self.original)
        row.addWidget(self.a4)
        row.addWidget(QLabel("결과 파일 이름:"))
        row.addWidget(self.name, 1)

    def options(self) -> dict[str, Any]:
        return {"page_size": "a4" if self.a4.isChecked() else "original", "name": self.name.text()}


def _run(paths, out_dir, options, progress, cancel):
    return images_to_pdf(paths, options["page_size"], options["name"], out_dir, progress, cancel)


TOOL = Tool(
    name="이미지 → PDF",
    category="변환",
    extensions=IMAGE_EXTENSIONS,
    run=_run,
    make_panel=ImagesToPdfPanel,
    per_file=False,
    order=50,
)
