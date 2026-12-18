"""'암호 해제' 도구 패널."""

from __future__ import annotations

from typing import Any

from PySide6.QtWidgets import QCheckBox, QHBoxLayout, QLabel, QLineEdit

from du_toolkit.core.unlock import unlock_pdf
from du_toolkit.gui.tools import OptionsPanel, Tool


class UnlockPanel(OptionsPanel):
    """비밀번호 입력. 비밀번호는 어디에도 저장하지 않는다."""

    def __init__(self) -> None:
        super().__init__()
        self.password = QLineEdit()
        self.password.setEchoMode(QLineEdit.EchoMode.Password)
        self.password.setPlaceholderText("목록의 모든 파일에 같은 비밀번호를 씁니다 (권한 암호만 걸린 파일은 비워도 됨)")
        self.show_pw = QCheckBox("보기")
        self.show_pw.toggled.connect(
            lambda on: self.password.setEchoMode(QLineEdit.EchoMode.Normal if on else QLineEdit.EchoMode.Password)
        )
        row = QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)
        row.addWidget(QLabel("비밀번호:"))
        row.addWidget(self.password, 1)
        row.addWidget(self.show_pw)

    def options(self) -> dict[str, Any]:
        return {"password": self.password.text()}


def _run(path, out_dir, options, progress, cancel):
    return unlock_pdf(path, options["password"], out_dir, progress, cancel)


TOOL = Tool(name="암호 해제", category="보안", extensions=(".pdf",), run=_run, make_panel=UnlockPanel, order=10, batch=False)
