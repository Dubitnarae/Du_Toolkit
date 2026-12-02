# PDF_Toolkit

회사 문서를 외부 사이트에 올리지 않고 PC 안에서 처리하는 Windows용 PDF 도구입니다.
암호 해제, 병합, 분할, PDF↔이미지 변환부터 시작해 기능을 하나씩 늘려 갑니다.

- 모든 처리는 PC 안에서만 합니다. 원본 파일은 덮어쓰지 않습니다.
- 개발자: KIM YEONGDO
- 라이선스: [GNU AGPL-3.0](LICENSE) (PyMuPDF가 AGPL)

## 개발

```powershell
uv sync
uv run python -m pdf_toolkit   # 실행
uv run pytest                  # 테스트
```

개발 계획은 [PLAN.md](PLAN.md), 진행 기록은 [docs/DEVLOG.md](docs/DEVLOG.md)에 있습니다.
