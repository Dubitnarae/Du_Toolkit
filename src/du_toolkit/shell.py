"""탐색기 연동: 보내기 메뉴 바로가기, 우클릭 메뉴(HKCU, 관리자 권한 불필요). PySide6 import 금지."""

from __future__ import annotations

import os
import subprocess
import sys
import winreg
from pathlib import Path

from du_toolkit import APP_NAME, LEGACY_NAME

CLASSES = r"Software\Classes"


def launch_command() -> list[str]:
    """이 프로그램을 띄우는 명령. exe면 exe 하나, 개발 중이면 pythonw -m du_toolkit."""
    if getattr(sys, "frozen", False):
        return [sys.executable]
    pythonw = Path(sys.executable).with_name("pythonw.exe")
    return [str(pythonw if pythonw.is_file() else sys.executable), "-m", "du_toolkit"]


# ---- 보내기 메뉴 ----
def sendto_link() -> Path:
    """보내기 메뉴 바로가기 경로(shell:sendto)."""
    return Path(os.environ["APPDATA"]) / "Microsoft" / "Windows" / "SendTo" / f"{APP_NAME}.lnk"


def add_sendto(link: Path | None = None) -> None:
    """보내기 메뉴에 바로가기를 만든다. 여러 파일을 보내면 한 번에 넘어온다."""
    import win32com.client

    link = link or sendto_link()
    cmd = launch_command()
    sc = win32com.client.Dispatch("WScript.Shell").CreateShortcut(str(link))
    sc.TargetPath = cmd[0]
    sc.Arguments = subprocess.list2cmdline(cmd[1:])
    sc.IconLocation = cmd[0]
    sc.Description = f"{APP_NAME}로 보내기"
    sc.Save()


def remove_sendto(link: Path | None = None) -> None:
    """보내기 메뉴 바로가기를 지운다."""
    (link or sendto_link()).unlink(missing_ok=True)


# ---- 우클릭 메뉴 ----
def _ext_key(ext: str, root: str, name: str = APP_NAME) -> str:
    return rf"{root}\SystemFileAssociations\{ext}\shell\{name}"


def register_context_menu(tools_by_ext: dict[str, list[str]], root: str = CLASSES) -> None:
    """확장자마다 'Du_Toolkit ▸ 도구…' 하위 메뉴를 등록한다. tools_by_ext: {'.pdf': ['병합', '분할', …]}."""
    unregister_context_menu(list(tools_by_ext), root)
    cmd = launch_command()
    for ext, names in tools_by_ext.items():
        if not names:
            continue
        key = _ext_key(ext, root)
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, key) as k:
            winreg.SetValueEx(k, "MUIVerb", 0, winreg.REG_SZ, APP_NAME)
            winreg.SetValueEx(k, "SubCommands", 0, winreg.REG_SZ, "")
            winreg.SetValueEx(k, "Icon", 0, winreg.REG_SZ, cmd[0])
        for i, name in enumerate(names):
            with winreg.CreateKey(winreg.HKEY_CURRENT_USER, rf"{key}\shell\{i:02d}") as k:
                winreg.SetValueEx(k, "MUIVerb", 0, winreg.REG_SZ, name)
                winreg.SetValueEx(k, "MultiSelectModel", 0, winreg.REG_SZ, "Player")  # 15개 넘게 골라도 보이게
            with winreg.CreateKey(winreg.HKEY_CURRENT_USER, rf"{key}\shell\{i:02d}\command") as k:
                line = subprocess.list2cmdline([*cmd, "--tool", name]) + ' "%1"'
                winreg.SetValueEx(k, "", 0, winreg.REG_SZ, line)


def _delete_tree(path: str) -> None:
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, path) as k:
            subs = []
            while True:
                try:
                    subs.append(winreg.EnumKey(k, len(subs)))
                except OSError:
                    break
    except FileNotFoundError:
        return
    for s in subs:
        _delete_tree(rf"{path}\{s}")
    winreg.DeleteKey(winreg.HKEY_CURRENT_USER, path)


def unregister_context_menu(exts: list[str], root: str = CLASSES) -> None:
    """등록한 우클릭 메뉴를 지운다."""
    for ext in exts:
        _delete_tree(_ext_key(ext, root))


def context_menu_registered(ext: str = ".pdf", root: str = CLASSES) -> bool:
    """우클릭 메뉴가 등록돼 있는지."""
    try:
        winreg.OpenKey(winreg.HKEY_CURRENT_USER, _ext_key(ext, root)).Close()
        return True
    except FileNotFoundError:
        return False


def remove_legacy(exts: list[str], root: str = CLASSES, sendto_dir: Path | None = None) -> tuple[bool, bool]:
    """v1.x(PDF_Toolkit) 이름의 우클릭 메뉴·보내기 바로가기를 지운다. (우클릭 메뉴가 있었는지, 보내기가 있었는지)."""
    link = (sendto_dir or sendto_link().parent) / f"{LEGACY_NAME}.lnk"
    had_send = link.exists()
    link.unlink(missing_ok=True)
    had_menu = False
    for ext in exts:
        key = _ext_key(ext, root, LEGACY_NAME)
        try:
            winreg.OpenKey(winreg.HKEY_CURRENT_USER, key).Close()
            had_menu = True
        except FileNotFoundError:
            continue
        _delete_tree(key)
    return had_menu, had_send
