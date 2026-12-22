"""'문서 → Markdown' 도구 패널. '문서 여러 개 → Markdown 하나'도 이 패널을 쓴다."""

from __future__ import annotations

from typing import Any

from PySide6.QtWidgets import QCheckBox, QHBoxLayout, QLabel, QLineEdit, QVBoxLayout

from du_toolkit.core.markdown import MARKDOWN_EXTENSIONS, to_markdown
from du_toolkit.gui.main_window import settings
from du_toolkit.gui.tools import OptionsPanel, Tool


class MarkdownPanel(OptionsPanel):
    """쪽 범위·OCR 먼저(합치기는 결과 이름도). 마지막 값을 기억한다."""

    combine = False

    def __init__(self) -> None:
        super().__init__()
        box = QVBoxLayout(self)
        box.setContentsMargins(0, 0, 0, 0)
        box.addWidget(QLabel("한글(HWP·HWPX)·PDF·Word·Excel·PowerPoint·HTML·CSV 를 AI 가 읽기 좋은 Markdown(.md)으로 바꿉니다. "
                             "인터넷에 접속하지 않습니다. 끝나면 '결과 복사'로 AI 채팅에 바로 붙일 수 있습니다."))
        row = QHBoxLayout()
        row.addWidget(QLabel("쪽 범위:"))
        self.pages = QLineEdit(settings().value("markdown/pages", "", str))
        self.pages.setPlaceholderText("비우면 전부. 예: 1-3,5,8-  (PDF·한글·Word 만)")
        row.addWidget(self.pages, 1)
        box.addLayout(row)
        self.ocr = QCheckBox("글자 없는 PDF 쪽은 OCR 로 먼저 글자 넣기(스캔본, 느림)")
        self.ocr.setChecked(settings().value("markdown/ocr", True, bool))
        box.addWidget(self.ocr)
        if self.combine:
            row = QHBoxLayout()
            row.addWidget(QLabel("결과 파일 이름:"))
            self.name = QLineEdit(settings().value("markdown/name", "합친문서", str))
            row.addWidget(self.name, 1)
            box.addLayout(row)

    def options(self) -> dict[str, Any]:
        settings().setValue("markdown/pages", self.pages.text())
        settings().setValue("markdown/ocr", self.ocr.isChecked())
        opts = {"pages": self.pages.text(), "auto_ocr": self.ocr.isChecked()}
        if self.combine:
            settings().setValue("markdown/name", self.name.text())
            opts["name"] = self.name.text()
        return opts


def _run(path, out_dir, options, progress, cancel):
    return to_markdown(path, out_dir, progress, cancel, options.get("pages", ""), options.get("auto_ocr", True))


TOOL = Tool(name="문서 → Markdown", category="변환", extensions=MARKDOWN_EXTENSIONS, run=_run, make_panel=MarkdownPanel, order=55)
