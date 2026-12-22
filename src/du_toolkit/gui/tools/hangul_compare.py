"""'문서 비교(신구대조표)' 도구 패널."""

from __future__ import annotations

from PySide6.QtWidgets import QLabel, QVBoxLayout

from du_toolkit.core.hangul import COMPARE_EXTENSIONS, compare_documents
from du_toolkit.gui.tools import OptionsPanel, Tool


class HangulComparePanel(OptionsPanel):
    """옵션 없음, 안내만."""

    def __init__(self) -> None:
        super().__init__()
        box = QVBoxLayout(self)
        box.setContentsMargins(0, 0, 0, 0)
        note = QLabel("문서 2개를 넣으세요. 목록 위가 옛 문서, 아래가 새 문서입니다(HWP↔HWPX↔Word↔PDF 처럼 형식이 달라도 됨).\n"
                      "문단·표 단위로 추가·삭제·변경을 찾아 신구대조표(.md)를 만듭니다. 표는 바뀐 칸만 '2행 3열: 옛 → 새'로 적습니다.")
        note.setWordWrap(True)
        box.addWidget(note)


def _run(paths, out_dir, options, progress, cancel):
    out, s = compare_documents(paths, out_dir, progress, cancel)
    n = s.get("added", 0) + s.get("removed", 0) + s.get("modified", 0)
    return f"{out}  ({f'바뀐 곳 {n}군데' if n else '차이 없음'})"


TOOL = Tool(name="문서 비교(신구대조표)", category="검사·비교", extensions=COMPARE_EXTENSIONS, run=_run,
            make_panel=HangulComparePanel, per_file=False, order=20, group="한글")
