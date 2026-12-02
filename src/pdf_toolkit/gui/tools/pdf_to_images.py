"""'PDF → 이미지' 도구 패널."""

from __future__ import annotations

from typing import Any

from PySide6.QtWidgets import QComboBox, QHBoxLayout, QLabel, QLineEdit

from pdf_toolkit.core.images import pdf_to_images
from pdf_toolkit.gui.main_window import settings
from pdf_toolkit.gui.tools import OptionsPanel, Tool

DPIS = (150, 200, 300)


class PdfToImagesPanel(OptionsPanel):
    """형식(PNG/JPG), 해상도, 쪽 범위. 형식과 해상도는 기억한다."""

    def __init__(self) -> None:
        super().__init__()
        s = settings()
        self.fmt = QComboBox()
        self.fmt.addItems(["PNG", "JPG"])
        self.fmt.setCurrentText(str(s.value("images/fmt", "PNG")))
        self.dpi = QComboBox()
        self.dpi.addItems([f"{d} dpi" for d in DPIS])
        saved = int(s.value("images/dpi", 150))
        self.dpi.setCurrentIndex(DPIS.index(saved) if saved in DPIS else 0)
        self.pages = QLineEdit()
        self.pages.setPlaceholderText("비우면 전체 쪽. 예: 1-3,5,8-")
        row = QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)
        row.addWidget(QLabel("형식:"))
        row.addWidget(self.fmt)
        row.addWidget(QLabel("해상도:"))
        row.addWidget(self.dpi)
        row.addWidget(QLabel("쪽:"))
        row.addWidget(self.pages, 1)

    def options(self) -> dict[str, Any]:
        dpi = DPIS[self.dpi.currentIndex()]
        s = settings()
        s.setValue("images/fmt", self.fmt.currentText())
        s.setValue("images/dpi", dpi)
        return {"fmt": self.fmt.currentText().lower(), "dpi": dpi, "pages": self.pages.text()}


def _run(path, out_dir, options, progress, cancel):
    return pdf_to_images(path, options["fmt"], options["dpi"], options["pages"], out_dir, progress, cancel)


TOOL = Tool(name="PDF → 이미지", category="변환", extensions=(".pdf",), run=_run, make_panel=PdfToImagesPanel, order=40)
