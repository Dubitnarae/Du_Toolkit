"""kordoc(Node.js, MIT) 실행. 문서 → Markdown·HWPX 만들기·한글 비교·가리기·표기 검사가 같이 쓴다.

`node --permission` 으로 띄워 인터넷·다른 프로그램 실행·작업자 스레드를 막고, 읽기·쓰기는 넘겨준 경로만 허락한다.
(--allow-worker 는 Node 가 '권한 모델을 무력화할 수 있다'고 경고해서 쓰지 않는다, 2026-12-22)
"""

from __future__ import annotations

import os
import subprocess
import threading
import time
from dataclasses import dataclass
from pathlib import Path

from du_toolkit.core.common import CancelledError, ToolkitError

TIMEOUT = 600  # 초. 한 파일이 이보다 오래 걸리면 멈춘 것으로 본다


def kordoc_dir() -> Path:
    """node.exe 와 node_modules 가 든 폴더. exe 안이면 함께 든 것, 개발 중이면 prepare_kordoc.ps1 이 만든 것."""
    bundled = Path(__file__).resolve().parents[1] / "kordoc"
    if (bundled / "node.exe").is_file():
        return bundled
    return Path(os.environ.get("LOCALAPPDATA", "")) / "Du_Toolkit_build" / "kordoc"


def kordoc_command(args: list[str], read: list[Path], write: list[Path] = ()) -> list[str]:
    """인터넷을 막은 kordoc 실행 명령. read·write 는 파일이나 폴더(폴더면 안쪽 전부)."""
    d = kordoc_dir()

    def allow(kind: str, p: Path) -> str:
        return f"--allow-fs-{kind}={p}\\*" if p.is_dir() else f"--allow-fs-{kind}={p}"

    perms = [allow("read", d)] + [allow("read", p) for p in read] + [allow("write", p) for p in write]
    return [str(d / "node.exe"), "--permission", *perms, str(d / "node_modules" / "kordoc" / "dist" / "cli.js"), *args]


@dataclass
class Result:
    code: int
    out: str
    err: str

    def reason(self) -> str:
        """오류 출력의 마지막 줄(사용자에게 보일 이유)."""
        lines = [x.strip() for x in self.err.splitlines() if x.strip() and "SecurityWarning" not in x and "--trace-warnings" not in x]
        return lines[-1].removeprefix("[kordoc] ").removeprefix("오류: ") if lines else f"종료 코드 {self.code}"


def run(args: list[str], name: str, read: list[Path], write: list[Path] = (), cancel: threading.Event | None = None,
        ok_codes: tuple[int, ...] = (0,)) -> Result:
    """kordoc 을 돌린다. ok_codes 밖의 종료 코드면 ToolkitError, 취소·시간 초과면 프로세스를 끝낸다."""
    if not (kordoc_dir() / "node.exe").is_file():
        raise ToolkitError("kordoc 이 설치되어 있지 않습니다(프로그램을 다시 설치하세요).")
    proc = subprocess.Popen(
        kordoc_command(args, read, write), stdout=subprocess.PIPE, stderr=subprocess.PIPE, stdin=subprocess.DEVNULL,
        creationflags=subprocess.CREATE_NO_WINDOW,
    )
    deadline = time.monotonic() + TIMEOUT
    while True:
        try:
            out, err = proc.communicate(timeout=0.5)
            break
        except subprocess.TimeoutExpired:
            if (cancel is not None and cancel.is_set()) or time.monotonic() > deadline:
                proc.kill()
                proc.communicate()
                if cancel is not None and cancel.is_set():
                    raise CancelledError() from None
                raise ToolkitError(f"{TIMEOUT // 60}분 안에 끝나지 않아 멈췄습니다: {name}") from None
    res = Result(proc.returncode, out.decode("utf-8", errors="replace"), err.decode("utf-8", errors="replace"))
    if res.code not in ok_codes:
        raise ToolkitError(f"처리하지 못했습니다({res.reason()}): {name}")
    return res
