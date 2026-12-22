# '문서 → Markdown' 도구가 쓰는 Node.js + kordoc 을 동기화 폴더 밖에 준비한다.
#   사용: 프로젝트 폴더에서  .\scripts\prepare_kordoc.ps1   (build.ps1 이 먼저 부른다)
#   결과: %LOCALAPPDATA%\Du_Toolkit_build\kordoc\node.exe, node_modules\  (spec 이 exe 안 du_toolkit\kordoc 으로 넣는다)
# node_modules(수천 개 파일)를 Synology 동기화 폴더(Du_App)에 만들지 않으려고 밖에 둔다.
# npm 은 이 PC·Actions 에 깔린 것을 쓰고, exe 에 넣을 node.exe 는 공식 zip 을 고정한 해시로 확인해 받는다.
$ErrorActionPreference = "Stop"
Set-Location (Split-Path $PSScriptRoot)

$NodeVersion = "26.12.1"
$NodeSha256 = "b3efd5c70cba3308ed46e7e699a9b8aac075bbc6b027fcb39c84c31acc25e2b4"  # nodejs.org SHASUMS256.txt
$base = Join-Path $env:LOCALAPPDATA "Du_Toolkit_build"
$dst = Join-Path $base "kordoc"
New-Item -ItemType Directory -Force $dst | Out-Null

# 1) node.exe (--permission 으로 인터넷을 막으려면 v25 이상)
$nodeExe = Join-Path $dst "node.exe"
if (-not (Test-Path $nodeExe) -or (& $nodeExe -v) -ne "v$NodeVersion") {
    $name = "node-v$NodeVersion-win-x64"
    $zip = Join-Path $base "$name.zip"
    if (-not (Test-Path $zip) -or (Get-FileHash $zip -Algorithm SHA256).Hash.ToLower() -ne $NodeSha256) {
        Write-Host "Node.js $NodeVersion 받는 중"
        Invoke-WebRequest "https://nodejs.org/dist/v$NodeVersion/$name.zip" -OutFile $zip -UseBasicParsing
    }
    if ((Get-FileHash $zip -Algorithm SHA256).Hash.ToLower() -ne $NodeSha256) { throw "Node.js zip 해시가 다릅니다 — 받다가 깨졌거나 바뀐 파일" }
    $tmp = Join-Path $base "node_unzip"
    if (Test-Path $tmp) { Remove-Item $tmp -Recurse -Force }
    Expand-Archive $zip -DestinationPath $tmp
    Copy-Item (Join-Path $tmp "$name\node.exe") $nodeExe -Force
    Copy-Item (Join-Path $tmp "$name\LICENSE") (Join-Path $dst "NODE_LICENSE.txt") -Force
    Remove-Item $tmp -Recurse -Force
}

# 2) kordoc (잠금 파일이 바뀌었을 때만 다시 설치). OCR·AI 용 선택 부품(onnxruntime 등 300MB)은 뺀다
$lock = "packaging\kordoc\package-lock.json"
$stamp = Join-Path $dst "lock.sha256"
$want = (Get-FileHash $lock -Algorithm SHA256).Hash
if (-not (Test-Path (Join-Path $dst "node_modules\kordoc\dist\cli.js")) -or -not (Test-Path $stamp) -or (Get-Content $stamp) -ne $want) {
    Write-Host "kordoc 설치 중"
    Copy-Item packaging\kordoc\package.json, $lock $dst -Force
    Push-Location $dst
    $ErrorActionPreference = "Continue"  # npm 경고(stderr)에 멈추지 않게
    npm ci --omit=optional --omit=peer --ignore-scripts --no-audit --no-fund
    $code = $LASTEXITCODE
    $ErrorActionPreference = "Stop"
    Pop-Location
    if ($code -ne 0) { throw "npm ci 실패" }
    Get-ChildItem (Join-Path $dst "node_modules") -Recurse -Filter *.map | Remove-Item -Force  # 디버그용 소스맵(약 23MB)
    $want | Out-File $stamp -Encoding ascii -NoNewline
}
Write-Host "kordoc 준비 끝: $dst"
