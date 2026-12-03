"""창 하나로 모으기: 잠금 자리 잡기, 인자 주고받기."""

import json
import subprocess
import sys

from pdf_toolkit.gui import single_instance


def test_claim_once(tmp_path):
    name = f"PDF_Toolkit-test-{tmp_path.name}"
    first = single_instance.claim(name)
    assert first is not None
    assert single_instance.claim(name) is None
    first.unlock()
    assert single_instance.claim(name) is not None


def test_send_reaches_receiver(qtbot, tmp_path):
    name = f"PDF_Toolkit-test-{tmp_path.name}"
    got = []
    receiver = single_instance.Receiver(got.append, name)
    args = ["--tool", "병합", "C:/가 나/a.pdf"]
    # 실제처럼 다른 프로세스에서 보낸다(받는 쪽 이벤트 루프는 막지 않게)
    code = (
        "import sys, json; from PySide6.QtCore import QCoreApplication; from pdf_toolkit.gui import single_instance;"
        "app = QCoreApplication([]); sys.exit(0 if single_instance.send(json.loads(sys.argv[2]), sys.argv[1]) else 1)"
    )
    proc = subprocess.Popen([sys.executable, "-c", code, name, json.dumps(args)])
    qtbot.waitUntil(lambda: bool(got), timeout=15000)
    assert proc.wait(10) == 0
    assert got == [args]
    receiver.server.close()


def test_send_without_receiver_gives_up(tmp_path):
    assert single_instance.send(["a.pdf"], f"PDF_Toolkit-none-{tmp_path.name}", wait_s=0.3) is False
