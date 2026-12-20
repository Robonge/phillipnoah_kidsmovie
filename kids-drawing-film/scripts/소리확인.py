# 영상에 필요한 소리와 준비된 소리를 맞춰 보고, 아직 없는 대사 자리에 같은 길이의 무음을 넣는 스크립트. 사용법: python 도구/소리확인.py
import subprocess
from 대본 import 대본읽기, 작품, 어림길이

d = 대본읽기(); 소리 = 작품 / "07_소리"; 있나 = lambda 폴더, 이름: any((소리 / 폴더).glob(f"{이름}.*"))
무음 = 소리 / "임시무음"; 무음.mkdir(parents=True, exist_ok=True); [p.unlink() for p in 무음.glob("컷*.wav")]
대사들 = [줄 for c in d["컷"] for 줄 in c.get("대사", [])]; 빈 = [줄 for 줄 in 대사들 if not 있나("녹음", 줄["파일"]) and not 있나("대사", 줄["파일"])]
for 줄 in 빈: subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "anullsrc=r=24000:cl=mono", "-t", f"{어림길이(줄['글']):.2f}", str(무음 / f"{줄['파일']}.wav")], check=True)
효과 = {}
for c in d["컷"]:
    for e in c.get("효과음", []): 효과.setdefault(e["이름"], []).append((c["번호"], e.get("길이", c["길이"])))
줄들 = ["# 소리 목록", "", "이름을 그대로 붙여 넣는다(mp3, wav, m4a). 없으면 그 소리만 빼고 만든다. 영화제에서 상영해도 되는 소리인지는 넣는 사람이 확인한다.", "", "| 넣을 곳 | 파일 이름 | 쓰는 컷 | 필요한 길이 | 준비됨 |", "|---|---|---|---|---|"]
줄들 += [f"| 07_소리/효과음/ | {n} | {', '.join(dict.fromkeys(str(c) for c, _ in v))} | {max(l for _, l in v):.1f}초 이상 | {'예' if 있나('효과음', n) else '아직'} |" for n, v in 효과.items()]
줄들 += [f"| 07_소리/배경음악/ | {b['이름']} | | 20~40초 | {'예' if 있나('배경음악', b['이름']) else '아직'} |" for b in d.get("배경음악", [])]
(작품 / "05_대본/소리_목록.md").write_text("\n".join(줄들) + "\n", encoding="utf-8")
print(f"대사 {len(대사들)}줄 가운데 소리 있는 줄 {len(대사들) - len(빈)}, 무음으로 채운 줄 {len(빈)}")
print(f"효과음 {sum(있나('효과음', n) for n in 효과)}/{len(효과)}, 배경음악 {sum(있나('배경음악', b['이름']) for b in d.get('배경음악', []))}/{len(d.get('배경음악', []))} → 05_대본/소리_목록.md")
