"""'문서 여러 개 → Markdown 하나' 도구 패널. AI 채팅에 여러 문서를 한 번에 붙일 때."""

from __future__ import annotations

from du_toolkit.core.markdown import MARKDOWN_EXTENSIONS, combine_markdown
from du_toolkit.gui.tools import Tool
from du_toolkit.gui.tools.to_markdown import MarkdownPanel


class CombinePanel(MarkdownPanel):
    combine = True


def _run(paths, out_dir, options, progress, cancel):
    out, fails = combine_markdown(paths, options["name"], out_dir, progress, cancel, options["pages"], options["auto_ocr"])
    done = len(paths) - len(fails)
    return f"{out}  ({done}개 합침" + (f", 못 바꾼 파일 {len(fails)}개: {' / '.join(fails)}" if fails else "") + ")"


TOOL = Tool(name="문서 여러 개 → Markdown 하나", category="변환", extensions=MARKDOWN_EXTENSIONS, run=_run,
            make_panel=CombinePanel, per_file=False, order=56)
