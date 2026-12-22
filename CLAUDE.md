# Du_Toolkit

회사 문서를 외부 사이트에 올리지 않고 PC 안에서 처리하는 Windows용 PDF·이미지 도구(v2.1부터 [PDF][이미지] 탭).
암호 해제, 병합, 분할, PDF↔이미지 변환부터 시작해 기능을 하나씩 늘려 간다.
개인 업무용이며 GitHub 공개 저장소(Dubitnarae/Du_Toolkit, AGPL-3.0)로 관리한다.
작업 폴더는 `C:\Du_gram\Du_App\Du_Toolkit`(Synology 동기화 폴더). `.venv`는 동기화에서 뺀다.
개발자 표시는 KIM YEONGDO.

v1.x 때 이름은 PDF_Toolkit(2026-12-04 v2.0에서 Du_Toolkit 으로 바꿈). 옛 이름은 `LEGACY_NAME` 한 곳에서 쓰고, 옮기기는
updater(`new_home`·`retire_legacy`: 옛 설치 폴더 → 옆의 Du_Toolkit 폴더), shell(`remove_legacy`), main_window(`migrate_settings`)가 한다.
v1.0~1.2 는 `PDF_Toolkit_v*.zip`만 알아보므로 publish.ps1 이 다리 버전 `dist\PDF_Toolkit_v1.3.0.zip`을 같이 건다.
AI 도구(v2.2): 얼굴 흐림·배경 제거·해상도 올리기, onnxruntime CPU. 모델은 릴리스 `models`(최신 아님 — 자동 업데이트가 releases/latest 를 보므로 반드시 `--latest=false`)에서 처음 쓸 때 받는다. 모델을 바꾸면 `core/ai_common.py` MODELS 의 크기·SHA256도 바꾼다. Real-ESRGAN은 .pth를 별도 환경(torch)에서 ONNX로 변환한 것.

## 명령어

```powershell
uv sync                                   # 의존성 설치
uv run python -m du_toolkit              # GUI 실행
uv run pytest                             # 전체 테스트
uv run pytest tests/test_unlock.py -q     # 특정 테스트
uv run pyinstaller packaging/du_toolkit.spec --noconfirm   # exe 빌드
.\scripts\build.ps1                       # 테스트 → 빌드 → exe 점검(--selftest) → zip·sha256 → 깨짐 검사
.\scripts\publish.ps1                     # push → 태그 → GitHub 릴리스 → 내려받아 대조 (dist\RELEASE_NOTES_v<버전>.md 먼저)
```

- 릴리스: `pyproject.toml` 버전 올리기 → CHANGELOG.md → 커밋 → build.ps1 → 릴리스 노트 → publish.ps1. 태그·제목은 `vX.Y`(0.1.0 → v0.1), 첨부는 `Du_Toolkit_v<버전>.zip`과 `.zip.sha256`(자동 업데이트가 이 이름을 읽는다).
- `Du_Toolkit.exe --selftest`: 기능별로 임시 폴더에서 돌려 본다(결과 `%TEMP%\Du_Toolkit_selftest.txt`, 종료 코드 0/1). 빌드에서 파일이 빠졌는지 잡는 용도.
- 도구를 추가하면 `selftest.py`의 `EXPECTED_TOOLS`도 올린다. 도구는 실행 중에 폴더를 읽어 불러오므로 spec의 `collect_submodules("du_toolkit.gui.tools")`가 없으면 exe에서 빠진다(v0.1~v0.3 공개본이 그랬음).
- spec의 `DROP` 목록으로 쓰지 않는 파일(pymupdf 레이아웃 모델, Qt Quick 등)을 뺀다. 새 기능이 그쪽을 쓰게 되면 목록에서 지운다.

## 기술 스택

- Python 3.12, 패키지 관리는 uv
- GUI: PySide6
- PDF 구조 조작(암호, 병합, 분할, 회전, 쪽 조작): pikepdf
- 이미지 탭: Pillow + pillow-heif(HEIC 열기). 공통은 `core/image_common.py`(열 때 EXIF 방향대로 바로 세움, `save_like`로 원본 형식·EXIF 유지). 크기·글자는 그림 대비 %로 받아 미리보기 축소본과 결과가 같게. 글꼴은 Pretendard Bold → 맑은 고딕 Bold
- 렌더링·편집(이미지 변환, 압축, 워터마크, 쪽 번호, 가리기): PyMuPDF
  - `import pymupdf`로 쓴다. 옛 이름 `import fitz`는 쓰지 않는다.
- Office·한글 → PDF(3단계): pywin32 COM 자동화
- OCR: PyMuPDF 안의 Tesseract + `src/du_toolkit/tessdata`(tessdata_fast kor·eng, Apache-2.0, 커밋 87416418에서 받음). Tesseract 설치는 필요 없다
- 문서 → Markdown(v2.7): 한글·PDF·Word·Excel 은 kordoc(MIT, Node.js), PowerPoint·HTML·CSV 는 MarkItDown(MIT). kordoc 버전은 `packaging/kordoc/package-lock.json`,
  node.exe 버전·해시는 `scripts/prepare_kordoc.ps1` 에 고정. kordoc 실행은 모두 `core/kordoc.py` 로. 한글 탭(v2.9, `core/hangul.py`)의
  generate·to-hwpx·redact 는 파일 하나만 허락하면 실패해서 `sandbox()`(원본을 복사한 빈 임시 폴더만 읽기·쓰기 허락)에서 돌린다. 설치는 동기화 폴더 밖 `%LOCALAPPDATA%\Du_Toolkit_build\kordoc`(node_modules 를 Du_App 에 만들지 않는다), exe 안에는 `du_toolkit\kordoc`
- 테스트: pytest, pytest-qt / 빌드: PyInstaller(onedir)
- 라이선스: 저장소 전체 AGPL-3.0(PyMuPDF가 AGPL). 새 의존성은 추가 전에 라이선스를 확인하고 나에게 먼저 물어본다.

## 폴더 구조

```
src/du_toolkit/
  __main__.py        # GUI 실행 진입점
  shell.py           # 탐색기 보내기·우클릭 메뉴(HKCU)
  core/              # PDF 처리 함수. PySide6 import 금지
    common.py        # 출력 파일명, 쪽 범위 해석, 공통 예외
    unlock.py, merge.py, split.py, images.py, ...
  gui/
    main_window.py   # 왼쪽 도구 목록 + 오른쪽 작업 영역
    file_list.py     # 드래그&드롭 파일 목록
    worker.py        # 백그라운드 실행, 진행률, 취소
    tools/           # 도구별 옵션 패널 (도구 1개 = 파일 1개)
tests/               # conftest.py가 테스트용 PDF를 코드로 생성
packaging/           # PyInstaller spec, 아이콘
scripts/build.ps1
docs/DEVLOG.md       # 개발 로그
samples/             # 수동 테스트용 실제 업무 파일 (.gitignore, 커밋 금지)
```

## 설계 규칙

### core
- `core/`는 화면과 무관한 함수만 둔다. PySide6를 import하지 않는다.
- 함수는 입력 경로와 옵션을 받아 만든 파일의 경로를 돌려준다.
- 진행률은 `progress: Callable[[int, int], None] | None` 콜백으로 알리고, 취소는 `cancel: threading.Event | None`으로 받는다.
- 오류는 `core/common.py`의 `ToolkitError` 하위 예외로 올린다(예: 비밀번호 틀림, PDF 아님, 암호 걸린 입력, 파일 잠김). 메시지는 사용자에게 그대로 보여 줄 한국어 문장으로 쓴다.

### 도구 추가
- 도구 하나 = `core/` 함수 + `gui/tools/` 패널 파일 + `tests/` 테스트 파일.
- 비밀번호나 파일마다 직접 고르는 값(상자·얼굴)이 옵션에 있으면 `Tool(batch=False)`로 작업 묶음에서 뺀다(묶음은 옵션을 설정에 JSON으로 저장).
- 도구 이름은 탭이 달라도 겹치지 않게(`--tool`·우클릭 메뉴가 이름으로 찾음: 이미지 쪽은 '이미지 압축'처럼). `Tool(group="이미지")`로 탭을 정한다.
- 패널 파일은 이름, 분류, 받는 파일 형식, 옵션 위젯, 실행할 core 함수를 선언하고, 메인 창은 등록된 도구를 읽어 목록을 만든다. 메인 창 코드를 고치지 않고 도구를 추가할 수 있어야 한다.

### 파일 처리
- 원본 파일은 절대 덮어쓰지 않는다.
- 출력 파일명은 `원본이름_작업명.pdf`(예: `견적서_암호해제.pdf`). 같은 이름이 있으면 `_1`, `_2`를 붙인다.
- 저장 위치 기본값은 원본과 같은 폴더, 옵션으로 지정 폴더.
- 경로는 `pathlib.Path`로 다루고, 한글과 공백이 든 경로에서 동작해야 한다.
- 결과 파일이 다른 프로그램에서 열려 있어 저장이 안 되면 그 사실을 알려 준다.
- PDF가 아닌 파일(사내 DRM 문서 등)은 "PDF 형식이 아닙니다(DRM 문서일 수 있음)"로 안내하고 건너뛴다.
- 여러 파일을 처리할 때 하나가 실패해도 나머지는 계속하고, 끝에 파일별 성공/실패/사유를 보여 준다.

### 쪽 번호
- 사용자에게는 1부터 보여 준다. 범위 문법은 `1-3,5,8-`(8-는 끝까지).
- 0부터 세는 내부 번호로의 변환은 `core/common.py`의 `parse_page_ranges()` 한 곳에서만 한다.

### 보안
- 비밀번호는 로그, 설정 파일, 오류 메시지, 테스트 출력 어디에도 남기지 않는다.
- 네트워크 통신을 하지 않는다. 예외는 둘뿐: ① 자동 업데이트 — GitHub 릴리스 확인과 내려받기만 하고, PDF 내용이나 파일 정보는 절대 보내지 않는다(2026-12-02 결정).
  ② AI 모델 — 처음 쓸 때 이 저장소 릴리스 `models` 태그에서 모델 파일만 받고 코드에 고정한 SHA256으로 확인한다(`core/ai_common.py`, 2026-12-04 결정). 이미지는 절대 보내지 않는다. 모델은 `%LOCALAPPDATA%\Du_Toolkit\models`, 직접 넣어도 된다.
- kordoc 은 `node --permission`(인터넷·쓰기·다른 프로그램 실행 막힘, 읽기는 kordoc 폴더와 원본만)과 `--ocr-mode off` 로 띄운다(켜면 HuggingFace 에서 OCR 모델을 받으려 함). MarkItDown 은 `convert_local`·`convert_stream`만 쓴다(URL 변환 금지).
- `samples/`의 파일 내용을 저장소의 다른 곳에 복사하거나 테스트 데이터로 커밋하지 않는다.

### 스레드
- PDF 처리는 UI 스레드에서 하지 않는다. `gui/worker.py`의 worker로 실행하고 진행률과 취소를 지원한다.
- PyMuPDF 문서 객체는 스레드끼리 공유하지 않는다. 스레드마다 새로 연다.
- 큰 PDF는 한 쪽씩 처리한다(특히 이미지 렌더링).

### PDF 라이브러리 메모
- 암호 해제: 먼저 비밀번호 없이 열어 보고(권한 암호만 걸린 파일은 이것으로 열림, 권한 제한도 풀어 저장한다), 안 되면 `pikepdf.open(path, password=pw)` 후 `save()`하면 암호 없는 사본이 된다. 틀린 비밀번호는 `pikepdf.PasswordError`.
- 한글 텍스트 삽입(워터마크, 쪽 번호): PDF 기본 폰트에는 한글이 없다. `fontname='korea'`(PyMuPDF 내장 CJK 폰트) 또는 맑은 고딕 TTF를 지정한다.
  - `insert_text(fontname='korea')`는 내장되지 않은 참조 글꼴이라 영문 간격이 넓게 그려지고 `Font('korea').text_length()`로 잰 너비와 어긋난다. 너비를 재서 배치할 때는 `Font('korea')` 객체를 `TextWriter`로 넣고 `subset_fonts()`로 쓴 글자만 남긴다(워터마크 방식).
- 가리기: `add_redact_annot()` 후 `apply_redactions()`로 밑의 글자까지 실제로 지운다. 검은 상자만 덮는 방식은 쓰지 않는다.
- 압축: `Document.rewrite_images()`로 이미지 해상도·품질을 낮추고 정리 옵션으로 저장한다.

### COM 자동화 (3단계)
- 작업 스레드 시작 시 `pythoncom.CoInitialize()`, 끝날 때 `CoUninitialize()`.
- 사용자가 열어 둔 창을 건드리지 않도록 `DispatchEx`로 별도 인스턴스를 쓴다.
- 문서 닫기와 프로그램 종료는 `try/finally`로 반드시 실행한다(좀비 프로세스 방지).
- 한글: 보안 승인 모듈이 `HKCU\Software\HNC\HwpAutomation\Modules`에 등록되어 있는지 확인하고 `RegisterModule("FilePathCheckDLL", "FilePathCheckerModule")`를 호출한다. 없으면 설정 방법을 안내한다.
- Office나 한글이 설치되어 있지 않으면 해당 형식만 "사용 불가"로 표시한다.

## 화면과 코드 스타일

- 메뉴, 버튼, 메시지 등 모든 화면 문구는 한국어.
- 설정(마지막 저장 폴더, 해상도 등)은 `QSettings("Dubitnarae", "Du_Toolkit")`에 저장한다.
- 타입 힌트를 쓰고, 함수에는 한국어로 한 줄 설명을 단다. 주석도 한국어.
- 버전은 `pyproject.toml`의 `version` 한 곳에서만 관리하고, 창 제목과 정보 창은 그 값을 읽는다.
- 정보 창에는 버전, AGPL-3.0 고지, 소스 저장소 링크, 사용 라이브러리와 라이선스를 표시한다.

## 테스트

- core 함수마다 테스트를 쓴다. 테스트용 PDF는 `tests/conftest.py`에서 코드로 만들고, 바이너리 샘플은 커밋하지 않는다.
- 기본 fixture: 일반 3쪽 PDF, AES-256 암호 PDF, 구형 RC4 암호 PDF, 한글 파일명 PDF, 확장자만 .pdf인 가짜 파일.
  - RC4 암호는 `pikepdf.Encryption(..., R=4, aes=False, metadata=False)`로 만든다.
- GUI는 pytest-qt로 창 열림, 파일 목록, worker 완료 신호 정도만 확인한다.
- 작업을 마치기 전에 `uv run pytest`가 통과해야 한다.

## 작업 방식

- 여러 파일에 걸친 변경은 먼저 계획(바꿀 파일, 함수 이름, 화면 구성)을 보여 주고 승인을 받은 뒤 구현한다.
- 한 번에 기능 하나만 다룬다.
- 작업을 마칠 때:
  1. `uv run pytest` 통과 확인
  2. 한국어 커밋 메시지로 커밋 (예: `기능: 암호 해제 추가`, `수정: 한글 파일명 저장 오류`)
  3. `docs/DEVLOG.md` 맨 위에 날짜, 한 일, 남은 문제를 추가
- 규칙이 바뀌면 이 파일(CLAUDE.md)에 반영한다.

## 진행 상황

- [x] 1단계 → v0.1: 골격, 암호 해제, 병합·분할, PDF↔이미지, 첫 exe 빌드
- [x] 2단계 → v0.2: 쪽 정리(썸네일), 암호 설정, 압축
- [x] 3단계 → v0.3·v0.3.1: 워터마크·쪽 번호·서명 이미지·자르기·가리기·문서 정보, Office·한글 → PDF
- [x] 4단계 → v1.0: 탐색기 보내기·우클릭 메뉴 연동 (창 없는 cli.py는 빼기로 함, 2026-12-03)
- [x] (선택) GitHub Actions: .github/workflows/build.yml — push·PR마다 windows-latest에서 build.ps1, zip은 Artifacts(14일). 릴리스 공개는 그대로 publish.ps1
- [x] (선택) OCR → v1.1 (2026-12-03)
- [x] (선택) TXT·EPUB → PDF → v1.2 (2026-12-03)
- [x] 이름 Du_Toolkit → v2.0, PDF·이미지 탭 + 이미지 도구 7개 → v2.1 (2026-12-04)
- [x] AI 이미지 도구 3개 → v2.2 (2026-12-04)
- [x] 멈춤 막기·큰 HEIC 미리보기·결과 열기 → v2.3 (2026-12-18)
- [x] 문서 → Markdown(kordoc + MarkItDown) → v2.7, 자동 OCR·쪽 범위·합치기·결과 복사 → v2.8, [한글] 탭 5개 → v2.9 (2026-12-22)
- [x] 표 → Excel·PDF 비교 → v2.4, 문서 사진 펴기 → v2.5, 작업 묶음·폴더 넣기·움직이는 GIF·OCR 쪽 진행 → v2.6 (2026-12-18, 번역은 안 함)
