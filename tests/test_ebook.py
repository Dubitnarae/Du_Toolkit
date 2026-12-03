"""TXT·EPUB → PDF: 인코딩, A4, 글자 크기, 손상 파일."""

import zipfile

import pymupdf
import pytest

from pdf_toolkit.core.common import NotPdfError
from pdf_toolkit.core.ebook import ebook_to_pdf


def _text(pdf):
    with pymupdf.open(pdf) as d:
        return d.page_count, d[0].rect, "".join(p.get_text() for p in d)


@pytest.mark.parametrize("encoding", ["utf-8", "utf-8-sig", "cp949"])
def test_txt_korean(tmp_path, encoding):
    src = tmp_path / "회의록 메모.txt"
    src.write_text("회의록\n참석: 홍길동\nEnglish ok\n" + "긴 문장입니다. " * 1500, encoding=encoding)
    out = ebook_to_pdf(src)
    pages, rect, text = _text(out)
    assert out.name == "회의록 메모_PDF.pdf"
    assert round(rect.width) == 595 and round(rect.height) == 842  # A4
    assert "참석: 홍길동" in text and "English ok" in text and "\ufffd" not in text
    assert pages >= 2
    assert _text(ebook_to_pdf(src, fontsize=20))[0] > pages  # 글자가 크면 쪽이 늘어남


def test_epub(tmp_path):
    src = tmp_path / "책.epub"
    with zipfile.ZipFile(src, "w") as z:
        z.writestr("mimetype", "application/epub+zip", compress_type=zipfile.ZIP_STORED)
        z.writestr("META-INF/container.xml", '<?xml version="1.0"?><container version="1.0" xmlns="urn:oasis:names:tc:opendocument:xmlns:container"><rootfiles><rootfile full-path="c.opf" media-type="application/oebps-package+xml"/></rootfiles></container>')
        z.writestr("c.opf", '<?xml version="1.0"?><package xmlns="http://www.idpf.org/2007/opf" version="2.0" unique-identifier="i"><metadata xmlns:dc="http://purl.org/dc/elements/1.1/"><dc:title>책</dc:title><dc:identifier id="i">x</dc:identifier></metadata><manifest><item id="a" href="a.xhtml" media-type="application/xhtml+xml"/></manifest><spine><itemref idref="a"/></spine></package>')
        z.writestr("a.xhtml", '<?xml version="1.0" encoding="utf-8"?><html xmlns="http://www.w3.org/1999/xhtml"><body><h1>제1장</h1><p>한글 본문</p></body></html>')
    _, _, text = _text(ebook_to_pdf(src))
    assert "제1장" in text and "한글 본문" in text


def test_broken_epub(tmp_path):
    src = tmp_path / "깨진.epub"
    src.write_bytes(b"not a zip")
    with pytest.raises(NotPdfError):
        ebook_to_pdf(src)
