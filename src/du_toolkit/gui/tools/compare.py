"""'PDF 비교' 도구 패널."""

from __future__ import annotations

from PySide6.QtWidgets import QLabel, QVBoxLayout

from du_toolkit.core.compare import compare_pdfs
from du_toolkit.gui.tools import OptionsPanel, Tool


class ComparePanel(OptionsPanel):
    """옵션 없음, 안내만."""

    def __init__(self) -> None:
        super().__init__()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        note = QLabel(
            "PDF 2개를 넣으세요. 목록 위가 옛 판, 아래가 새 판입니다('위로'·'아래로'로 순서 바꾸기).\n"
            "결과는 쪽마다 옛 판(왼쪽, 빠진 글자 빨강)과 새 판(오른쪽, 새 글자 초록)을 나란히 놓은 PDF입니다. "
            "글자 있는 PDF만 비교할 수 있고, 그림·서식 차이는 보지 않습니다."
        )
        note.setWordWrap(True)
        layout.addWidget(note)


def _run(paths, out_dir, options, progress, cancel):
    out, n = compare_pdfs(paths, out_dir, progress, cancel)
    return f"{out}  ({f'바뀐 곳 {n}군데' if n else '글자 차이 없음'})"


TOOL = Tool(
    name="PDF 비교", category="합치기·나누기", extensions=(".pdf",), run=_run, make_panel=ComparePanel,
    per_file=False, order=25,
)
