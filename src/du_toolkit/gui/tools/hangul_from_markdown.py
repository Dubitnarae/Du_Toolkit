"""'Markdown → 한글 문서' 도구 패널."""

from __future__ import annotations

from typing import Any

from PySide6.QtWidgets import QComboBox, QFormLayout, QLabel, QLineEdit

from du_toolkit.core.hangul import FONTS, MD_EXTENSIONS, PRESETS, markdown_to_hwpx
from du_toolkit.gui.main_window import settings
from du_toolkit.gui.tools import OptionsPanel, Tool


class FromMarkdownPanel(OptionsPanel):
    """서식·글꼴·결재란·기관명. 마지막 값을 기억한다."""

    def __init__(self) -> None:
        super().__init__()
        form = QFormLayout(self)
        form.setContentsMargins(0, 0, 0, 0)
        self.preset = QComboBox()
        self.preset.addItems(list(PRESETS))
        self.preset.setCurrentText(settings().value("hwpx/preset", "보고서", str))
        self.font = QComboBox()
        self.font.addItems(list(FONTS))
        self.font.setCurrentText(settings().value("hwpx/font", "맑은 고딕", str))
        self.approval = QLineEdit(settings().value("hwpx/approval", "", str))
        self.approval.setPlaceholderText("비우면 없음. 예: 담당,팀장,대표")
        self.org = QLineEdit(settings().value("hwpx/org", "", str))
        self.org.setPlaceholderText("표지에 넣을 기관·부서 이름(표지 있는 서식만)")
        form.addRow("서식:", self.preset)
        form.addRow("본문 글꼴:", self.font)
        form.addRow("결재란:", self.approval)
        form.addRow("기관명:", self.org)
        note = QLabel("AI 가 쓴 Markdown(.md)이나 TXT 를 공문서 서식의 한글 문서(.hwpx)로 만듭니다. "
                      "# 제목, ## 장, - 항목, | 표 | 를 서식에 맞춰 바꿉니다. 한글 프로그램은 필요 없습니다.")
        note.setWordWrap(True)
        form.addRow(note)

    def options(self) -> dict[str, Any]:
        opts = {"preset": self.preset.currentText(), "font": self.font.currentText(),
                "approval": self.approval.text(), "org": self.org.text()}
        for k, v in opts.items():
            settings().setValue(f"hwpx/{k}", v)
        return opts


def _run(path, out_dir, options, progress, cancel):
    out, n = markdown_to_hwpx(path, out_dir, progress, cancel, **options)
    return f"{out}  (표기 지적 {n}건 — '공문서 표기 검사'로 확인)" if n else str(out)


TOOL = Tool(name="Markdown → 한글 문서", category="만들기·바꾸기", extensions=MD_EXTENSIONS, run=_run,
            make_panel=FromMarkdownPanel, order=10, group="한글")
