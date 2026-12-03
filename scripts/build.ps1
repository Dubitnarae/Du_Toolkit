# PDF_Toolkit 배포용 빌드: 테스트 → PyInstaller(onedir) → zip + sha256 → 깨짐 검사
#   사용: 프로젝트 폴더에서  .\scripts\build.ps1
#   결과: dist\PDF_Toolkit\PDF_Toolkit.exe, dist\PDF_Toolkit_v<버전>.zip, .zip.sha256
# PowerShell 5.1은 외부 프로그램의 stderr(PyInstaller INFO 등)를 "Stop"이면 오류로 멈추므로 Continue로 두고
# 각 단계는 $LASTEXITCODE로 확인한다.
$ErrorActionPreference = "Continue"
Set-Location (Split-Path $PSScriptRoot)
$version = Select-String -Path pyproject.toml -Pattern '^version = "(.+)"' | ForEach-Object { $_.Matches[0].Groups[1].Value }
Write-Host "버전 $version 빌드 시작"

uv run pytest -q
if ($LASTEXITCODE -ne 0) { throw "테스트 실패 — 빌드 중단" }

uv run pyinstaller packaging\pdf_toolkit.spec --noconfirm --clean --distpath dist --workpath build
if ($LASTEXITCODE -ne 0) { throw "PyInstaller 실패" }
$st = Start-Process dist\PDF_Toolkit\PDF_Toolkit.exe -ArgumentList "--selftest" -Wait -PassThru
Get-Content "$env:TEMP\PDF_Toolkit_selftest.txt" -Encoding UTF8 | Write-Host
if ($st.ExitCode -ne 0) { throw "exe 점검(--selftest) 실패 — 빠진 파일이 있는지 확인" }

Copy-Item README.md dist\PDF_Toolkit\README.md -Force
Copy-Item CHANGELOG.md dist\PDF_Toolkit\CHANGELOG.md -Force
Copy-Item LICENSE dist\PDF_Toolkit\LICENSE.txt -Force

$zip = "dist\PDF_Toolkit_v$version.zip"
# 방금 만든 exe를 백신·Synology 동기화가 잠깐 잡고 있으면 실패하므로 몇 번 다시 시도한다(2026-12-03 v1.1.0 빌드)
for ($try = 1; $try -le 6; $try++) {
    if (Test-Path $zip) { Remove-Item $zip -Force }
    try { Compress-Archive -Path dist\PDF_Toolkit -DestinationPath $zip -ErrorAction Stop; break }
    catch { Write-Host "zip 실패($try/6), 10초 뒤 다시: $($_.Exception.Message)"; Start-Sleep 10 }
}
if (-not (Test-Path $zip)) { throw "zip 만들기 실패 — 파일을 잡고 있는 프로그램 확인" }
& .\scripts\verify_release.ps1 -Zip $zip -Base dist   # 깨지면 여기서 멈춤
$hash = (Get-FileHash $zip -Algorithm SHA256).Hash.ToLower()
"$hash  PDF_Toolkit_v$version.zip" | Out-File "$zip.sha256" -Encoding ascii
Write-Host "완료: $zip"
Write-Host "SHA256: $hash"
