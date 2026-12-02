# 개발 로그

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
