"""창 하나로 모으기: 이미 떠 있는 PDF_Toolkit 창이 있으면 실행 인자를 그 창에 넘기고 끝낸다.

탐색기 우클릭으로 여러 파일을 고르면 Windows가 파일마다 프로그램을 따로, 거의 동시에 띄운다.
먼저 잠금 파일을 잡은 프로세스가 창을 열고 받는 쪽(서버)이 되고, 나머지는 그 창에 파일을 보낸다.
"""

from __future__ import annotations

import json
import os
import tempfile
import time
from collections.abc import Callable

from PySide6.QtCore import QLockFile, QObject
from PySide6.QtNetwork import QLocalServer, QLocalSocket

NAME = "PDF_Toolkit-" + os.environ.get("USERNAME", "user")  # 사용자마다 따로


def send(args: list[str], name: str = NAME, wait_s: float = 5.0) -> bool:
    """떠 있는 창에 인자를 보낸다. 받는 창이 없으면 False."""
    deadline = time.monotonic() + wait_s
    while True:
        sock = QLocalSocket()
        sock.connectToServer(name)
        if sock.waitForConnected(200):
            sock.write(json.dumps(args).encode("utf-8"))
            ok = sock.waitForBytesWritten(2000)
            sock.disconnectFromServer()
            return ok
        if time.monotonic() > deadline:
            return False
        time.sleep(0.1)


class Receiver(QObject):
    """다른 프로세스가 보낸 인자를 받아 on_args(인자 목록)를 부른다."""

    def __init__(self, on_args: Callable[[list[str]], None], name: str = NAME) -> None:
        super().__init__()
        self.on_args = on_args
        self.server = QLocalServer(self)
        QLocalServer.removeServer(name)
        self.server.listen(name)
        self.server.newConnection.connect(self._accept)

    def _accept(self) -> None:
        while (conn := self.server.nextPendingConnection()) is not None:
            conn.disconnected.connect(lambda c=conn: self._read(c))
            if conn.state() == QLocalSocket.LocalSocketState.UnconnectedState:
                self._read(conn)  # 이미 다 보내고 끊긴 경우

    def _read(self, conn: QLocalSocket) -> None:
        data = bytes(conn.readAll())
        conn.deleteLater()
        if not data:
            return
        try:
            args = json.loads(data.decode("utf-8"))
        except ValueError:
            return
        if isinstance(args, list) and all(isinstance(a, str) for a in args):
            self.on_args(args)


def claim(name: str = NAME) -> QLockFile | None:
    """받는 창 자리를 잡는다. 잡으면 잠금(프로세스가 끝날 때까지 쥐고 있을 것), 다른 창이 이미 잡았으면 None."""
    lock = QLockFile(os.path.join(tempfile.gettempdir(), name + ".lock"))
    lock.setStaleLockTime(0)  # 죽은 프로세스의 잠금은 PID로 판단
    return lock if lock.tryLock(0) else None
