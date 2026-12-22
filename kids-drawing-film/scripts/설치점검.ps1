# 영상 만들기에 필요한 프로그램이 있는지 확인하는 스크립트. 설치는 하지 않고 무엇이 빠졌는지 알려 준다
$빠짐 = 0
function Show-Result($이름, $있음, $방법) {
    if ($있음) { Write-Output "[있음] $이름" } else { $script:빠짐++; Write-Output "[없음] $이름 -> $방법" }
}
$파이썬 = $false; $꾸러미 = $false
try { $파이썬 = (& python --version) -match "Python 3\.(1\d|[2-9]\d)" } catch {}
if ($파이썬) { & python -c "import importlib.util as u, sys; sys.exit(any(u.find_spec(m) is None for m in ('numpy', 'cv2', 'PIL')))"; $꾸러미 = ($LASTEXITCODE -eq 0) }
Show-Result "Python 3.10 이상" $파이썬 "winget install Python.Python.3.14"
Show-Result "파이썬 꾸러미(numpy, opencv-python, pillow)" $꾸러미 "python -m pip install numpy opencv-python pillow"
Show-Result "FFmpeg" ([bool](Get-Command ffmpeg -ErrorAction SilentlyContinue) -and [bool](Get-Command ffprobe -ErrorAction SilentlyContinue)) "winget install Gyan.FFmpeg"
$받아쓰기 = $false; try { $받아쓰기 = [bool](& ffmpeg -hide_banner -filters 2>$null | Select-String ' whisper ') } catch {}
Show-Result "FFmpeg의 받아쓰기 기능" $받아쓰기 "winget install Gyan.FFmpeg (8 이상의 full 판)"
$블렌더 = (Test-Path "$HOME\Apps\blender-*\blender.exe") -or (Test-Path "$env:ProgramFiles\Blender Foundation\*\blender.exe") -or [bool](Get-Command blender -ErrorAction SilentlyContinue)
if (-not $블렌더) { Write-Output "[확인] 블렌더 없음 -> 프리비즈를 그림자 없는 단순한 그림으로 만든다. 그대로 써도 되고, 더 또렷하게 보려면 winget install BlenderFoundation.Blender" }
$모델 = Join-Path $HOME ".cache\whisper\ggml-large-v3-turbo-q5_0.bin"
Show-Result "한국어 받아쓰기 모델(574MB)" (Test-Path $모델) "New-Item -ItemType Directory -Force (Split-Path '$모델'); curl.exe -L -o '$모델' https://huggingface.co/ggerganov/whisper.cpp/resolve/main/ggml-large-v3-turbo-q5_0.bin"
Show-Result "curl" ([bool](Get-Command curl.exe -ErrorAction SilentlyContinue)) "Windows 10 이상에는 들어 있음"
$글꼴 = (Test-Path "$env:WINDIR\Fonts\NotoSansKR-VF.ttf") -or (Test-Path "$env:LOCALAPPDATA\Microsoft\Windows\Fonts\NotoSansKR-VF.ttf")
if (-not $글꼴) { Write-Output "[확인] 글꼴 NotoSansKR-VF.ttf 없음 -> 자막을 맑은 고딕으로 쓴다. 그대로 써도 된다" }
$코덱스홈 = if ($env:CODEX_HOME) { $env:CODEX_HOME } else { Join-Path $HOME ".codex" }
$로그인파일 = Join-Path $코덱스홈 "auth.json"
$로그인 = if (Test-Path $로그인파일) { (Get-Content $로그인파일 -Raw -Encoding UTF8 | ConvertFrom-Json).auth_mode } else { "" }
if ($로그인) { Show-Result "Codex를 ChatGPT 구독으로 로그인(지금 '$로그인')" ($로그인 -like "chatgpt*") "Codex에서 로그아웃한 뒤 'ChatGPT로 로그인'을 고른다. API 키로 쓰면 구독이 아니라 API 요금이 따로 나간다" }
else { Write-Output "[확인] Codex 로그인 상태를 알 수 없음 -> Codex 설정에서 ChatGPT 계정으로 로그인돼 있는지 눈으로 확인한다" }
if (-not ($env:GEMINI_API_KEY -or [Environment]::GetEnvironmentVariable("GEMINI_API_KEY", "User"))) { Write-Output "[확인] 제미나이 API 키가 보이지 않음 -> $(Join-Path $PSScriptRoot '제미나이_키_넣기.cmd')를 두 번 눌러 넣는다. 없으면 시안을 OpenAI로만 만든다" }
$담당 = @("film_motion") | Where-Object { -not (Test-Path (Join-Path $코덱스홈 "agents/$_.toml")) }
Show-Result "담당 모델 설정(film_motion)" (-not $담당) "이 스킬의 assets/담당모델/*.toml을 $코덱스홈\agents\ 에 복사"
$여유 = [math]::Round((Get-PSDrive C).Free / 1GB)
Show-Result "C 드라이브 여유 10GB 이상(지금 ${여유}GB)" ($여유 -ge 10) "파일을 정리한다"
if ($빠짐) { Write-Output "빠진 것 ${빠짐}개"; exit 1 } else { Write-Output "모두 준비됨" }
