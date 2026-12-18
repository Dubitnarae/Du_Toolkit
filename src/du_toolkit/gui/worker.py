"""도구를 백그라운드 스레드에서 실행하고 진행률·파일별 결과를 알린다."""

from __future__ import annotations

import threading
from pathlib import Path
from typing import Any

from PySide6.QtCore import QThread, Signal

from du_toolkit.core.common import CancelledError, ToolkitError
from du_toolkit.gui.tools import Tool

_STEP = 1000  # 작업 하나를 진행률 1000칸으로 나눈다


class Worker(QThread):
    """파일 하나가 실패해도 나머지를 계속 처리하는 실행기."""

    progress = Signal(int, int)  # 진행 칸, 전체 칸
    file_done = Signal(str, bool, str)  # 대상 이름, 성공 여부, 결과 경로 또는 실패 사유
    status = Signal(str)  # 진행 막대 옆 글(도구가 unit 을 정했을 때)

    def __init__(self, tool: Tool, files: list[Path], out_dir: Path | None, options: dict[str, Any]) -> None:
        super().__init__()
        self.tool = tool
        self.files = files
        self.out_dir = out_dir
        self.options = options
        self.cancel_event = threading.Event()

    def cancel(self) -> None:
        """취소를 요청한다. 실행 중인 함수가 다음 확인 지점에서 멈춘다."""
        self.cancel_event.set()

    def run(self) -> None:
        """QThread 진입점."""
        jobs: list[Any] = list(self.files) if self.tool.per_file else [list(self.files)]
        total = len(jobs) * _STEP
        for i, job in enumerate(jobs):
            label = job.name if isinstance(job, Path) else f"파일 {len(job)}개"
            if self.cancel_event.is_set():
                self.file_done.emit(label, False, CancelledError().args[0])
                continue

            def report(done: int, count: int, i: int = i, label: str = label) -> None:
                self.progress.emit(i * _STEP + done * _STEP // max(count, 1), total)
                if self.tool.unit:
                    self.status.emit(f"{label}: {done}/{count}{self.tool.unit}")

            try:
                out = self.tool.run(job, self.out_dir, self.options, report, self.cancel_event)
                self.file_done.emit(label, True, str(out))
            except ToolkitError as e:
                self.file_done.emit(label, False, str(e))
            except PermissionError:
                self.file_done.emit(label, False, "결과 파일이 다른 프로그램에서 열려 있어 저장할 수 없습니다.")
            except Exception as e:  # 한 파일의 뜻밖의 오류가 나머지 처리를 막지 않게
                self.file_done.emit(label, False, f"예상하지 못한 오류: {type(e).__name__}: {e}")
            self.progress.emit((i + 1) * _STEP, total)
