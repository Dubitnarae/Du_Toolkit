"""'TXT·EPUB → PDF' 도구 패널."""

from __future__ import annotations

from typing import Any

from PySide6.QtWidgets import QHBoxLayout, QLabel, QSpinBox

from pdf_toolkit.core.ebook import EBOOK_EXTENSIONS, ebook_to_pdf
from pdf_toolkit.gui.main_window import settings
from pdf_toolkit.gui.tools import OptionsPanel, Tool


class EbookPanel(OptionsPanel):
    """글자 크기. 마지막 값을 기억한다."""

    def __init__(self) -> None:
        super().__init__()
        row = QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)
        row.addWidget(QLabel("글자 크기:"))
        self.size = QSpinBox()
        self.size.setRange(6, 24)
        self.size.setSuffix(" pt")
        self.size.setValue(int(settings().value("ebook/fontsize", 11)))
        row.addWidget(self.size)
        row.addWidget(QLabel("  A4 쪽에 맞춰 줄을 바꿉니다. 메모장 'ANSI' 한글 텍스트도 됩니다."))
        row.addStretch(1)

    def options(self) -> dict[str, Any]:
        settings().setValue("ebook/fontsize", self.size.value())
        return {"fontsize": self.size.value()}


def _run(path, out_dir, options, progress, cancel):
    return ebook_to_pdf(path, options["fontsize"], out_dir, progress, cancel)


TOOL = Tool(name="TXT·EPUB → PDF", category="변환", extensions=EBOOK_EXTENSIONS, run=_run, make_panel=EbookPanel, order=51)
