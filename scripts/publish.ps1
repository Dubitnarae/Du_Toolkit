# PDF_Toolkit GitHub 릴리스 게시
#   사용: 먼저 .\scripts\build.ps1 → dist\RELEASE_NOTES_v<버전>.md 작성 → .\scripts\publish.ps1
#   자동 업데이트는 PDF_Toolkit_v<버전>.zip과 .zip.sha256을 읽는다 — 두 파일 이름을 바꾸지 말 것.
$ErrorActionPreference = "Continue"
Set-Location (Split-Path $PSScriptRoot)
$repo = "Dubitnarae/PDF_Toolkit"
$gh = "C:\Program Files\GitHub CLI\gh.exe"
if (-not (Test-Path $gh)) { $gh = "gh" }
$version = Select-String -Path pyproject.toml -Pattern '^version = "(.+)"' | ForEach-Object { $_.Matches[0].Groups[1].Value }
$tag = "v" + ($version -replace '\.0$', '')   # 태그·제목은 vX.Y (0.1.0 → v0.1)
$zip = "dist\PDF_Toolkit_v$version.zip"
$notes = "dist\RELEASE_NOTES_v$version.md"
foreach ($f in @($zip, "$zip.sha256", $notes)) { if (-not (Test-Path $f)) { throw "없음: $f (build.ps1과 릴리스 노트를 먼저)" } }
if (git status --porcelain) { throw "커밋하지 않은 변경이 있습니다. 먼저 커밋하세요." }
$branch = git branch --show-current
git push origin $branch
if ($LASTEXITCODE -ne 0) { throw "푸시 실패" }
if (-not (git tag -l $tag)) { git tag -a $tag -m "$tag" }
git push origin $tag
& $gh release create $tag $zip "$zip.sha256" --repo $repo --title "PDF_Toolkit $tag" --notes-file $notes --latest --verify-tag
if ($LASTEXITCODE -ne 0) { throw "릴리스 게시 실패" }
& .\scripts\verify_release.ps1 -Repo $repo -Tag $tag -Files $zip, "$zip.sha256"
Write-Host "완료: https://github.com/$repo/releases/tag/$tag"
