# OpenAI와 제미나이 시안을 같은 재질끼리 나란히 놓고 번호를 붙인 비교판을 만드는 스크립트. 사용법(작업 폴더에서): python 시안비교.py
# 01_스타일시안/시안1_솜_OpenAI.png, 시안1_솜_제미나이.png … 를 읽어 01_스타일시안/시안_비교.jpg를 만든다. 왼쪽이 OpenAI, 오른쪽이 제미나이다.
import re, sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

폴더 = Path("01_스타일시안"); 엔진 = ["OpenAI", "제미나이"]; 시안 = {}
for p in 폴더.glob("시안*_*.png"):
    m = re.fullmatch(r"시안(\d+)_(.+)_(OpenAI|제미나이)", p.stem)
    if m: 시안.setdefault((int(m[1]), m[2]), {})[m[3]] = p
if not 시안: sys.exit("[막힘] 01_스타일시안에 시안1_재질_OpenAI.png 같은 파일이 없음")
try: 글꼴 = ImageFont.truetype("malgunbd.ttf", 40)
except OSError: 글꼴 = ImageFont.load_default(40)
W, H, 글칸, 틈 = 960, 540, 64, 16
판 = Image.new("RGB", (W * 2 + 틈 * 3, (H + 글칸 + 틈) * len(시안) + 틈), "white"); d = ImageDraw.Draw(판); 빠짐 = 0
for 줄, ((_, 재질), 짝) in enumerate(sorted(시안.items())):
    for 칸, e in enumerate(엔진):
        번호 = 줄 * 2 + 칸 + 1; x = 틈 + 칸 * (W + 틈); y = 틈 + 줄 * (H + 글칸 + 틈)
        d.text((x + 4, y + 4), f"{번호}번  {재질} · {e}", fill="black", font=글꼴)
        if e in 짝: 판.paste(Image.open(짝[e]).convert("RGB").resize((W, H), Image.LANCZOS), (x, y + 글칸)); print(f"{번호}번 = {짝[e].as_posix()}")
        else: d.rectangle([x, y + 글칸, x + W, y + 글칸 + H], fill="#dddddd"); d.text((x + 40, y + 글칸 + 40), "만들지 못함", fill="black", font=글꼴); print(f"[알림] {번호}번({재질} · {e}) 없음"); 빠짐 = 1
판.save(폴더 / "시안_비교.jpg", quality=92); print("비교판:", 폴더 / "시안_비교.jpg"); sys.exit(빠짐)
