"""'병합' 도구 패널."""

from __future__ import annotations

from typing import Any

from PySide6.QtWidgets import QHBoxLayout, QLabel, QLineEdit

from pdf_toolkit.core.merge import merge_pdfs
from pdf_toolkit.gui.tools import OptionsPanel, Tool


class MergePanel(OptionsPanel):
    """결과 파일 이름 입력."""

    def __init__(self) -> None:
        super().__init__()
        self.name = QLineEdit()
        self.name.setPlaceholderText("비우면 '첫파일이름_병합.pdf' — 목록 순서대로 합칩니다")
        row = QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)
        row.addWidget(QLabel("결과 파일 이름:"))
        row.addWidget(self.name, 1)

    def options(self) -> dict[str, Any]:
        return {"name": self.name.text()}


def _run(paths, out_dir, options, progress, cancel):
    return merge_pdfs(paths, options["name"], out_dir, progress, cancel)


TOOL = Tool(
    name="병합", category="합치기·나누기", extensions=(".pdf",), run=_run, make_panel=MergePanel, per_file=False, order=20
)
