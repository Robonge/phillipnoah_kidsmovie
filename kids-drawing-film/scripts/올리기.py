# 힉스필드 media_upload가 준 주소로 파일을 올리는 스크립트. 사용법: python 올리기.py media_id=파일 … (주소를 못 찾으면 python 올리기.py media_id=파일 media_id=https://…)
# 주소가 매우 길어 옮겨 적으면 틀리기 쉬우므로 이 컴퓨터의 Codex 대화 기록에서 먼저 찾는다. 주소는 화면에 찍지 않는다
import os, re, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

일, 주소 = {}, {}
for a in sys.argv[1:]: k, v = a.split("=", 1); (주소 if v.startswith("https://") else 일)[k] = v
if not 일: sys.exit("사용법: python 올리기.py media_id=파일 …")

def 기록들():                         # 가장 최근 대화부터. 압축된 옛 기록은 보지 않는다
    집 = Path(os.environ.get("CODEX_HOME") or Path.home() / ".codex"); return sorted((집 / "sessions").rglob("*.jsonl"), key=lambda p: -p.stat().st_mtime)[:5]
for p in 기록들():
    if all(i in 주소 for i in 일): break
    for u in re.findall(r'upload_url\\*"\s*:\s*\\*"(https://.*?)\\*"', p.read_text(encoding="utf-8", errors="replace")):
        u = re.sub(r"\\+u0026", "&", u)                          # 기록에는 &가 \\u0026으로 적혀 있다. 되돌리지 않으면 403이 난다
        for i in 일:
            if i in u: 주소.setdefault(i, u)

def 올리기(i):
    p = Path(일[i])
    if i not in 주소: return p.name, "주소를 못 찾음. media_id=https://… 로 주소를 함께 적는다"
    형식 = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".mp4": "video/mp4"}[p.suffix.lower()]
    r = subprocess.run(["curl", "-s", "-w", "\n%{http_code}", "-X", "PUT", "-H", f"Content-Type: {형식}", "-H", "If-None-Match: *", "--data-binary", f"@{p}", 주소[i]], capture_output=True, text=True, encoding="utf-8", errors="replace")
    return p.name, r.stdout.strip()[-3:] + " " + " ".join(re.findall(r"<(?:Code|Message)>(.*?)<", r.stdout))

with ThreadPoolExecutor(8) as ex: 결과 = list(ex.map(올리기, 일))
for 이름, r in 결과: print(이름, r)
sys.exit(any(not r.startswith("200") for _, r in 결과))
