"""탐색기 연동: 우클릭 메뉴 레지스트리, 보내기 바로가기 (실제 Classes 대신 시험용 키·폴더)."""

import winreg

from du_toolkit import shell

ROOT = r"Software\Du_Toolkit_test"


def _value(path, name=""):
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, path) as k:
        return winreg.QueryValueEx(k, name)[0]


def test_context_menu_register_and_remove():
    by_ext = {".pdf": ["병합", "암호 해제"], ".docx": ["문서 → PDF"]}
    try:
        shell.register_context_menu(by_ext, ROOT)
        assert shell.context_menu_registered(".pdf", ROOT)
        base = rf"{ROOT}\SystemFileAssociations\.pdf\shell\Du_Toolkit"
        assert _value(base, "MUIVerb") == "Du_Toolkit"
        assert _value(rf"{base}\shell\01", "MUIVerb") == "암호 해제"
        cmd = _value(rf"{base}\shell\01\command")
        assert '--tool "암호 해제" "%1"' in cmd
        # 다시 등록하면 목록이 줄어든 만큼 옛 항목이 지워진다
        shell.register_context_menu({".pdf": ["병합"], ".docx": []}, ROOT)
        assert _subkeys(rf"{base}\shell") == ["00"]
        assert not shell.context_menu_registered(".docx", ROOT)  # 도구 없는 확장자는 메뉴를 안 만든다
        shell.unregister_context_menu([".pdf", ".docx"], ROOT)
        assert not shell.context_menu_registered(".pdf", ROOT)
        assert not shell.context_menu_registered(".docx", ROOT)
    finally:
        shell._delete_tree(ROOT)


def _subkeys(path):
    out = []
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, path) as k:
        while True:
            try:
                out.append(winreg.EnumKey(k, len(out)))
            except OSError:
                return out


def test_sendto_link(tmp_path):
    link = tmp_path / "Du_Toolkit.lnk"
    shell.add_sendto(link)
    assert link.is_file()
    shell.remove_sendto(link)
    assert not link.exists()


def test_remove_legacy(tmp_path):
    """v1.x(PDF_Toolkit) 이름 메뉴·바로가기를 지우고, 있었는지 알려 준다."""
    try:
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, rf"{ROOT}\SystemFileAssociations\.pdf\shell\PDF_Toolkit\shell\00"):
            pass
        (tmp_path / "PDF_Toolkit.lnk").write_bytes(b"")
        assert shell.remove_legacy([".pdf", ".docx"], ROOT, tmp_path) == (True, True)
        assert not (tmp_path / "PDF_Toolkit.lnk").exists()
        assert shell.remove_legacy([".pdf"], ROOT, tmp_path) == (False, False)
    finally:
        shell._delete_tree(ROOT)


def test_migrate_settings(tmp_path):
    """옛 설정은 새 설정이 비어 있을 때만 옮긴다."""
    from PySide6.QtCore import QSettings

    from du_toolkit.gui.main_window import migrate_settings

    old = QSettings(str(tmp_path / "old.ini"), QSettings.IniFormat)
    new = QSettings(str(tmp_path / "new.ini"), QSettings.IniFormat)
    old.setValue("out_dir", "C:/결과")
    migrate_settings(old, new)
    assert new.value("out_dir") == "C:/결과"
    old.setValue("out_dir", "C:/다른")
    migrate_settings(old, new)
    assert new.value("out_dir") == "C:/결과"
