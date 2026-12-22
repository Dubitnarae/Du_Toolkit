"""배포판 점검: `Du_Toolkit.exe --selftest` — 임시 폴더에서 기능을 실제로 돌려 본다.

빌드에서 DLL·데이터가 빠졌는지 찾는 용도(창 없는 exe라 결과는 종료 코드와 기록 파일로 알린다).
기록: %TEMP%\\Du_Toolkit_selftest.txt, 성공 0 / 실패 1.
"""

from __future__ import annotations

import sys
import tempfile
import traceback
from pathlib import Path

EXPECTED_TOOLS = 38  # 도구를 늘리면 같이 올린다


def run() -> int:
    """점검을 돌리고 종료 코드를 돌려준다."""
    import pikepdf
    import pymupdf

    from du_toolkit import __version__
    from du_toolkit.core.images import images_to_pdf, pdf_to_images
    from du_toolkit.core.compress import NotSmallerError, compress_pdf
    from du_toolkit.core.crop import crop_pdf
    from du_toolkit.core.merge import merge_pdfs
    from du_toolkit.core.metadata import read_metadata, write_metadata
    from du_toolkit.core.organize import organize_pages
    from du_toolkit.core.page_numbers import add_page_numbers
    from du_toolkit.core.protect import protect_pdf
    from du_toolkit.core.redact import redact_pdf
    from du_toolkit.core.split import split_pdf
    from du_toolkit.core.stamp import add_stamp
    from du_toolkit.core.unlock import unlock_pdf
    from du_toolkit.core.watermark import add_watermark

    lines = [f"Du_Toolkit v{__version__} 점검"]
    log = Path(tempfile.gettempdir()) / "Du_Toolkit_selftest.txt"
    code = 0
    try:
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp) / "점검 폴더"
            d.mkdir()
            src = d / "견적서 샘플.pdf"
            doc = pymupdf.open()
            for i in range(3):
                doc.new_page().insert_text((72, 72), f"한글 {i + 1}쪽", fontname="korea", fontsize=20)
            doc.save(src)
            doc.close()
            locked = d / "암호.pdf"
            with pikepdf.open(src) as p:
                p.save(locked, encryption=pikepdf.Encryption(owner="o", user="1234", R=6))

            watermark = {
                "kind": "텍스트", "text": "대외비", "image": "", "size": 30, "color": "회색", "opacity": 30,
                "angle": 45, "layout": "바둑판", "scale": 50,
            }
            numbers = {"position": "아래 가운데", "format": "1 / 10", "start": 1, "size": 10, "margin": 10}

            def page_text(p: Path, i: int) -> str:
                with pymupdf.open(p) as x:
                    return x[i].get_text()

            def page_count(p: Path) -> int:
                with pymupdf.open(p) as x:
                    return x.page_count

            def stamp_ok() -> bool:
                seal = d / "도장.png"
                pix = pymupdf.Pixmap(pymupdf.csRGB, pymupdf.IRect(0, 0, 20, 20), 1)
                pix.set_alpha(bytes(400))
                pix.set_pixel(10, 10, (220, 0, 0, 255))
                pix.save(seal)
                opts = {"image": str(seal), "position": "오른쪽 아래", "width": 30, "margin": 15, "which": "끝 쪽"}
                return page_count(add_stamp(src, opts)) == 3

            def compress_ok() -> bool:
                try:
                    compress_pdf(src, "강")  # 이미지 없는 문서는 줄지 않아 저장하지 않는 것도 정상
                except NotSmallerError:
                    pass
                return True

            checks = [
                ("암호 해제", lambda: page_count(unlock_pdf(locked, "1234")) == 3),
                ("암호 설정", lambda: page_count(unlock_pdf(protect_pdf(src, "5678"), "5678")) == 3),
                ("쪽 정리", lambda: page_count(organize_pages(src, [(2, 90), (0, 0)])) == 2),
                ("압축", compress_ok),
                ("쪽 번호", lambda: "2 / 3" in page_text(add_page_numbers(src, numbers), 1)),
                ("워터마크", lambda: page_text(add_watermark(src, watermark), 2).count("대외비") >= 2),
                ("서명·도장", stamp_ok),
                ("자르기", lambda: page_count(crop_pdf(src, {"top": 10, "bottom": 10, "left": 10, "right": 10})) == 3),
                ("가리기", lambda: "한글" not in page_text(redact_pdf(src, {"terms": ["한글"], "boxes": [], "pages": ""})[0], 0)),
                ("문서 정보", lambda: read_metadata(write_metadata(src, {"/Title": "점검"}))["/Title"] == "점검"),
                ("병합", lambda: page_count(merge_pdfs([src, src])) == 6),
                ("분할", lambda: len(list(split_pdf(src).glob("*.pdf"))) == 3),
                ("PDF→이미지", lambda: len(list(pdf_to_images(src).glob("*.png"))) == 3),
                ("이미지→PDF", lambda: page_count(images_to_pdf(sorted(next(d.glob("*_이미지")).glob("*.png")))) == 3),
            ]
            def office_ok() -> bool:
                # 실제 변환은 프로그램이 있어야 해서, exe에 pywin32 DLL이 들어갔는지만 본다
                import pythoncom
                import win32com.client  # noqa: F401
                from du_toolkit.core.office import available_programs

                pythoncom.CoInitialize()
                pythoncom.CoUninitialize()
                found = available_programs()
                lines.append("      이 PC: " + ", ".join(f"{k} {'있음' if v else '없음'}" for k, v in found.items()))
                return len(found) == 4

            checks.append(("문서→PDF 준비", office_ok))

            def ocr_ok() -> bool:
                # 언어 데이터(tessdata)가 exe에 빠지면 여기서 실패한다
                from du_toolkit.core.ocr import ocr_pdf

                scan = d / "스캔.pdf"
                with pymupdf.open() as s, pymupdf.open(src) as x:
                    pix = x[0].get_pixmap(dpi=150)
                    page = s.new_page(width=x[0].rect.width, height=x[0].rect.height)
                    page.insert_image(page.rect, pixmap=pix)
                    s.save(scan)
                out, pages = ocr_pdf(scan)
                return pages == 1 and page_text(out, 0).strip() != ""

            checks.append(("OCR", ocr_ok))

            def ebook_ok() -> bool:
                from du_toolkit.core.ebook import ebook_to_pdf

                txt = d / "메모.txt"
                txt.write_text("한글 메모\n둘째 줄\n", encoding="cp949")
                return "한글 메모" in page_text(ebook_to_pdf(txt), 0)

            checks.append(("TXT→PDF", ebook_ok))

            def markdown_ok() -> bool:
                from du_toolkit.core.markdown import to_markdown

                csv = d / "목록.csv"  # MarkItDown
                csv.write_bytes("로트,D50\nM1-1218,23.4\n".encode("cp949"))
                pdf = d / "표.pdf"  # kordoc(node.exe 가 들어 있는지)
                with pymupdf.open() as x:
                    x.new_page().insert_text((72, 72), "한글 문서 변환", fontname="korea", fontsize=12)
                    x.save(pdf)
                return ("M1-1218" in to_markdown(csv).read_text(encoding="utf-8")
                        and "한글 문서 변환" in to_markdown(pdf).read_text(encoding="utf-8"))

            checks.append(("문서→Markdown", markdown_ok))

            def hangul_ok() -> bool:
                from du_toolkit.core.hangul import lint_document, markdown_to_hwpx
                from du_toolkit.core.markdown import convert

                md = d / "보고.md"
                md.write_text("# 한글 점검\n\n| 로트 | 판정 |\n|---|---|\n| M1 | 합격 |\n\n2026.12.22\n", encoding="utf-8")
                hwpx, _ = markdown_to_hwpx(md)
                _, errors, _ = lint_document(hwpx)
                return "| M1 | 합격 |" in convert(hwpx) and errors >= 1

            checks.append(("한글 문서 만들기·검사", hangul_ok))

            def tables_ok() -> bool:
                from openpyxl import load_workbook

                from du_toolkit.core.tables import tables_to_file

                t = d / "표.pdf"
                with pymupdf.open() as x:
                    page = x.new_page()
                    for r in range(3):
                        for c in range(3):
                            rect = pymupdf.Rect(72 + c * 100, 72 + r * 30, 172 + c * 100, 102 + r * 30)
                            page.draw_rect(rect, color=(0, 0, 0))
                            page.insert_text((rect.x0 + 5, rect.y1 - 9), f"칸{r}{c}", fontname="korea", fontsize=11)
                    x.save(t)
                out, n = tables_to_file(t)
                return n == 1 and load_workbook(out).active["B2"].value == "칸11"

            checks.append(("표 → Excel", tables_ok))

            def compare_ok() -> bool:
                from du_toolkit.core.compare import compare_pdfs

                v2 = d / "견적서 v2.pdf"
                with pymupdf.open(src) as x:
                    x[0].insert_text((72, 120), "추가 문장", fontname="korea", fontsize=12)
                    x.save(v2)
                out, n = compare_pdfs([src, v2])
                return n == 1 and "새 판" in page_text(out, 0)

            checks.append(("PDF 비교", compare_ok))

            # 이미지 탭: Pillow·pillow-heif DLL이 빠지면 여기서 실패한다
            import os

            from PIL import Image

            from du_toolkit.core.image_common import open_image

            photo = d / "사진.jpg"
            Image.frombytes("RGB", (200, 150), os.urandom(200 * 150 * 3)).save(photo, quality=100)
            heic = d / "사진.heic"
            open_image(photo).save(heic, "HEIF")  # open_image가 HEIF 플러그인을 켠다

            def image_ok(fn) -> bool:
                with Image.open(fn()) as im:
                    return im.width > 0

            from du_toolkit.core.image_compress import compress_image

            checks.append(("HEIC 열기", lambda: open_image(heic).size == (200, 150)))
            checks.append(("이미지 압축", lambda: image_ok(lambda: compress_image(photo, "강"))))
            from du_toolkit.core.image_resize import convert_image, resize_image

            checks.append(("크기 조절", lambda: image_ok(lambda: resize_image(photo, {"mode": "%", "percent": 50}))))
            checks.append(("형식 변환", lambda: image_ok(lambda: convert_image(heic, "WEBP"))))
            from du_toolkit.core.image_transform import crop_image, rotate_image

            checks.append(("회전·뒤집기", lambda: image_ok(lambda: rotate_image(photo, "180°"))))

            def gif_ok() -> bool:
                gif = d / "움짤.gif"
                Image.new("RGB", (40, 30), "red").save(gif, save_all=True, append_images=[Image.new("RGB", (40, 30), "blue")],
                                                     duration=100, loop=0)
                with Image.open(rotate_image(gif, "180°")) as g:
                    return g.n_frames == 2

            checks.append(("움직이는 GIF", gif_ok))
            checks.append(("이미지 자르기", lambda: image_ok(lambda: crop_image(photo, {"mode": "ratio", "ratio": "1:1"}))))
            from du_toolkit.core.image_watermark import meme_image, watermark_image

            mark = {"kind": "텍스트", "text": "대외비", "image": "", "color": "회색", "size": 30, "opacity": 40,
                    "angle": 0, "position": "바둑판"}
            checks.append(("이미지 워터마크", lambda: image_ok(lambda: watermark_image(photo, mark))))

            def scan_ok() -> bool:
                # OpenCV(cv2.pyd)가 exe에 들어갔는지: 어두운 바닥 위 기울어진 흰 종이를 펴 본다
                from PIL import ImageDraw

                from du_toolkit.core.doc_scan import scan_photo

                shot = d / "종이 사진.png"
                im = Image.new("RGB", (600, 600), (50, 50, 50))
                ImageDraw.Draw(im).polygon([(150, 80), (480, 110), (520, 520), (100, 490)], fill=(240, 240, 240))
                im.save(shot)
                with pymupdf.open(scan_photo(shot, "흑백(스캔처럼)")) as x:
                    return x.page_count == 1 and x[0].rect.height > 800  # 긴 쪽이 A4

            checks.append(("문서 사진 펴기", scan_ok))
            def ai_ok() -> bool:
                # onnxruntime DLL이 exe에 들어갔는지. 모델은 처음 쓸 때 받으므로, 이 PC에 받아 둔 것만 실제로 돌린다
                import onnxruntime

                from du_toolkit.core.ai_common import MODELS, has_model

                ok = "CPUExecutionProvider" in onnxruntime.get_available_providers()
                got = [k for k in MODELS if has_model(k)]
                lines.append(f"      onnxruntime {onnxruntime.__version__}, 받아 둔 모델: {', '.join(got) or '없음'}")
                if "face" in got:
                    from du_toolkit.core.ai_face import blur_faces_image

                    ok &= blur_faces_image(photo, {"style": "흐림"})[0].is_file()
                if "upscale" in got:
                    from du_toolkit.core.ai_upscale import upscale

                    ok &= upscale(Image.new("RGB", (40, 30)), 2).size == (80, 60)
                return ok

            checks.append(("AI 준비", ai_ok))
            checks.append(("밈 만들기", lambda: image_ok(lambda: meme_image(photo, {"top": "위", "bottom": "아래", "size": 12}))))

            def tools_ok() -> bool:
                # 도구 패널 파일이 exe에 빠지면 창에 '등록된 도구가 없습니다'가 뜬다(v0.1~v0.3.1 시험판)
                from du_toolkit.gui.tools import all_tools

                names = [t.name for t in all_tools()]
                lines.append(f"      도구 {len(names)}개: " + ", ".join(names))
                return len(names) == EXPECTED_TOOLS

            checks.append(("도구 목록", tools_ok))
            for name, fn in checks:
                ok = fn()
                lines.append(f"{'성공' if ok else '실패'}  {name}")
                code |= 0 if ok else 1
    except Exception:
        lines.append("오류\n" + traceback.format_exc())
        code = 1
    lines.append("결과: " + ("모두 성공" if code == 0 else "실패 있음"))
    log.write_text("\n".join(lines) + "\n", encoding="utf-8")
    if sys.stdout is not None:  # 창 없는 exe에서는 None
        print("\n".join(lines))
    return code
