# 대본.json을 장면 그림이 붙은 대사표 그림으로 그려 사용자가 휴대폰에서 확인하게 하는 스크립트. 사용법(작업 폴더에서): python <스킬>/scripts/대사표.py [한 장에 넣을 컷 수]
import json, sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
d = json.loads(Path("05_대본/대본.json").read_text(encoding="utf-8")); 묶 = int(sys.argv[1]) if len(sys.argv) > 1 else 11; W = 1200
굵, 본, 작 = [ImageFont.truetype(f, s) for f, s in (("malgunbd.ttf", 30), ("malgun.ttf", 29), ("malgun.ttf", 22))]; 색 = {"내레이션": "#8a6100"}
def 나눔(글, f, w):
    줄들, 줄 = [], ""
    for 말 in 글.split(" "):
        if 줄 and f.getlength(줄 + " " + 말) > w: 줄들.append(줄); 줄 = 말
        else: 줄 = f"{줄} {말}".strip()
    return 줄들 + [줄]
카드 = []
for c in d["컷"]:
    말 = [(x["누가"] + ("(화면 밖)" if x.get("화면밖") else ""), 나눔(x["글"], 본, 690)) for x in c.get("대사", [])]; 움 = 나눔(c["화면"], 작, 720); 소 = 나눔("효과음: " + ", ".join(v["우리말"] for v in c.get("효과음", [])), 작, 720) if c.get("효과음") else []
    높 = max(250, 64 + sum(28 + 38 * len(g) for _, g in 말) + 30 * (len(움) + len(소)) + 24); im = Image.new("RGB", (W, 높), "white"); t = ImageDraw.Draw(im)
    im.paste(Image.open(next(p for p in (Path(f"08_컷_영상/시작그림/컷{c['번호']:02d}_첫.png"), Path(f"03_장면_이미지/{c['그림']}.png"), Path(f"00_입력/그림/{c['그림']}.png")) if p.exists())).convert("RGB").resize((400, 226), Image.LANCZOS), (16, 12)); x, y = 440, 12
    t.text((x, y), f"컷 {c['번호']}", font=굵, fill="#1d5fb0"); t.text((x + 110, y + 6), f"{c['길이']}초 · 그림 {int(c['그림'])}번", font=작, fill="#77746c")
    y += 46
    for 누, 글 in 말:
        t.text((x, y), 누, font=작, fill=색.get(누, "#1d5fb0")); y += 28
        for g in 글: t.text((x, y), g, font=본, fill="black"); y += 38
    for g in 움 + 소: t.text((x, y + 6), g, font=작, fill="#55534e"); y += 30
    카드.append(im)
[p.unlink() for p in Path("05_대본").glob("대사표_*.jpg")]
for n, i in enumerate(range(0, len(카드), 묶), 1):
    조 = 카드[i:i + 묶]; 판 = Image.new("RGB", (W, sum(k.height + 6 for k in 조)), "#c9c6bd"); y = 0
    for k in 조: 판.paste(k, (0, y)); y += k.height + 6
    판.save(f"05_대본/대사표_{n}.jpg", quality=88); print(f"05_대본/대사표_{n}.jpg")
