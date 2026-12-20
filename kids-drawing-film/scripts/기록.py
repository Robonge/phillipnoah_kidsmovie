# 주요 결정은 작업공간 MEMORY.md에, 다음 작품에도 쓸 피드백은 스킬의 배운규칙.md에 한 줄로 남기는 스크립트. 작업 폴더에서 실행한다
# 사용법: python 기록.py 결정 "내용" / python 기록.py 규칙 "단계" "내용"
import sys
from datetime import date
from pathlib import Path

if len(sys.argv) < 3 or sys.argv[1] not in ("결정", "규칙") or (sys.argv[1] == "규칙" and len(sys.argv) < 4): sys.exit('사용법: 기록.py 결정 "내용" / 기록.py 규칙 "단계" "내용"')
여기 = Path.cwd(); 종류 = sys.argv[1]
if 종류 == "결정":
    곳 = [여기, *여기.parents][:4]; 파일 = next((d / "MEMORY.md" for d in 곳 if (d / "MEMORY.md").exists()), None) or next((d / "MEMORY.md" for d in 곳 if (d / "output").is_dir()), 여기 / "MEMORY.md")
    제목, 내용, 처음 = "## 주요 결정사항", sys.argv[2], "# 작업공간 Memory\n\n## 관련 인물\n\n## 주요 결정사항\n"
else: 파일 = Path(__file__).resolve().parent.parent / "references/배운규칙.md"; 제목, 내용, 처음 = f"## {sys.argv[2]}", sys.argv[3], "# 배운 규칙\n"
내용 = " ".join(내용.split()); 글 = 파일.read_text(encoding="utf-8-sig") if 파일.exists() else 처음
if f"- {내용} (" in 글: print("이미 있음:", 파일); sys.exit()
줄 = 글.rstrip("\n").split("\n")
if 제목 not in 줄: 줄 += ["", 제목, ""]
i = 줄.index(제목); j = next((k for k in range(i + 1, len(줄)) if 줄[k].startswith("## ")), len(줄))
while j > i + 1 and not 줄[j - 1].strip(): j -= 1
줄[j:j] = ([""] if j == i + 1 else []) + [f"- {내용} ({date.today()})"]
if j + 1 < len(줄) and 줄[j + 1].startswith("## ") : 줄.insert(j + 1, "")
파일.write_text("\n".join(줄).rstrip("\n") + "\n", encoding="utf-8", newline="\n"); print("남김:", 파일)
