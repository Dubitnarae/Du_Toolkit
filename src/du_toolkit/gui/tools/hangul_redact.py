"""'한글 개인정보 가리기' 도구 패널."""

from __future__ import annotations

from typing import Any

from PySide6.QtWidgets import QCheckBox, QGridLayout, QHBoxLayout, QLabel, QLineEdit, QVBoxLayout

from du_toolkit.core.hangul import DEFAULT_RULES, REDACT_EXTENSIONS, REDACT_RULES, redact_hangul
from du_toolkit.gui.main_window import settings
from du_toolkit.gui.tools import OptionsPanel, Tool


class HangulRedactPanel(OptionsPanel):
    """가릴 항목·남길 글. 마지막 값을 기억한다."""

    def __init__(self) -> None:
        super().__init__()
        box = QVBoxLayout(self)
        box.setContentsMargins(0, 0, 0, 0)
        saved = settings().value("hredact/rules", ",".join(DEFAULT_RULES), str).split(",")
        grid = QGridLayout()
        self.checks: dict[str, QCheckBox] = {}
        for i, (key, label) in enumerate(REDACT_RULES.items()):
            cb = QCheckBox(label)
            cb.setChecked(key in saved)
            self.checks[key] = cb
            grid.addWidget(cb, i // 4, i % 4)
        box.addLayout(grid)
        row = QHBoxLayout()
        row.addWidget(QLabel("가리지 않을 글:"))
        self.keep = QLineEdit(settings().value("hredact/keep", "", str))
        self.keep.setPlaceholderText("쉼표로 구분. 예: 회사 대표번호, 담당자 이름")
        row.addWidget(self.keep, 1)
        box.addLayout(row)
        note = QLabel("한글 문서(.hwp·.hwpx)의 본문·표·머리말·각주·글상자·미리보기에서 개인정보를 찾아 서식 그대로 ●로 가립니다"
                      "(전화 010-●●●●-5678 처럼 일부만). 인명·주소는 규칙으로만 찾아 빠질 수 있습니다. "
                      "그림 속 글자는 못 찾으니 결과를 꼭 눈으로 확인하세요.")
        note.setWordWrap(True)
        box.addWidget(note)

    def options(self) -> dict[str, Any]:
        rules = [k for k, cb in self.checks.items() if cb.isChecked()]
        settings().setValue("hredact/rules", ",".join(rules))
        settings().setValue("hredact/keep", self.keep.text())
        return {"rules": rules, "keep": [k for k in self.keep.text().split(",") if k.strip()]}


def _run(path, out_dir, options, progress, cancel):
    out, n, unsure = redact_hangul(path, out_dir, progress, cancel, options["rules"], options["keep"])
    note = f"{n}곳 가림" if n else "찾은 개인정보 없음"
    if unsure:
        note += f", 확인 필요 {unsure}곳"
    return f"{out}  ({note} — 결과를 꼭 확인하세요)"


TOOL = Tool(name="한글 개인정보 가리기", category="검사·비교", extensions=REDACT_EXTENSIONS, run=_run,
            make_panel=HangulRedactPanel, order=21, group="한글")
