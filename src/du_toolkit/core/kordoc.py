"""kordoc(Node.js, MIT) 실행. 문서 → Markdown·HWPX 만들기·한글 비교·가리기·표기 검사가 같이 쓴다.

`node --permission` 으로 띄워 인터넷·다른 프로그램 실행·작업자 스레드를 막고, 읽기·쓰기는 넘겨준 경로만 허락한다.
(--allow-worker 는 Node 가 '권한 모델을 무력화할 수 있다'고 경고해서 쓰지 않는다, 2026-12-22)
"""

from __future__ import annotations

import os
import shutil
import subprocess
import tempfile
import threading
import time
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path

from du_toolkit.core.common import CancelledError, FileLockedError, ToolkitError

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
        reason = res.reason()
        if "암호로 보호" in reason:
            raise ToolkitError(f"암호가 걸린 한글 문서입니다. 한글에서 암호를 푼 뒤 다시 하세요: {name}")
        raise ToolkitError(f"처리하지 못했습니다({reason}): {name}")
    return res


@contextmanager
def sandbox(files: list[Path]) -> Iterator[tuple[Path, list[Path]]]:
    """빈 임시 폴더에 원본을 in0.확장자… 로 복사해 (폴더, 사본들)을 준다.

    to-hwpx·generate·redact 는 파일 하나만 허락하면 실패하고 폴더 단위 권한이 있어야 해서(2026-12-22 확인),
    kordoc 에는 이 임시 폴더만 읽고 쓰게 하고 결과는 밖에서 옮긴다. 원본 폴더는 열어 주지 않는다.
    """
    with tempfile.TemporaryDirectory(prefix="du_kordoc_") as tmp:
        d = Path(tmp)
        copies = []
        for i, f in enumerate(files):
            c = d / f"in{i}{f.suffix.lower()}"
            shutil.copyfile(f, c)
            copies.append(c)
        yield d, copies


def run_in(d: Path, args: list[str], name: str, cancel: threading.Event | None = None,
           ok_codes: tuple[int, ...] = (0,)) -> Result:
    """sandbox 폴더 d 만 읽고 쓰게 해서 kordoc 을 돌린다."""
    return run(args, name, read=[d], write=[d], cancel=cancel, ok_codes=ok_codes)


def move_out(src: Path, out: Path) -> Path:
    """sandbox 결과를 저장 위치로 옮긴다."""
    if not src.is_file():
        raise ToolkitError(f"결과 파일이 만들어지지 않았습니다: {out.name}")
    try:
        shutil.move(src, out)
    except PermissionError:
        raise FileLockedError() from None
    return out
