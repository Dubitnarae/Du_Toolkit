# 개발 로그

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
