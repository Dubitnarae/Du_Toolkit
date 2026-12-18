"""'작업 묶음' 도구: 여러 도구를 순서대로 저장해 두고 파일마다 한 번에 돌린다(앞 단계 결과가 다음 단계 입력)."""

from __future__ import annotations

import json
import tempfile
import threading
from collections.abc import Callable
from pathlib import Path
from typing import Any

from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QListWidget,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
)

from du_toolkit.core.common import Progress, ToolkitError, check_cancel
from du_toolkit.core.ebook import EBOOK_EXTENSIONS
from du_toolkit.core.image_common import IMAGE_IN
from du_toolkit.core.office import OFFICE_EXTENSIONS
from du_toolkit.gui.main_window import settings
from du_toolkit.gui.tools import OptionsPanel, Tool, all_tools

KEY = "batch/recipes"
NAME = "작업 묶음"
Step = tuple[Tool, dict[str, Any]]


def batch_tools() -> list[Tool]:
    """묶음에 넣을 수 있는 도구(파일마다 돌고, 비밀번호·파일마다 다른 값이 없는 것)."""
    return [t for t in all_tools() if t.batch and t.per_file and t.name != NAME]


def load_recipes() -> dict[str, list[list[Any]]]:
    """저장된 묶음 {이름: [[도구 이름, 옵션], ...]}."""
    try:
        data = json.loads(str(settings().value(KEY, "{}")))
    except ValueError:
        return {}
    return data if isinstance(data, dict) else {}


def save_recipes(recipes: dict[str, list[list[Any]]]) -> None:
    """묶음 목록을 설정에 저장한다."""
    settings().setValue(KEY, json.dumps(recipes, ensure_ascii=False))


def resolve(steps: list[list[Any]], tools: list[Tool] | None = None) -> list[Step]:
    """[도구 이름, 옵션] 목록을 실제 도구로 바꾼다."""
    by_name = {t.name: t for t in (tools if tools is not None else batch_tools())}
    out = []
    for name, opts in steps:
        if name not in by_name:
            raise ToolkitError(f"묶음에 든 도구 '{name}'을(를) 이 버전에서 쓸 수 없습니다. 묶음을 고쳐 주세요.")
        out.append((by_name[name], dict(opts)))
    if not out:
        raise ToolkitError("묶음에 단계가 없습니다. '단계 추가…'로 도구를 넣어 주세요.")
    return out


def run_chain(
    steps: list[Step],
    src: Path,
    out_dir: Path | None = None,
    progress: Progress | None = None,
    cancel: threading.Event | None = None,
) -> str:
    """파일 하나를 단계마다 차례로 돌린다. 중간 파일은 임시 폴더, 마지막 결과만 저장 폴더(없으면 원본 폴더)에."""
    final_dir = out_dir if out_dir is not None else src.parent
    n = len(steps)
    with tempfile.TemporaryDirectory(prefix="Du_Toolkit_묶음_") as tmp:
        cur, result = src, ""
        for i, (tool, opts) in enumerate(steps):
            check_cancel(cancel)
            if cur.suffix.lower() not in tool.extensions:
                raise ToolkitError(f"{i + 1}단계 '{tool.name}'은(는) {cur.suffix} 파일을 받지 않습니다(앞 단계 결과: {cur.name}).")
            last = i == n - 1
            step: Callable[[int, int], None] | None = None
            if progress:
                step = lambda d, t, i=i: progress(i * 100 + d * 100 // max(t, 1), n * 100)  # noqa: E731
            result = str(tool.run(cur, final_dir if last else Path(tmp), opts, step, cancel))
            cur = Path(result.partition("  (")[0])
            if not last and not cur.is_file():
                raise ToolkitError(f"{i + 1}단계 '{tool.name}'은(는) 결과가 파일 하나가 아니라 다음 단계로 넘길 수 없습니다. 마지막 단계로 옮겨 주세요.")
        return result


def _summary(opts: dict[str, Any]) -> str:
    """옵션을 한 줄로 짧게."""
    text = ", ".join(f"{k}={v}" for k, v in opts.items() if v not in ("", None, [], {}))
    return text if len(text) <= 70 else text[:69] + "…"


class StepDialog(QDialog):
    """고른 도구의 옵션 창을 그대로 띄워 단계 옵션을 받는다."""

    def __init__(self, tool: Tool, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle(f"단계 추가: {tool.name}")
        self.panel = tool.make_panel()
        box = QVBoxLayout(self)
        box.addWidget(self.panel)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        buttons.button(QDialogButtonBox.StandardButton.Ok).setText("넣기")
        buttons.button(QDialogButtonBox.StandardButton.Cancel).setText("취소")
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        box.addWidget(buttons)
        self.resize(640, 420)


class BatchPanel(OptionsPanel):
    """묶음 고르기·만들기와 단계 편집."""

    def __init__(self) -> None:
        super().__init__()
        self.recipes = load_recipes()
        self.combo = QComboBox()
        self.combo.currentTextChanged.connect(self._show)
        top = QHBoxLayout()
        top.addWidget(QLabel("묶음:"))
        top.addWidget(self.combo, 1)
        for text, slot in (("새 묶음", self.new_recipe), ("이름 바꾸기", self.rename_recipe), ("지우기", self.delete_recipe)):
            b = QPushButton(text)
            b.clicked.connect(slot)
            top.addWidget(b)
        self.steps = QListWidget()
        side = QVBoxLayout()
        for text, slot in (("단계 추가…", self.add_step), ("위로", lambda: self.move_step(-1)),
                           ("아래로", lambda: self.move_step(1)), ("빼기", self.remove_step)):
            b = QPushButton(text)
            b.clicked.connect(slot)
            side.addWidget(b)
        side.addStretch(1)
        mid = QHBoxLayout()
        mid.addWidget(self.steps, 1)
        mid.addLayout(side)
        note = QLabel(
            "파일마다 위 단계부터 차례로 돌리고, 마지막 결과만 저장합니다(중간 파일은 지움). "
            "비밀번호가 필요한 도구와 파일마다 직접 고르는 도구(쪽 정리·가리기·얼굴 흐림), 여러 파일을 합치는 도구는 넣을 수 없습니다."
        )
        note.setWordWrap(True)
        box = QVBoxLayout(self)
        box.setContentsMargins(0, 0, 0, 0)
        box.addLayout(top)
        box.addLayout(mid, 1)
        box.addWidget(note)
        self._fill(str(settings().value("batch/last", "")))

    # ---- 묶음 ----
    def _fill(self, select: str) -> None:
        self.combo.blockSignals(True)
        self.combo.clear()
        self.combo.addItems(list(self.recipes))
        self.combo.blockSignals(False)
        if select in self.recipes:
            self.combo.setCurrentText(select)
        self._show(self.combo.currentText())

    def _show(self, name: str) -> None:
        self.steps.clear()
        for i, (tool, opts) in enumerate(self.recipes.get(name, [])):
            self.steps.addItem(f"{i + 1}. {tool}" + (f"  — {_summary(opts)}" if opts else ""))

    def _save(self, select: str) -> None:
        save_recipes(self.recipes)
        self._fill(select)

    def new_recipe(self) -> None:
        name, ok = QInputDialog.getText(self, NAME, "새 묶음 이름:")
        name = name.strip()
        if ok and name:
            if name in self.recipes:
                return QMessageBox.information(self, NAME, "같은 이름의 묶음이 있습니다.")
            self.recipes[name] = []
            self._save(name)

    def rename_recipe(self) -> None:
        old = self.combo.currentText()
        if not old:
            return
        name, ok = QInputDialog.getText(self, NAME, "새 이름:", text=old)
        name = name.strip()
        if ok and name and name != old and name not in self.recipes:
            self.recipes = {name if k == old else k: v for k, v in self.recipes.items()}
            self._save(name)

    def delete_recipe(self) -> None:
        name = self.combo.currentText()
        if name and QMessageBox.question(self, NAME, f"'{name}' 묶음을 지울까요?") == QMessageBox.StandardButton.Yes:
            del self.recipes[name]
            self._save("")

    # ---- 단계 ----
    def add_step(self) -> None:
        name = self.combo.currentText()
        if not name:
            self.new_recipe()
            name = self.combo.currentText()
            if not name:
                return
        tools = batch_tools()
        picked, ok = QInputDialog.getItem(self, NAME, "넣을 도구:", [f"[{t.group}] {t.name}" for t in tools], 0, False)
        if not ok:
            return
        tool = tools[[f"[{t.group}] {t.name}" for t in tools].index(picked)]
        dlg = StepDialog(tool, self)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            self.add_step_with(tool, dlg.panel.options())

    def add_step_with(self, tool: Tool, opts: dict[str, Any]) -> None:
        """지금 묶음 끝에 단계를 넣고 저장한다."""
        name = self.combo.currentText()
        self.recipes[name].append([tool.name, json.loads(json.dumps(opts, default=str))])
        self._save(name)
        self.steps.setCurrentRow(self.steps.count() - 1)

    def move_step(self, delta: int) -> None:
        name, row = self.combo.currentText(), self.steps.currentRow()
        steps = self.recipes.get(name, [])
        if 0 <= row < len(steps) and 0 <= row + delta < len(steps):
            steps[row], steps[row + delta] = steps[row + delta], steps[row]
            self._save(name)
            self.steps.setCurrentRow(row + delta)

    def remove_step(self) -> None:
        name, row = self.combo.currentText(), self.steps.currentRow()
        if 0 <= row < len(self.recipes.get(name, [])):
            del self.recipes[name][row]
            self._save(name)

    def options(self) -> dict[str, Any]:
        name = self.combo.currentText()
        settings().setValue("batch/last", name)
        return {"steps": self.recipes.get(name, [])}


def _run(path, out_dir, options, progress, cancel):
    return run_chain(resolve(options["steps"]), path, out_dir, progress, cancel)


TOOL = Tool(
    name=NAME, category="묶음", group="묶음", run=_run, make_panel=BatchPanel, batch=False,
    extensions=tuple(dict.fromkeys((".pdf", *IMAGE_IN, *OFFICE_EXTENSIONS, *EBOOK_EXTENSIONS))),
)
