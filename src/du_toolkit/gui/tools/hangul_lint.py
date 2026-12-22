"""'공문서 표기 검사' 도구 패널."""

from __future__ import annotations

from typing import Any

from PySide6.QtWidgets import QCheckBox, QHBoxLayout, QLabel, QVBoxLayout

from du_toolkit.core.hangul import LINT_EXTENSIONS, lint_document
from du_toolkit.gui.main_window import settings
from du_toolkit.gui.tools import OptionsPanel, Tool

EXTRA = {"munche": "개조식 문체", "slop": "AI 문체(윤문)", "logic": "보고서 구성", "budget": "예산 검산"}


class LintPanel(OptionsPanel):
    """함께 할 검사. 마지막 값을 기억한다."""

    def __init__(self) -> None:
        super().__init__()
        box = QVBoxLayout(self)
        box.setContentsMargins(0, 0, 0, 0)
        row = QHBoxLayout()
        row.addWidget(QLabel("함께 검사:"))
        self.checks: dict[str, QCheckBox] = {}
        for key, label in EXTRA.items():
            cb = QCheckBox(label)
            cb.setChecked(settings().value(f"lint/{key}", key in ("munche", "slop"), bool))
            self.checks[key] = cb
            row.addWidget(cb)
        row.addStretch(1)
        box.addLayout(row)
        note = QLabel("행정업무운영 편람 표기법(날짜·시간·금액·붙임 등)으로 검사해 줄·찾은 글·고치는 법을 표(.md)로 만듭니다. "
                      "결재 올리기 전 점검용이며 문서는 고치지 않습니다.")
        note.setWordWrap(True)
        box.addWidget(note)

    def options(self) -> dict[str, Any]:
        opts = {k: cb.isChecked() for k, cb in self.checks.items()}
        for k, v in opts.items():
            settings().setValue(f"lint/{k}", v)
        return opts


def _run(path, out_dir, options, progress, cancel):
    out, errors, warnings = lint_document(path, out_dir, progress, cancel, **options)
    return f"{out}  ({f'오류 {errors}건 · 확인 {warnings}건' if errors or warnings else '지적 없음'})"


TOOL = Tool(name="공문서 표기 검사", category="검사·비교", extensions=LINT_EXTENSIONS, run=_run,
            make_panel=LintPanel, order=22, group="한글")
