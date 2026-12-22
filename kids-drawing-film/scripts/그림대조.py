# 컷마다 그 컷 인물의 시트, 시작 그림, 만든 영상의 세 순간을 한 줄로 놓아 인물이 바뀌거나 소품이 빠지지 않았는지 보는 검수판을 만든다(아이 그림과 구도를 견주지 않는다: 영상은 프리비즈를 따른다)
# 사용법(작업 폴더에서): python 도구/그림대조.py 16=08_컷_영상/클링/컷16.mp4 [17=… …]  → 08_컷_영상/그림대조_16-17.jpg
import io, json, subprocess, sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

작품 = Path(__file__).resolve().parent.parent; W, H = 480, 270
글꼴 = ImageFont.truetype("malgunbd.ttf", 22)
줄거리 = {c["번호"]: c for c in json.loads((작품 / "05_대본/스토리라인.json").read_text(encoding="utf-8"))["컷"]}
시트표 = {a["번호"]: a["기준"] for a in json.loads((작품 / "02_주인공_기준/등장인물.json").read_text(encoding="utf-8"))}

def 시트들(c):                     # 그 컷에 나오는 인물·소품 시트를 한 칸에 위아래로 쌓는다
    파일 = list(dict.fromkeys(시트표[k] for k in 줄거리[c].get("인물", []) if k in 시트표)) or [None]
    칸 = Image.new("RGB", (W, H), "white"); h = H // len(파일)
    for i, f in enumerate(파일):
        if f: im = Image.open(작품 / "02_주인공_기준" / f).convert("RGB"); im.thumbnail((W, h)); 칸.paste(im, ((W - im.width) // 2, i * h))
    return 칸

def 장면(p, t=None):                 # 그림이나 영상의 한 순간을 W×H로
    if t is None: return Image.open(p).convert("RGB").resize((W, H), Image.LANCZOS)
    b = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{t:.2f}", "-i", str(p), "-frames:v", "1", "-f", "image2pipe", "-c:v", "png", "-"], capture_output=True).stdout
    return Image.open(io.BytesIO(b)).convert("RGB").resize((W, H), Image.LANCZOS)

def 길이(p): return float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(p)], capture_output=True, text=True).stdout)

일 = [(int(a), 작품 / b) for a, b in (x.split("=", 1) for x in sys.argv[1:])]
if not 일: sys.exit("사용법: python 도구/그림대조.py 16=영상.mp4 …")
줄들 = []
for c, 영상 in 일:
    n = 줄거리[c]["그림"]; L = 길이(영상)
    칸 = [("인물 시트", 시트들(c)), ("시작 그림", 장면(작품 / f"08_컷_영상/시작그림/컷{c:02d}_첫.png"))] + [(f"영상 {t:.1f}초", 장면(영상, t)) for t in (0.05, L / 2, L - 0.15)]
    줄 = Image.new("RGB", (len(칸) * (W + 6), H + 40), "white"); D = ImageDraw.Draw(줄)
    for i, (이름, im) in enumerate(칸): 줄.paste(im, (i * (W + 6), 40)); D.text((i * (W + 6) + 8, 8), f"컷 {c} · 그림 {n} · {이름}" if i == 0 else 이름, font=글꼴, fill="black")
    줄들.append(줄)
판 = Image.new("RGB", (줄들[0].width, sum(r.height for r in 줄들)), "white")
for i, r in enumerate(줄들): 판.paste(r, (0, i * r.height))
나감 = 작품 / f"08_컷_영상/인물대조_{'-'.join(str(c) for c, _ in 일)}.jpg"; 판.save(나감, quality=88); print(나감.relative_to(작품).as_posix())
