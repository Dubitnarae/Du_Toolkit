# 개발 로그

## 2026-12-22 — v2.7.1 · v2.8 · v2.9 (고도화 1~9, 10 한글 없이 HWP→PDF 는 뺌)

한 일
- v2.7.1: kordoc 실행에서 --allow-worker 뺌(Node 가 '권한 모델 무력화 가능' 경고). 실행은 core/kordoc.py 한 곳, 권한 옵션 테스트
- v2.8: 글자 없는 PDF 쪽은 core/ocr 로 임시 사본에 OCR 후 kordoc(옵션), 쪽 범위(kordoc 은 '8-' 를 몰라 8-99999), 새 도구 '문서 여러 개 → Markdown 하나'(실패 파일 건너뜀), '결과 복사' 버튼(.md 결과일 때만 보임), 없는 그림 참조 줄(![image](image_001.png)) 삭제
- v2.9: [한글] 탭 5개(core/hangul.py). to-hwpx·generate·redact 는 파일 하나 권한으로는 '문서 처리 중 오류' → kordoc.sandbox(원본을 복사한 빈 임시 폴더만 읽기·쓰기)에서 실행 후 결과를 옮김
  - 비교는 compare --json → 신구대조표 .md(같은 모양 표는 바뀐 칸만), 표기 검사는 lint --json(findings·munche·slop·logic·budget 같은 모양) → 표 .md
  - 가리기: 가릴 것이 없으면 kordoc 이 파일을 안 만듦 → 안내 오류. 법정 방식으로 일부만 가림(010-●●●●-5678). 인명·주소는 규칙만(모델·onnxruntime 안 넣음)
  - 암호 걸린 HWP 는 '한글에서 암호를 푼 뒤' 안내(비밀번호 입력은 안 받음)
- HWP 견본은 pyhwp 저장소 시험 파일로 로컬에서만 확인(커밋 안 함): sample-5017.hwp → HWPX 변환 후 글 454자 같음, 암호 HWP 안내 확인
- 세 버전 모두 build·exe selftest(도구 38개, 한글 점검 포함)·RELEASE OK·이 PC 설치본 해시 대조·selftest 성공

남은 문제
- 실제 업무 HWP·복잡한 표 PDF 확인 대기, 화면(한글 탭·결과 복사 버튼·가리기 체크 상자 배치) 실제 확인 대기
- 표 비교의 'N행'은 kordoc 이 머리행을 세는 방식에 따라 1 차이가 날 수 있음
- 생성 서식 중 기관 전용(업무보고·서울방침·광진구)과 견본 HWPX(--template)·기관팩은 넣지 않음

## 2026-12-22 — 문서 → Markdown (v2.7.0, 커밋 701f227)

한 일
- 사용자 결정: 한글·PDF·Word·Excel 은 kordoc, PowerPoint·HTML·CSV 는 MarkItDown 으로 나눠 씀(MarkItDown 은 HWP 미지원·PDF 표 약함, kordoc 은 PPTX 미지원)
- kordoc 4.26.3(MIT): 선택 부품(onnxruntime-node 294MB 등 OCR·AI)은 빼고 npm ci → node_modules 44MB(소스맵 지움). node.exe 26.12.1(105MB, 공식 zip 해시 고정)
- 인터넷 차단: kordoc 은 OCR·수식·개인정보 모델을 HuggingFace 에서 받는 코드가 있음 → `node --permission`(--allow-net 없음, 쓰기 없음, 읽기는 kordoc 폴더+원본만) + `--ocr-mode off`. 테스트가 같은 옵션의 fetch 가 ERR_ACCESS_DENIED 인지 확인
- node_modules 는 동기화 폴더 밖 %LOCALAPPDATA%\Du_Toolkit_build\kordoc(prepare_kordoc.ps1, build.ps1 이 부름)
- MarkItDown: CSV 의 CP949 를 잘못 알아봐 깨짐 → read_text 로 먼저 풀어 utf-8 로 넘김. 가짜 pptx 를 글자 파일로 읽어 버려 zip 인지 먼저 확인
- zip 130MB → 185MB. exe selftest '문서→Markdown'(CSV·PDF) 성공

남은 문제
- 실제 업무 HWP(5.x)·복잡한 표 PDF·DOCX 로 확인 안 함(이 노트북에 HWP 없음)
- 시간 제한 10분 고정, 진행률은 파일 단위
- kordoc 을 바꿀 때는 packaging/kordoc 의 버전·잠금 파일을 고치고 권한 옵션으로 다시 시험

## 2026-12-18 — 작업 묶음·폴더 넣기·움직이는 GIF·OCR 쪽 진행 → v2.6

한 일
- G gui/tools/batch.py: 세 번째 탭 '묶음'. 단계 추가 = 고른 도구의 옵션 패널을 대화상자로 띄워 options() 저장, QSettings batch/recipes 에 JSON. run_chain: 중간은 임시 폴더, 마지막만 저장 폴더(없으면 원본 폴더), 결과가 폴더인 도구는 마지막 단계만. Tool.batch=False: 암호 해제·암호 설정·가리기·얼굴 흐림(+ per_file=False 도구는 자동 제외)
- 폴더 넣기: file_list._expand(rglob, 이름순), '폴더 추가…' 버튼
- GIF: image_common.edit_image — 움직이는 GIF면 프레임마다 fn, duration·loop 유지(disposal=2). 크기·자르기·회전·워터마크·밈·압축이 씀, 형식 변환·AI·문서 펴기는 첫 장
- Tool.unit + Worker.status → 진행 막대 '%p%   파일: 3/12쪽'(OCR)
- 이 PC 설치본 v2.6.0 교체·selftest 성공. 2026-12-18 고도화 결정 항목 전부 끝

남은 문제
- 확인 대기: 작업 묶음 실제 화면(단계 추가 대화상자 크기), 폴더 통째 넣기 끌어 놓기(실제 마우스), 큰 폴더는 펼치는 동안 멈춤(shortcut)
- GIF 압축은 다시 최적화만(색 수 줄이기 없음)이라 안 줄면 저장 안 함

## 2026-12-18 — 문서 사진 펴기 → v2.5

한 일
- F core/doc_scan.py: 1000px로 줄여 Canny→윤곽→네 꼭짓점(넓이 20% 이상·볼록) → 원근 펴기, 가장자리 0.5% 잘라 바닥색 줄 없앰, 흑백은 adaptiveThreshold. PDF는 긴 쪽이 A4가 되게 resolution 지정
- opencv-python-headless(Apache-2.0) 추가, 동영상용 FFmpeg DLL(41MB)은 spec DROP. zip 105MB → 136MB
- 테스트가 드물게(약 1/6) `Fatal Python error: Aborted`로 죽던 문제: 늘 test_single_instance::test_send_reaches_receiver 에서. pytest-qt Qt 로그 가로채기를 끄니(--no-qt-log) 10번 연속 통과 → pyproject addopts. 실제 프로그램엔 메시지 처리기가 없음
- 덤으로 QThread finished 받은 뒤 wait() 하고 놓기(작업·미리보기·썸네일)

남은 문제
- 실제 휴대폰 문서 사진으로 확인 대기(바닥과 종이 색이 비슷하면 못 찾음 → 안내 문구)
- 모서리를 손으로 옮기는 기능은 없음

## 2026-12-18 — 표 → Excel, PDF 비교 → v2.4

한 일
- D core/tables.py: page.find_tables → openpyxl(MIT, et-xmlfile MIT) 표마다 시트 / CSV는 utf-8-sig·표 사이 빈 줄. 숫자 모양만 숫자로(앞 0·15자리 넘는 번호는 글자)
- E core/compare.py: 문서 전체 낱말을 difflib 로 비교, 바뀐 낱말 자리에 반투명 상자를 쪽 내용으로 그린 뒤 show_pdf_page 로 옛·새 쪽을 나란히(주석은 show_pdf_page 에서 사라짐)
- 고침: 결과 뒤 '  (설명)'이 붙는 도구도 결과 열기, 이미지 미리보기 스레드 종료 대기
- 이 PC 설치본 v2.4.0 교체·selftest 성공

남은 문제
- 선 없는 표는 칸이 어긋날 수 있음(실제 업무 PDF 확인 대기)
- 비교는 낱말 수 제곱 시간(shortcut 주석), 수백 쪽 문서는 느릴 수 있음. 쪽은 번호끼리 나란히 놓으므로 쪽이 밀리면 짝이 어긋나 보임(색칠은 맞음)

## 2026-12-18 — 멈춤 막기·결과 열기 → v2.3

한 일
- 사용자 결정(2026-12-18): 고도화 A~G+기타 전부 진행, PDF 번역은 하지 않음. A~C 를 v2.3 으로
- A office.py: 띄운 직후 새로 생긴 프로세스 번호를 기억(_Watchdog, tasklist), 5분(TIMEOUT_SEC) 넘거나 취소면 그것만 끝냄 → 멈춘 COM 호출이 오류로 풀림. PowerPoint는 `파일::틀린암호::`. 변환 함수가 app 을 인자로 받게 바꿈
- B image_preview: 원본 디코딩(_make_thumb)을 PathJob 으로, 그동안 "이미지를 여는 중…"
- C 메인 창 '결과 열기'·'폴더 열기'(explorer /select), 마지막 성공 결과 기준
- 이 PC 설치본 v2.3.0 교체·대조·selftest 성공

남은 문제
- 실제 Office·한글에서 시간 제한·암호 pptx 동작은 회사 PC 확인 대기(이 PC엔 없음)
- PowerPoint를 사용자가 열어 둔 상태면 같은 인스턴스를 쓰므로 시간 제한이 와도 끄지 않음(그대로 기다림)

## 2026-12-04 — 미리보기 크게, 새 아이콘 → v2.2.1

한 일
- preview.py: 고정 300px → 최소 300px·칸에 맞춰 늘어남(QSizePolicy Ignored, resizeEvent에서 다시 맞춤), 그리는 해상도 900px. 패널 11곳 미리보기 stretch 2, 메인 창은 미리보기 있는 도구일 때 옵션 칸 stretch 6
- make_icon.py: 문서+사진 카드, 크기 7개(16~256)를 따로 그려 Pillow로 ICO 하나에

남은 문제
- 미리보기가 커져 큰 HEIC 첫 디코딩·워터마크 다시 그리기가 조금 더 무거움(900px)

## 2026-12-04 — AI 이미지 도구 3개 → v2.2

한 일
- 사용자 결정: 세 기능 모두, 모델은 처음 쓸 때 내려받기(B). 받는 곳은 이 저장소 릴리스 `models`(최신 아님), SHA256은 코드에 고정
- core/ai_common.py(onnxruntime 세션 캐시, 내려받기·취소·오프라인 안내), ai_face.py(YuNet 640 고정 입력 — 해석 직접, 큰 사진은 2560px 이하로 줄여 640 조각 겹쳐 한 번 더), ai_background.py(ISNet 1024, rembg 전처리), ai_upscale.py(SRVGGNetCompact x4, 256 조각+16 겹침, 2배는 4배를 줄임, 6400만 화소 한도)
- Real-ESRGAN .pth → ONNX 변환은 작업 폴더의 별도 torch 환경에서(가중치 strict 로드, torch와 차이 3e-6)
- 첫 그림 계산 스레드 image_preview.PathJob, BoxPreview.clicked(누르기)
- 실제 모델이 필요한 테스트는 받아 둔 PC에서만(conftest.need_model), Actions에서는 건너뜀
- 확인: 공개 단체 셀카 사진에서 얼굴 153개(조각 없이는 55개), 배경 제거·4배 확대 결과 눈으로 확인

남은 문제
- 단체 사진 맨 뒤의 아주 작은 얼굴(10px 안팎)은 놓침 → 끌어서 상자 추가로
- 배경 제거 모델 170MB라 첫 실행 때 받는 시간(이 PC 16초), 해상도 올리기는 CPU라 1000×750에 약 15~20초
- 확인 대기: 미리보기에서 실제 마우스로 얼굴 누르기·끌기, 회사 PC에서 모델 받기(사내망 차단 여부)

## 2026-12-04 — PDF·이미지 탭, 이미지 도구 7개 → v2.1

한 일
- 계획 승인(Pillow·pillow-heif 추가, 자르기는 숫자+마우스 둘 다). 단계마다 커밋: ①탭 ②공통+압축 ③크기·형식 ④회전·자르기 ⑤워터마크·밈
- Tool.group + 메인 창 QTabBar(마지막 탭 기억, select_tool·파일로 탭 자동 선택). 이름 겹침 피하려고 '이미지 압축'·'이미지 자르기'·'이미지 워터마크'
- core/image_common.py: 열 때 exif_transpose(방향 태그는 지움), save_like 로 원본 형식·EXIF·ICC 유지, HEIC은 JPG로 저장
- gui/image_preview.py: BoxPreview(가리기에서 preview.py 로 옮김)를 상속, 300px 축소본에 저장과 같은 함수를 적용
- selftest 이미지 점검 8개(HEIC 열기 포함), 도구 24개

남은 문제
- 확인 대기: 자르기 미리보기에서 실제 마우스로 끌기, 회사 PC(Pretendard 없음 → 맑은 고딕 Bold)에서 글꼴 모양
- 미리보기 원본 디코딩은 화면 스레드(큰 HEIC은 잠깐 멈춤, shortcut 주석)
- 애니메이션 GIF는 받지 않음

## 2026-12-04 — 이름 바꾸기 PDF_Toolkit → Du_Toolkit (v1.3 다리, v2.0)

한 일
- 사용자 결정: iLoveIMG 같은 이미지 도구를 넣으며 이름을 Du_Toolkit 으로, PDF·이미지는 탭으로 나눔. 순서는 이름 먼저, AI 기능은 나중에
- v1.3(옛 이름): 업데이트가 `PDF_Toolkit_v*`·`Du_Toolkit_v*` zip을 모두 알아보고 높은 버전을 고름, zip 안 앱 폴더도 둘 다
- v2.0: 패키지 du_toolkit, exe·zip·설정·저장소 이름 바꿈. 옛 설치 폴더 이름이 PDF_Toolkit 이면 옆 Du_Toolkit 폴더에 깔고 옛 프로그램 파일은 백업으로(사용자 파일은 둠), 옛 설정·우클릭·보내기 메뉴를 새 이름으로 옮김, %LOCALAPPDATA%\PDF_Toolkit 임시 폴더 정리
- v1.0~1.2 는 새 이름 zip을 못 알아봐서 v2.0 릴리스에 다리 zip(v1.3)을 같이 검

남은 문제
- 다리 zip은 v1.x 설치본이 다 넘어오면 dist 에서 지움(publish.ps1 shortcut)

## 2026-12-03 — TXT·EPUB → PDF → v1.2

한 일
- 계획 승인. core/ebook.py: TXT는 utf-8-sig → cp949 순으로 읽어 UTF-8로 넘김(메모장 ANSI 한글이 MuPDF에서 깨지던 문제), EPUB는 그대로, Document.layout(A4, 글자 크기) → convert_to_pdf. 한글은 MuPDF 안의 Droid Sans Fallback
- gui/tools/ebook_to_pdf.py(변환 분류, 글자 크기 기억), selftest TXT→PDF(도구 17개), 테스트 5개
- 4단계 선택 항목까지 모두 끝

남은 문제
- DRM 걸린 전자책은 열 수 없음(안내만)
- TXT는 고정폭 글꼴(Nimbus Mono)·한글 대체 글꼴로 나와 모양은 단순함

## 2026-12-03 — OCR → v1.1

한 일
- 계획 승인: Tesseract 설치 안내 대신 PyMuPDF 안의 Tesseract + tessdata_fast kor·eng(5.7MB, Apache-2.0)를 src/pdf_toolkit/tessdata 에 포함. fast·기본·best 데이터를 비교했는데 인식 차이가 거의 없어 fast
- core/ocr.py: 글자 없는 쪽만 get_textpage_ocr(300dpi) → 낱말을 TextWriter(render_mode=3, 'korea' 글꼴, 낱말 폭에 맞춘 크기)로 덮음. OCR 좌표는 회전 전 기준이라 rotation_matrix로 바꿔 씀(90° 회전 쪽 위치 확인), subset_fonts
- gui/tools/ocr.py(변환 분류), selftest에 OCR 점검(도구 16개), spec datas에 tessdata
- Actions Node 20 경고 해결(checkout@v7·upload-artifact@v7·setup-uv@v10.4.2)

남은 문제
- 실제 스캔 업무 문서로 인식 품질 확인 대기(숫자 뒤 '원'을 '8'로 읽는 등 오차 있음)
- 인식은 쪽마다 1~3초 — 100쪽이면 수 분

## 2026-12-03 — GitHub Actions 자동 빌드, 프로필 README

한 일
- 프로필 README(Dubitnarae/Dubitnarae)에 PDF_Toolkit 행, Qt·PyMuPDF·pikepdf·uv·GitHub Actions 배지
- .github/workflows/build.yml: main push·PR·수동 실행 때 windows-latest에서 uv sync --locked → scriptsuild.ps1(테스트·exe·selftest·zip 검사), zip·sha256을 Artifacts로. 첫 실행 성공(2분 21초, 테스트 168개, 도구 15개)
- README에 build 배지

남은 문제
- (해결) Node 20 폐지 경고 → checkout@v7·upload-artifact@v7·setup-uv@v10.4.2(모두 node24)
- 릴리스는 Actions가 아니라 publish.ps1(내려받아 대조까지 하므로)

## 2026-12-03 — 4단계 탐색기 연동 → v1.0

한 일
- 계획 승인: 창 없는 cli.py는 빼고(도구마다 옵션 화면이 필요), 우클릭하면 도구가 골라진 창이 열리게
- 4-A 실행 인자 `[--tool 이름] 파일…` → open_args() (25ee94c)
- 4-B gui/single_instance.py: 잠금 파일을 먼저 잡은 프로세스가 QLocalServer로 받고, 나머지는 인자를 넘기고 끝남. 4개 동시 실행 → 창 1개에 4개 파일 확인 (02f19dc)
- 4-C·4-D shell.py + 설정 메뉴: 보내기 바로가기, HKCU\Software\Classes\SystemFileAssociations\<확장자>\shell\PDF_Toolkit 하위 메뉴(MultiSelectModel=Player). exe는 시작할 때 등록돼 있으면 경로·도구 목록을 새로 씀 (7f8ba1e)
- 등록된 명령을 그대로 실행해 '암호 해제'가 골라진 창 확인(한글·공백 경로)

남은 문제
- 실제 탐색기 우클릭·보내기는 마우스 시험 금지라 사용자 확인 대기
- 우클릭으로 여러 파일을 고르면 프로세스가 동시에 떠 목록 순서가 섞일 수 있음 → 병합 순서가 중요하면 보내기 메뉴 사용
- 앱 폴더를 지우기 전에 설정에서 두 메뉴를 꺼야 레지스트리·바로가기가 안 남음

## 2026-12-03 — v0.3.1 릴리스 (문서 → PDF, 도구 누락 수정)

한 일
- 회사 PC에서 사용자 확인("되는거 확인했어") → 3단계 완료 표시, publish.ps1로 공개

남은 문제
- 확인 대기(예전부터): 쪽 정리 끌어 순서 바꾸기, 가리기 끌어 상자 그리기
- 다음: 4단계(탐색기 연동) — 계획 먼저

## 2026-12-03 — 수정: exe에 도구가 하나도 없던 문제

한 일
- 회사 PC 시험에서 '아직 등록된 도구가 없습니다' 발견. 도구는 all_tools()가 실행 중에 gui/tools 폴더를 읽어 불러오므로 PyInstaller가 도구 파일을 exe에 넣지 않았음. 공개한 v0.3.0 zip에도 도구 모듈 0개(확인) — v0.1부터 공개본은 모두 같은 문제였던 것으로 보임
- spec: hiddenimports=collect_submodules("pdf_toolkit.gui.tools")
- --selftest에 '도구 목록' 추가(EXPECTED_TOOLS = 15, 도구를 늘리면 같이 올림). 이전 점검은 core만 돌려서 못 잡았음
- 다시 빌드: exe 점검 도구 15개 성공

남은 문제
- 공개된 v0.1~v0.3 사용자는 도구가 없어 쓸 수 없는 상태. 자동 업데이트 확인은 메인 창에서 되므로 v0.3.1을 올리면 받을 수 있음

## 2026-12-02 — 3-B 문서 → PDF (시험판 v0.3.1, 릴리스 전)

한 일
- 계획 승인(②: 릴리스 전에 시험용 zip을 Office·한글이 있는 PC에서 먼저 확인), pywin32 추가 승인
- core/office.py: office_to_pdf() — 확장자로 Word·Excel·PowerPoint·한글을 골라 DispatchEx로 띄워 PDF 저장, 닫기·종료는 try/finally. 설치 여부는 레지스트리(ProgID\CLSID)로만 확인. 매크로 끔, 암호 문서는 틀린 비밀번호를 넘겨 바로 실패하게(Word·Excel). '원본_PDF.pdf'
- PowerPoint는 인스턴스가 하나라 사용자가 열어 둔 발표 자료가 있으면 끄지 않음
- 한글: HKCU\Software\HNC\HwpAutomation\Modules 의 FilePathCheckerModule 확인, 없으면 등록 방법 안내
- gui/tools/office_to_pdf.py: 프로그램별 사용 가능 표시, Excel 전체/활성 시트
- 가짜 COM 객체 테스트 19개(오류가 나도 Close·Quit 불림) → 전체 162개 통과, exe --selftest 성공(pywin32 DLL 포함 확인)
- 이 PC에는 Office·한글이 없어 실제 변환은 못 함

남은 문제
- 실제 PC 시험 대기: 형식별 변환, 변환 뒤 WINWORD·EXCEL·POWERPNT·Hwp.exe 안 남는지, 암호 문서, 열어 둔 창 그대로인지
- 암호 걸린 pptx·hwp는 비밀번호 창이 뜰 수 있음, 한글 메시지 상자 자동 닫기는 안 넣음(멈추면 SetMessageBoxMode 검토)
- 변환이 멈췄을 때 시간 제한·강제 종료는 없음
- 시험 통과 후: CLAUDE.md·PLAN.md 3단계 완료 표시 → publish.ps1 로 v0.3.1 릴리스

## 2026-12-02 — v0.3 릴리스 (3-A 편집 기능)

한 일
- 사용자 결정: 3-B(Office·한글 → PDF)를 기다리지 않고 편집 기능 6가지로 v0.3 먼저 릴리스
- build.ps1: --selftest 14가지 성공, zip 245개 파일 원본과 같음
- 한글·공백 경로에 풀어 --selftest 종료 코드 0, 파일 속성 0.3.0·KIM YEONGDO, 창 제목 v0.3.0, 닫은 뒤 프로세스 0
- publish.ps1: 태그 v0.3, 릴리스 첨부 2개 내려받아 대조 통과

남은 문제
- v0.2.1 → v0.3 자동 업데이트 실제 교체는 이번에 다시 시험하지 않음(v0.2.1에서 같은 코드로 확인함)
- 확인 대기: 쪽 정리 끌어 순서 바꾸기, 가리기 끌어 상자 그리기(실제 마우스)
- 다음: 3-B Office·한글 → PDF (계획 먼저)

## 2026-12-02 — 3-A-6 가리기 (3-A 끝)

한 일
- core/redact.py: redact_pdf() — 검색어(줄마다 하나, 영문 대소문자 무시)와 상자(보이는 쪽의 0~1 비율)를 add_redact_annot → apply_redactions로 실제로 지움(그림은 겹친 픽셀만, 닿은 선 제거). 지울 곳이 없으면 저장하지 않음. '원본_가리기.pdf'
- 검색 결과는 회전 전 좌표라 그대로, 상자는 보이는 화면 좌표라 derotation_matrix로 바꿈(실험 확인)
- 쪽 밖(문서 정보·책갈피·주석·양식 칸)에 검색어가 남으면 결과에 경고(고치지는 않음)
- gui/preview.py: draw가 (쪽, 알림 문구)를 돌려주면 noted 신호로 알림 — 가리기의 '지울 곳: N곳 (M쪽)'
- gui/tools/redact.py: 미리보기에서 끌어 상자 그리기(QRubberBand), 마지막 상자 빼기·모두 빼기, 미리보기도 실제로 지운 결과. 검색어는 설정에 저장하지 않음
- --selftest에 가리기 추가, 테스트 9개(한글 검색어, 회전 0·90·270 상자, 그림 픽셀, 쪽 밖 경고, 가짜 마우스로 끌기) → 전체 143개 통과
- PLAN.md 3단계 '편집 기능' 완료 표시

남은 문제
- 끌어서 상자 그리기는 실제 마우스 시험을 안 함(규칙상) — 사용자 확인 필요
- 쪽 밖에 남은 검색어는 알리기만 함. 스캔 문서는 글자 검색이 안 되므로 상자로만 가림(OCR은 4단계 선택)
- 다음: v0.3 빌드 전에 3-B(Office·한글 → PDF)를 할지 사용자에게 묻기

## 2026-12-02 — 3-A-5 자르기

한 일
- core/crop.py: crop_pdf() — 보이는 쪽 기준 위·아래·왼쪽·오른쪽 여백(mm)을 CropBox로 잘라 냄, 자를 쪽 범위. 남는 부분이 10mm보다 작으면 'N쪽: 잘라 낼 여백이 너무 큽니다'. '원본_자르기.pdf'
- 회전된 쪽은 derotation_matrix로, 이미 잘린 쪽은 지금 쪽 상자 시작점만큼 옮겨서 맞춤(실험으로 확인)
- gui/tools/crop.py: 미리보기에 잘려 나갈 부분을 회색으로, 자를 선을 빨갛게(메모리에서만 그림). '잘린 부분은 파일 안에 남음, 지우려면 가리기' 안내
- --selftest에 자르기 추가, 테스트 8개(회전 4가지, 이미 잘린 쪽, 범위, 오류, 창) → 전체 134개 통과

남은 문제
- 단어 좌표는 회전 전 기준이라 테스트에서 clip=page.rect로 거르면 틀림(기본 추출이 쪽 상자 안만 뽑음)
- 잘린 부분의 내용은 남음(의도). 여백 자동 찾기(흰 여백 감지)는 필요하면 나중에

## 2026-12-02 — 3-A-4 서명·도장

한 일
- core/stamp.py: add_stamp() — 이미지(투명 배경 유지)를 9곳 중 한 곳에, 너비(mm)·가장자리 여백(mm), 넣을 쪽(첫 쪽·끝 쪽·전체·범위 지정). '원본_서명.pdf'
- 워터마크의 make_stamp(이미지, 진하기 100)와 회전 쪽 배치 방식을 그대로 씀. 이미지 오류 문구를 '이미지를 고르세요'·'이미지를 읽을 수 없습니다'로 일반화
- gui/tools/stamp.py: '범위 지정'일 때만 범위 칸 켜짐, 범위 말고는 마지막 값 기억, 미리보기
- 테스트 7개(자리·크기 mm 확인, 투명 부분 흰색, 90·270° 쪽, 넣을 쪽 4가지) → 전체 126개 통과

남은 문제
- 위치는 9곳 + 여백으로만 정함. 미리보기에서 끌어 놓는 방식은 필요하면 나중에

## 2026-12-02 — 3-A-3 워터마크

한 일
- core/watermark.py: add_watermark() — 텍스트(한글은 'korea' 글꼴, 크기·색 4가지) 또는 이미지(쪽 너비의 %), 진하기(%), 각도(양수=시계 반대), 가운데/바둑판(줄마다 반 칸 밀기), 넣을 쪽. '원본_워터마크.pdf'
- 워터마크를 1쪽짜리 PDF로 한 번 만들어 show_pdf_page로 찍음(같은 개체 재사용). 회전된 쪽은 자리를 derotation_matrix로 바꾸고 각도에 쪽 회전을 더함(0·90·180·270 실험으로 확인)
- 이미지 진하기는 알파 채널에 곱함(원래 투명한 부분은 그대로)
- 결과를 그림으로 뽑아 확인하다 찾음: fontname='korea'는 참조 글꼴이라 영문이 넓게 그려져 끝이 잘림 → Font('korea')를 TextWriter로 넣고 subset_fonts()(워터마크 1개 약 9KB). 바둑판 간격은 돌린 상자의 긴 변 × 0.15
- gui/tools/watermark.py: 종류에 따라 칸 켜고 끄기, 범위 말고는 마지막 값 기억, 미리보기
- --selftest에 워터마크 추가, 테스트 7개 → 전체 119개 통과

남은 문제
- 글자는 한 줄만. 큰 이미지(수천 px)는 진하기 계산에 1초쯤 걸릴 수 있음(미리보기 포함)

## 2026-12-02 — 3-A-2 쪽 번호, 첫 쪽 미리보기

한 일
- core/page_numbers.py: add_page_numbers() — 위치 6곳, 형식 '1'·'- 1 -'·'1 / 10', 시작 번호, 크기(pt), 여백(mm), 넣을 쪽(비우면 전체). 번호는 고른 쪽에 차례로(범위 '2-'면 2쪽이 1). 회전된 쪽도 보이는 화면 기준 자리에 바로 선 글자로. '원본_쪽번호.pdf'
- gui/preview.py: PagePreview — 옵션이 바뀌면 0.3초 뒤 백그라운드에서 문서를 새로 열어 core 함수를 메모리에서 적용해 그림(저장 결과와 같음). 쪽 범위 오류 등은 미리보기 자리에 문구로. 다음 편집 도구도 이것을 씀
- gui/tools/page_numbers.py: 범위 말고는 마지막 값을 기억
- --selftest에 쪽 번호 추가, 테스트 13개(회전 0·90·180·270 × 위치 2) → 전체 112개 통과

남은 문제
- 글꼴은 PDF 기본 글꼴(helv) — 숫자·기호만 넣으므로. 한글 형식('1쪽')이 필요하면 'korea'로 바꾼다

## 2026-12-02 — 3-A-1 문서 정보

한 일
- core/metadata.py: read_metadata()·write_metadata() — 제목·작성자·주제·키워드·만든 프로그램·PDF 변환기를 고치거나(빈 값은 지움, 손대지 않은 항목은 그대로) 문서 정보와 XMP를 모두 지움. XMP가 있으면 바뀐 값에 맞춰 옛 값이 남지 않게 함. '원본_정보수정.pdf'
- gui/tools/metadata.py: 첫 번째 PDF의 정보와 만든·고친 날짜 표시, '모두 지우기'(기본) / '고친 항목만 바꾸기'. 여러 파일이면 고친 칸만 모든 파일에 들어감
- --selftest에 문서 정보 추가, 테스트 6개 → 전체 99개 통과

남은 문제
- 쪽마다 붙은 정보(PieceInfo 등)와 첨부 파일은 건드리지 않음. 필요하면 나중에

## 2026-12-02 — v0.2 릴리스, 업데이트 버그 수정(v0.2.1)

한 일
- v0.2 빌드·게시(--selftest 8가지 성공, 창 제목 v0.2.0, 닫은 뒤 프로세스 없음)
- v0.1 → v0.2 자동 업데이트를 창 메시지(Enter)로 시험: 내려받고 풀기까지 되지만 설치를 시작하지 않음
- 원인: QProgressDialog는 close()할 때도 canceled를 내보내 on_ready가 '취소됨'으로 보고 멈춤. 닫기 전에 canceled 연결을 끊음 + 설치 흐름 테스트(고치기 전 코드에서 실패 확인) → 전체 93개 통과
- v0.2.1 릴리스
- 실제 교체 시험: v0.2.1 사본의 버전 표시만 0.2.0으로 바꿔 실행 → GitHub v0.2.1 내려받기·설치·다시 열기까지 성공(창 제목 v0.2.1, 프로세스 남지 않음)

남은 문제
- v0.1·v0.2 설치본은 자동 업데이트가 안 되므로 v0.2.1 zip을 직접 받아 덮어써야 함
- DataLab·XRD 도우미의 업데이트 코드에 같은 줄(dlg.close() 뒤 cancelled 확인)이 있음 — 같은 버그일 가능성

## 2026-12-02 — 2-C 쪽 정리

한 일
- core/organize.py: organize_pages() — [(원래 쪽, 회전)] 순서대로 새 파일. 뺀 쪽은 삭제, '원본_쪽정리.pdf' 또는 '원본_추출.pdf'. 같은 쪽 두 번은 막음(pikepdf가 한 객체를 같이 써서 회전이 겹침)
- gui/tools/organize.py: 목록의 첫 번째 PDF를 썸네일 격자로(백그라운드 QThread가 한 쪽씩 그림), 왼쪽·오른쪽 90°, 삭제, 처음 상태로, 끌어서 순서 변경, '선택한 쪽만 저장(추출)'
- OptionsPanel.set_files() 연결 고리 + 메인 창이 목록 변화를 모아 알림(다른 도구는 영향 없음)
- 아이콘 보기는 끌면 자리만 바뀌어서 목록 보기를 가로로 감아 씀
- 테스트 4개 추가(120쪽 썸네일 포함) → 전체 92개 통과

남은 문제
- 끌어서 순서 바꾸기는 실제 마우스 시험을 하지 않음(규칙상) — 사용자 확인 필요

## 2026-12-02 — 2-B 압축

한 일
- core/compress.py: compress_pdf() — 강(100dpi·품질 50)/중(150·70)/약(200·85), rewrite_images 후 garbage=4·deflate 저장. 임시 파일로 만들어 원본보다 작을 때만 '원본_압축.pdf'로, 아니면 용량을 알리고 저장하지 않음
- gui/tools/compress.py: 강도 선택(기억), 결과 로그에 '1.2MB → 0.4MB, 67% 감소' (worker는 그대로, 결과 문구에 붙임)
- 테스트 4개 추가 → 전체 88개 통과

남은 문제
- rewrite_images 한 번에 처리해 쪽 단위 진행률은 없음. 큰 스캔 PDF에서 오래 걸리면 쪽 단위로 바꾼다

## 2026-12-02 — 2-A 암호 설정

한 일
- core/protect.py: protect_pdf() — AES-256(R=6) 열기 암호, 권한 암호는 선택(비우면 열기 암호와 같게). 열기 암호가 걸린 입력은 '먼저 암호 해제' 안내. '원본_암호설정.pdf'
- gui/tools/protect.py: 열기 암호·확인 입력·권한 암호, 보기, 두 입력이 다르면 그 파일을 실패로 알림. 비밀번호는 저장·기록 안 함
- 테스트 6개 추가 → 전체 84개 통과

남은 문제
- 없음

## 2026-12-02 — 1-E 첫 빌드, v0.1 릴리스

한 일
- updater.py: 자동 업데이트(XRD 도우미 것을 옮겨 GitHub 출처만 남김). 시작할 때 조용히 확인, 도움말 > 업데이트 확인. zip SHA256이 맞을 때만 설치, 프로그램 파일만 교체하고 실패하면 되돌림
- __main__.py: `--apply-update`(업데이트 설치), `--selftest`(4가지 기능 점검) 모드
- packaging/pdf_toolkit.spec: onedir, 콘솔 없음, 아이콘(make_icon.py로 그림), 파일 속성 버전·개발자, copy_metadata로 버전 표시
- 쓰지 않는 파일 빼기(pymupdf 레이아웃 모델·개발용 파일, numpy, Qt Quick/Qml/Pdf, 소프트웨어 OpenGL): 271MB → 148MB, zip 130MB → 63MB
- scripts/build.ps1(테스트 → 빌드 → exe 점검 → zip·sha256 → 깨짐 검사), publish.ps1, verify_release.ps1(다른 앱과 같은 파일)
- .gitignore의 `*.spec`에 이 spec만 예외, CHANGELOG.md, README에 내려받기·업데이트 안내
- 테스트 11개 추가(업데이트 9개, 메뉴, 점검 모드) → 전체 78개 통과

exe 점검 순서 (빌드할 때마다)
1. `.\scripts\build.ps1` — 안에서 `PDF_Toolkit.exe --selftest`가 돌고 결과 5줄이 모두 '성공'이어야 함
2. zip을 다른 폴더(한글·공백 든 경로)에 풀고 `PDF_Toolkit.exe --selftest` 종료 코드 0 확인
3. 그냥 실행 → 창 제목이 `PDF_Toolkit v<버전>`(0.0.0이면 copy_metadata 빠짐), 파일 속성 > 자세히에 버전·KIM YEONGDO
4. 창을 닫으면 프로세스가 남지 않는지

남은 문제
- samples/ 실제 업무 파일 점검은 사용자 결정으로 건너뜀(테스트 PDF와 --selftest로만 확인). 실제로 쓰다가 문제가 나오면 고친다
- 자동 업데이트의 실제 교체는 v0.2가 나와야 v0.1 → v0.2로 확인 가능
- 코드 서명 전이라 처음 실행 때 SmartScreen 경고가 뜰 수 있음

## 2026-12-02 — 1-D PDF↔이미지

한 일
- core/images.py: pdf_to_images() — PNG/JPG(품질 90), 150/200/300 dpi, 쪽 범위(비우면 전체, 겹친 쪽은 한 번만). 한 쪽씩 그리고 바로 버림, 쪽 단위 진행률. '원본_이미지\p001.png'(1000쪽 넘으면 자릿수 늘림)
- core/images.py: images_to_pdf() — 목록 순서대로, '이미지 크기 그대로' 또는 'A4에 맞춤'(비율 유지, 가로 이미지는 가로 A4, 여백 없음), 여러 쪽 TIFF는 쪽마다, 결과 이름 지정(비우면 '첫파일_PDF.pdf'), 깨진 이미지는 이름과 함께 오류
- core/common.py: open_doc() — PyMuPDF로 열 때 암호·PDF 아님 오류를 pikepdf 쪽과 같은 문구로
- gui/tools/pdf_to_images.py(형식·해상도 기억), images_to_pdf.py 패널 추가
- 테스트 12개 추가 → 전체 67개 통과

남은 문제
- samples/ 실제 업무 파일로 수동 점검(특히 큰 스캔 PDF의 메모리·속도)은 1-E 때 함께
- 휴대폰 사진의 EXIF 회전 정보는 반영하지 않음(눕혀 찍은 사진이 옆으로 들어갈 수 있음) — 실제로 문제 되면 고친다

## 2026-12-02 — 1-C 병합·분할

한 일
- core/common.py: parse_page_ranges() — '1-3,5,8-'(8-는 끝까지, -3은 처음부터)를 쉼표 조각마다 묶음으로. 0쪽·범위 초과·'3-1'·빈 칸·글자 섞임은 한국어 오류. 겹치는 범위는 그대로 허용
- core/common.py: open_pdf() — 열기 암호 걸린 파일·PDF 아닌 파일을 파일 이름과 함께 알림(권한 암호만 걸린 파일은 그냥 처리). output_path()는 작업명이 비면 이름만
- core/merge.py: merge_pdfs() — 목록 순서대로, 결과 이름 지정(비우면 '첫파일_병합.pdf'), 암호 파일이 섞이면 그 이름을 알리고 중단
- core/split.py: split_pdf() — 범위 지정(쉼표마다 파일 하나)/N쪽마다/한 쪽씩, '원본_분할' 폴더에 '원본_1-3쪽.pdf'
- gui/tools/merge.py, split.py 패널 추가
- 테스트 38개 추가(범위 해석 28개 포함) → 전체 55개 통과

남은 문제
- samples/ 실제 업무 파일로 수동 점검은 1-E 때 함께

## 2026-12-02 — 1-B 암호 해제

한 일
- core/unlock.py: unlock_pdf() — 열기 암호는 입력한 비밀번호로, 권한 암호(인쇄·복사 제한)만 걸린 파일은 비밀번호 없이 풀어 '원본_암호해제.pdf'로 저장 (권한 제한도 푸는 것은 사용자 결정)
- 오류: 비밀번호 틀림, PDF 아님(DRM), 열기 암호 없음(암호 없는 파일은 사본을 만들지 않음), 결과 파일 잠김
- gui/tools/unlock.py: 비밀번호 입력(보기/가리기), 모든 파일에 같은 비밀번호, 비밀번호는 저장·기록 안 함
- 테스트 9개 추가(AES·RC4 해제, 권한만, 틀린 비밀번호·메시지에 비밀번호 없음, 암호 없음, 가짜 PDF, 한글 경로·지정 폴더, 이름 충돌, 창에서 실행) → 전체 17개 통과

남은 문제
- samples/ 실제 업무 파일로 수동 점검은 1-E 때 함께

## 2026-12-02 — 0단계 준비, 1-A 프로젝트 골격

한 일
- 저장소 만들기: Dubitnarae/PDF_Toolkit 공개(AGPL-3.0), .gitignore에 samples/ 추가
- 폴더는 PLAN.md의 C:\dev 대신 C:\Du_gram\Du_App\PDF_Toolkit (Synology 동기화 폴더, 동기화는 하루 한 번 작업 뒤)
- uv 프로젝트(Python 3.12): pyside6, pikepdf, pymupdf / 개발용 pytest, pytest-qt, pyinstaller
- core/common.py: ToolkitError 하위 예외(비밀번호 틀림, PDF 아님, 암호 걸린 입력, 파일 잠김, 취소), output_path()(_1, _2 붙이기), check_cancel()
- gui/tools: Tool 선언 + all_tools()가 폴더의 모듈을 읽어 목록 생성 (메인 창 수정 없이 도구 추가)
- gui/main_window.py: 왼쪽 도구 목록(분류 제목), 파일 목록, 옵션, 저장 위치(QSettings 기억), 실행/취소, 진행률, 결과 로그, 도움말 > 정보
- gui/file_list.py: 드래그&드롭, 추가/제거/위·아래/모두 지우기, 확장자·중복 거르기
- gui/worker.py: QThread, 파일별 성공/실패, 실패해도 계속, 취소
- tests: fixture 5종(일반 3쪽, AES-256, RC4, 한글·공백 경로, 가짜 PDF), 테스트 8개 통과

남은 문제
- 자동 업데이트(GitHub 릴리스 확인만 허용)는 1-E 빌드 때 PSA 뷰어 방식으로 넣는다
- exe 빌드 때 spec에 copy_metadata("pdf-toolkit")를 넣어야 버전이 표시된다(없으면 0.0.0)
- .venv는 Synology Drive 동기화 제외 확인 필요
