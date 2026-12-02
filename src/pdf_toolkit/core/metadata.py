"""문서 정보: 제목·작성자 등 문서 정보(Info)와 XMP를 읽고, 고치거나 모두 지운다."""

from __future__ import annotations

import re
import threading
from pathlib import Path

import pikepdf

from pdf_toolkit.core.common import FileLockedError, Progress, check_cancel, open_pdf, output_path

# 고칠 수 있는 항목: (Info 키, 화면 이름)
FIELDS: dict[str, str] = {
    "/Title": "제목",
    "/Author": "작성자",
    "/Subject": "주제",
    "/Keywords": "키워드",
    "/Creator": "만든 프로그램",
    "/Producer": "PDF 변환기",
}
# 읽기만 하는 날짜 항목
DATES: dict[str, str] = {"/CreationDate": "만든 날짜", "/ModDate": "고친 날짜"}

_DATE = re.compile(r"^D?:?(\d{4})(\d{2})?(\d{2})?(\d{2})?(\d{2})?")


def date_text(raw: str) -> str:
    """PDF 날짜 'D:20261202123000+09'00''를 '2026-12-02 12:30'으로 바꾼다. 모르는 형식은 그대로."""
    m = _DATE.match(raw.strip())
    if not m:
        return raw
    y, mo, d, h, mi = m.groups()
    text = "-".join(x for x in (y, mo, d) if x)
    return f"{text} {h}:{mi or '00'}" if h else text


def read_metadata(src: Path) -> dict[str, str]:
    """문서 정보를 {Info 키: 값}으로 읽는다(FIELDS·DATES에 있는 것만, 빈 값은 뺌)."""
    with open_pdf(src) as pdf:
        info: dict[str, str] = {}
        for key in (*FIELDS, *DATES):
            value = pdf.docinfo.get(key)
            if value is not None and str(value).strip():
                info[key] = str(value)
        return info


def write_metadata(
    src: Path,
    changes: dict[str, str] | None,
    out_dir: Path | None = None,
    progress: Progress | None = None,
    cancel: threading.Event | None = None,
) -> Path:
    """문서 정보를 고친 사본을 '원본이름_정보수정.pdf'로 저장한다.

    changes가 None이면 문서 정보와 XMP를 모두 지운다. 사전이면 그 항목만 바꾸고(빈 값은 지움) 나머지는 둔다.
    """
    check_cancel(cancel)
    with open_pdf(src) as pdf:
        if changes is None:
            if "/Info" in pdf.trailer:
                del pdf.trailer["/Info"]
            if "/Metadata" in pdf.Root:
                del pdf.Root["/Metadata"]
        else:
            for key, value in changes.items():
                if key not in FIELDS:
                    raise ValueError(f"고칠 수 없는 항목: {key}")
                if value.strip():
                    pdf.docinfo[key] = value.strip()
                elif key in pdf.docinfo:
                    del pdf.docinfo[key]
            if "/Metadata" in pdf.Root:  # XMP가 있으면 바뀐 문서 정보와 맞춘다(옛 값이 남지 않게)
                with pdf.open_metadata(set_pikepdf_as_editor=False) as meta:
                    meta.load_from_docinfo(pdf.docinfo, delete_missing=True)
        out = output_path(src, "정보수정", out_dir)
        try:
            pdf.save(out)
        except PermissionError:
            raise FileLockedError() from None
    if progress:
        progress(1, 1)
    return out
