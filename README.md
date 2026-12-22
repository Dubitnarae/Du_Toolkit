# Du_Toolkit

[![build](https://github.com/Dubitnarae/Du_Toolkit/actions/workflows/build.yml/badge.svg)](https://github.com/Dubitnarae/Du_Toolkit/actions/workflows/build.yml)

회사 문서를 외부 사이트에 올리지 않고 PC 안에서 처리하는 Windows용 PDF·이미지 도구입니다.
암호 해제·설정, 병합, 분할, 쪽 정리, 압축, PDF↔이미지 변환, Word·Excel·PowerPoint·한글 → PDF(해당 프로그램이 설치된 PC), TXT·EPUB → PDF, 스캔 PDF 글자 인식(OCR), PDF 표 → Excel·CSV, 한글·PDF·Office 문서 → Markdown(AI 용), 한글 프로그램 없이 Markdown → 한글 보고서·HWP → HWPX·문서 비교(신구대조표)·개인정보 가리기·공문서 표기 검사, PDF 두 개 비교(바뀐 글자 색 표시), 쪽 번호·워터마크·서명·자르기·가리기·문서 정보 편집, 이미지 압축·크기 조절·형식 변환(HEIC·GIF 포함)·자르기·회전·워터마크·밈 만들기·문서 사진 펴기, AI 얼굴 흐림·배경 제거·해상도 올리기를 하고, 여러 도구를 묶어 한 번에 돌리는 작업 묶음도 있으며, 기능을 하나씩 늘려 갑니다. 움직이는 GIF는 크기 조절·자르기·회전·워터마크·밈·압축에서 움직임을 살립니다.

- 모든 처리는 PC 안에서만 합니다. 원본 파일은 덮어쓰지 않습니다.
- 개발자: KIM YEONGDO
- v1.x 때 이름은 PDF_Toolkit 이었습니다(v2.0부터 Du_Toolkit). v1.x 는 자동 업데이트로 넘어오며, 설치 폴더·설정·탐색기 메뉴도 새 이름으로 옮겨집니다.
- 라이선스: [GNU AGPL-3.0](LICENSE) (PyMuPDF가 AGPL)

## 내려받기·업데이트

[Releases](https://github.com/Dubitnarae/Du_Toolkit/releases)에서 `Du_Toolkit_v<버전>.zip`을 받아 쓰기 가능한 폴더(예: 문서)에 풀고 `Du_Toolkit.exe`를 실행합니다.
시작할 때 새 버전이 있는지 GitHub에서 확인하고, 있으면 업데이트할지 묻습니다(도움말 > 업데이트 확인). AI 도구는 처음 쓸 때 모델 파일을 이 저장소의 `models` 릴리스에서 한 번 받습니다. 이 두 가지 말고는 네트워크를 쓰지 않으며 PDF 내용이나 파일 정보는 보내지 않습니다.
처음 실행할 때 Windows SmartScreen 경고가 뜰 수 있습니다(코드 서명 전).

## 개발

```powershell
uv sync
uv run python -m du_toolkit   # 실행
uv run pytest                  # 테스트
```

개발 계획은 [PLAN.md](PLAN.md), 진행 기록은 [docs/DEVLOG.md](docs/DEVLOG.md)에 있습니다.
