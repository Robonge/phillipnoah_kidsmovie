# 아이 그림 영상 스킬을 이 컴퓨터의 Codex에 설치하는 스크립트. 설치하기.cmd를 두 번 눌러 실행한다
$ErrorActionPreference = "Stop"
[Console]::OutputEncoding = [Text.Encoding]::UTF8
$원본 = Join-Path $PSScriptRoot "kids-drawing-film"
$집 = $env:USERPROFILE
$스킬 = Join-Path $집 ".agents\skills\kids-drawing-film"
$코덱스홈 = if ($env:CODEX_HOME) { $env:CODEX_HOME } else { Join-Path $집 ".codex" }
if (-not (Test-Path (Join-Path $원본 "SKILL.md"))) { Write-Output "kids-drawing-film 폴더가 없습니다. 압축을 모두 푼 뒤 다시 실행하세요."; exit 1 }

if (Test-Path $스킬) {
    $옛것 = Join-Path $집 (".agents\kids-drawing-film_이전_" + (Get-Date -Format "yyyyMMdd_HHmmss"))
    Move-Item $스킬 $옛것
    Write-Output "예전 스킬을 옮겨 두었습니다: $옛것"
}
New-Item -ItemType Directory -Force (Split-Path $스킬) | Out-Null
Copy-Item $원본 $스킬 -Recurse
if ($옛것) {
    $규칙 = Join-Path $옛것 "references\배운규칙.md"
    if (Test-Path $규칙) { Copy-Item $규칙 (Join-Path $스킬 "references\배운규칙.md") -Force; Write-Output "그동안 배운 규칙은 그대로 이어 씁니다." }
}
New-Item -ItemType Directory -Force (Join-Path $코덱스홈 "agents") | Out-Null
Copy-Item (Join-Path $스킬 "assets\담당모델\*.toml") (Join-Path $코덱스홈 "agents") -Force
Write-Output "스킬을 설치했습니다: $스킬"
Write-Output ""
Write-Output "== 준비 점검 =="
& powershell.exe -NoProfile -ExecutionPolicy Bypass -File (Join-Path $스킬 "scripts\설치점검.ps1")
Write-Output ""
Write-Output "[없음]으로 나온 것은 오른쪽에 적힌 방법으로 준비한 뒤 이 파일을 다시 실행하세요."
exit 0
