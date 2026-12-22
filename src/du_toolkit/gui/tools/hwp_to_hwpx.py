"""'HWP → HWPX' 도구 패널."""

from __future__ import annotations

from PySide6.QtWidgets import QLabel, QVBoxLayout

from du_toolkit.core.hangul import HWP_EXTENSIONS, hwp_to_hwpx
from du_toolkit.gui.tools import OptionsPanel, Tool


class HwpToHwpxPanel(OptionsPanel):
    """옵션 없음, 안내만."""

    def __init__(self) -> None:
        super().__init__()
        box = QVBoxLayout(self)
        box.setContentsMargins(0, 0, 0, 0)
        note = QLabel("옛 한글 문서(.hwp)를 새 형식(.hwpx)으로 바꿉니다. 한글 프로그램 없이 글꼴·문단·표·그림·머리말을 그대로 옮깁니다"
                      "(한글 97 이전 3.x 문서는 글과 표만). 암호 걸린 문서는 한글에서 암호를 푼 뒤 하세요.")
        note.setWordWrap(True)
        box.addWidget(note)


def _run(path, out_dir, options, progress, cancel):
    return hwp_to_hwpx(path, out_dir, progress, cancel)


TOOL = Tool(name="HWP → HWPX", category="만들기·바꾸기", extensions=HWP_EXTENSIONS, run=_run,
            make_panel=HwpToHwpxPanel, order=11, group="한글")
