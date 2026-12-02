"""'문서 정보' 도구 패널."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from PySide6.QtWidgets import QFormLayout, QLabel, QLineEdit, QRadioButton

from pdf_toolkit.core.common import ToolkitError
from pdf_toolkit.core.metadata import DATES, FIELDS, date_text, read_metadata, write_metadata
from pdf_toolkit.gui.tools import OptionsPanel, Tool


class MetadataPanel(OptionsPanel):
    """첫 번째 PDF의 문서 정보를 보여 주고, 고친 항목만 바꾸거나 모두 지운다."""

    def __init__(self) -> None:
        super().__init__()
        self.status = QLabel("PDF를 넣으면 첫 번째 파일의 문서 정보가 나옵니다.")
        self.status.setWordWrap(True)
        self.erase = QRadioButton("문서 정보 모두 지우기 (XMP 포함)")
        self.edit = QRadioButton("고친 항목만 바꾸기 (빈 칸으로 고치면 그 항목을 지움)")
        self.erase.setChecked(True)
        self.loaded: dict[str, str] = {}
        self.source: Path | None = None
        self.error = False
        self.edits: dict[str, QLineEdit] = {}
        self.dates: dict[str, QLabel] = {}
        form = QFormLayout(self)
        form.setContentsMargins(0, 0, 0, 0)
        form.addRow(self.status)
        form.addRow(self.erase)
        form.addRow(self.edit)
        for key, label in FIELDS.items():
            self.edits[key] = QLineEdit()
            self.edits[key].setEnabled(False)
            form.addRow(f"{label}:", self.edits[key])
        for key, label in DATES.items():
            self.dates[key] = QLabel("-")
            form.addRow(f"{label}:", self.dates[key])
        self.edit.toggled.connect(lambda on: [e.setEnabled(on) for e in self.edits.values()])

    def set_files(self, files: list[Path]) -> None:
        first = files[0] if files else None
        if first is None:
            self.status.setText("PDF를 넣으면 첫 번째 파일의 문서 정보가 나옵니다.")
        elif not self.error:
            more = " — 여러 파일이면 고친 항목만 모든 파일에 같은 값으로 들어갑니다." if len(files) > 1 else ""
            self.status.setText(f"{first.name}의 문서 정보{more}")
        if first == self.source:
            return  # 첫 파일이 그대로면 고치던 칸을 지우지 않는다
        self.source, self.loaded, self.error = first, {}, False
        if first is not None:
            try:
                self.loaded = read_metadata(first)
            except ToolkitError as e:
                self.error = True
                self.status.setText(str(e))
            else:
                self.set_files(files)  # 안내 문구만 다시
        for key, e in self.edits.items():
            e.setText(self.loaded.get(key, ""))
        for key, label in self.dates.items():
            label.setText(date_text(self.loaded[key]) if key in self.loaded else "-")

    def options(self) -> dict[str, Any]:
        if self.erase.isChecked():
            return {"changes": None}
        # 읽어 온 값과 다른 칸만 넘긴다(손대지 않은 항목은 파일마다 원래 값 유지)
        return {"changes": {k: e.text() for k, e in self.edits.items() if e.text().strip() != self.loaded.get(k, "")}}


def _run(path, out_dir, options, progress, cancel):
    if options["changes"] == {}:
        raise ToolkitError("고친 항목이 없습니다. 칸을 고치거나 '모두 지우기'를 고르세요.")
    return write_metadata(path, options["changes"], out_dir, progress, cancel)


TOOL = Tool(name="문서 정보", category="보안", extensions=(".pdf",), run=_run, make_panel=MetadataPanel, order=18)
