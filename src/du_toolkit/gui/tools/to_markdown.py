"""'문서 → Markdown' 도구 패널."""

from __future__ import annotations

from PySide6.QtWidgets import QHBoxLayout, QLabel

from du_toolkit.core.markdown import MARKDOWN_EXTENSIONS, to_markdown
from du_toolkit.gui.tools import OptionsPanel, Tool


class MarkdownPanel(OptionsPanel):
    """옵션 없음. 무엇으로 바꾸는지만 알려 준다."""

    def __init__(self) -> None:
        super().__init__()
        row = QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)
        row.addWidget(QLabel("한글(HWP·HWPX)·PDF·Word·Excel·PowerPoint·HTML·CSV 를 AI 가 읽기 좋은 Markdown(.md)으로 바꿉니다.\n"
                             "스캔한 PDF 는 먼저 'OCR (글자 인식)' 도구로 글자를 넣으세요. 인터넷에 접속하지 않습니다."))
        row.addStretch(1)


def _run(path, out_dir, options, progress, cancel):
    return to_markdown(path, out_dir, progress, cancel)


TOOL = Tool(name="문서 → Markdown", category="변환", extensions=MARKDOWN_EXTENSIONS, run=_run, make_panel=MarkdownPanel, order=55)
