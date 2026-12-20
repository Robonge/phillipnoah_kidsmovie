# 전역 작업 규칙(assets/전역규칙/AGENTS.md)을 Codex 전역 규칙 파일에 한 번만 옮기는 스크립트. 사용법: python 전역규칙.py [다시]
import os, shutil, sys
from datetime import date, datetime
from pathlib import Path

홈 = Path(os.environ.get("CODEX_HOME") or Path.home() / ".codex"); 대상, 우선, 표시 = 홈 / "AGENTS.md", 홈 / "AGENTS.override.md", 홈 / "kids-drawing-film_전역규칙.txt"
시작, 끝 = "<!-- kids-drawing-film 전역 규칙 시작 -->", "<!-- kids-drawing-film 전역 규칙 끝 -->"
if 표시.exists() and "다시" not in sys.argv: print(f"이미 옮김({표시.read_text(encoding='utf-8').strip()}). 바꾸지 않음"); sys.exit()
if 우선.exists() and 우선.read_text(encoding="utf-8-sig").strip(): sys.exit(f"[막힘] {우선}가 있으면 Codex가 AGENTS.md를 읽지 않음. 사용자에게 어떻게 할지 묻는다")
새글 = f"{시작}\n{(Path(__file__).resolve().parent.parent / 'assets/전역규칙/AGENTS.md').read_text(encoding='utf-8').strip()}\n{끝}\n"
옛글 = 대상.read_text(encoding="utf-8-sig") if 대상.exists() else ""
if 옛글.strip(): 사본 = 홈 / f"AGENTS.md.{datetime.now():%Y%m%d_%H%M%S_%f}.bak"; shutil.copy2(대상, 사본); print("원래 규칙을 따로 남김:", 사본)
if 시작 in 옛글 and 끝 in 옛글: 앞, 뒤 = 옛글.split(시작, 1)[0], 옛글.split(끝, 1)[1].lstrip("\n"); 글 = 앞 + 새글 + 뒤           # 다시 옮길 때는 그 부분만 바꾼다
else: 글 = (옛글.rstrip() + "\n\n" if 옛글.strip() else "") + 새글
홈.mkdir(parents=True, exist_ok=True); 대상.write_text(글, encoding="utf-8", newline="\n"); 표시.write_text(f"{date.today()}\n", encoding="utf-8")
print(f"전역 규칙을 옮김: {대상} ({len(글.encode())}바이트). 다음 대화부터 적용된다")
if len(글.encode()) > 32768: print("[확인] 32KB를 넘어 Codex가 뒷부분을 읽지 않을 수 있음")
