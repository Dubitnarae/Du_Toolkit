"""'암호 설정' 도구 패널."""

from __future__ import annotations

from typing import Any

from PySide6.QtWidgets import QCheckBox, QFormLayout, QLineEdit

from du_toolkit.core.common import ToolkitError
from du_toolkit.core.protect import protect_pdf
from du_toolkit.gui.tools import OptionsPanel, Tool


class ProtectPanel(OptionsPanel):
    """열기 암호(확인 입력 포함)와 권한 암호. 비밀번호는 어디에도 저장하지 않는다."""

    def __init__(self) -> None:
        super().__init__()
        self.open_pw = QLineEdit()
        self.confirm_pw = QLineEdit()
        self.owner_pw = QLineEdit()
        self.owner_pw.setPlaceholderText("선택: 비우면 열기 암호와 같게 (인쇄·복사 제한 없음)")
        self.show_pw = QCheckBox("보기")
        for e in (self.open_pw, self.confirm_pw, self.owner_pw):
            e.setEchoMode(QLineEdit.EchoMode.Password)
            self.show_pw.toggled.connect(
                lambda on, e=e: e.setEchoMode(QLineEdit.EchoMode.Normal if on else QLineEdit.EchoMode.Password)
            )
        form = QFormLayout(self)
        form.setContentsMargins(0, 0, 0, 0)
        form.addRow("열기 암호:", self.open_pw)
        form.addRow("열기 암호 확인:", self.confirm_pw)
        form.addRow("권한 암호:", self.owner_pw)
        form.addRow("", self.show_pw)

    def options(self) -> dict[str, Any]:
        return {"open": self.open_pw.text(), "confirm": self.confirm_pw.text(), "owner": self.owner_pw.text()}


def _run(path, out_dir, options, progress, cancel):
    if options["open"] != options["confirm"]:
        raise ToolkitError("열기 암호와 확인 입력이 다릅니다.")
    return protect_pdf(path, options["open"], options["owner"], out_dir, progress, cancel)


TOOL = Tool(name="암호 설정", category="보안", extensions=(".pdf",), run=_run, make_panel=ProtectPanel, order=15, batch=False)
