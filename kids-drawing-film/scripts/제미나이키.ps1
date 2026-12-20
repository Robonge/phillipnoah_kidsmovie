# 제미나이 API 키를 이 컴퓨터의 사용자 환경 변수(GEMINI_API_KEY)에 넣는 스크립트. 제미나이_키_넣기.cmd를 두 번 눌러 실행한다
[Console]::OutputEncoding = [Text.Encoding]::UTF8
Write-Output "제미나이 API 키를 붙여 넣고 Enter를 누르세요. 화면에는 별표로만 보입니다."
$가림 = Read-Host "API 키" -AsSecureString
$키 = (New-Object Net.NetworkCredential("", $가림)).Password.Trim()
if (-not $키) { Write-Output "아무것도 넣지 않아 그대로 두었습니다."; exit 1 }
[Environment]::SetEnvironmentVariable("GEMINI_API_KEY", $키, "User")
$env:GEMINI_API_KEY = $키; $env:PYTHONUTF8 = "1"; $env:PYTHONDONTWRITEBYTECODE = "1"
Write-Output "키를 저장했습니다. 구글에 확인합니다."
& python (Join-Path $PSScriptRoot "제미나이.py") 키확인
