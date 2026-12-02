"""python -m pdf_toolkit → GUI 실행. `--apply-update <설치 폴더> <PID>`면 화면 없이 업데이트 설치만, `--selftest`면 기능 점검만 한다."""

import sys

if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--apply-update":
        from pdf_toolkit.updater import apply_update_main

        sys.exit(apply_update_main(sys.argv[2:]))
    if len(sys.argv) > 1 and sys.argv[1] == "--selftest":
        from pdf_toolkit.selftest import run

        sys.exit(run())
    from pdf_toolkit.gui.main_window import main

    sys.exit(main())
