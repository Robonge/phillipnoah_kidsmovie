# 아이 녹음이 빠짐없이 들어왔는지 확인하는 스크립트. 소리는 고치지 않는다. 사용법: python 도구/녹음확인.py
import sys
from 대본 import 대본읽기, 대사길이, 작품

d = 대본읽기(); 폴더 = 작품 / "07_소리/녹음"; 있음 = {p.stem: p for p in 폴더.glob("*") if p.is_file()}; 줄들 = [(c, 줄) for c in d["컷"] for 줄 in c.get("대사", [])]; 빠짐 = []
for c, 줄 in 줄들:
    n = 줄["파일"]
    if n not in 있음: 빠짐.append(f"{n}: {줄['글']}"); continue
    L = 대사길이(n)
    if L < .2: print(f"[확인] {n}: 소리가 거의 없음. 들어 본다")
    elif L > 8: print(f"[확인] {n}: {L:.1f}초로 김. 한 줄만 들었는지 들어 본다")
for n in sorted(있음.keys() - {줄["파일"] for _, 줄 in 줄들}): print(f"[확인] 목록에 없는 파일 이름: {있음[n].name}")
for x in 빠짐: print("[빠짐]", x)
print(f"녹음 {len(줄들) - len(빠짐)}/{len(줄들)}줄")
sys.exit(bool(빠짐))
