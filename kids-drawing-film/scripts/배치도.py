# 아이 그림을 규칙대로 16:9 화면에 놓은 배치도를 만드는 스크립트. 사용법: python 도구/배치도.py [번호...]
# 설정은 03_장면_이미지/배치.json. 좌표는 자르고 돌린 뒤 그림의 가로·세로를 각각 1000으로 본 값이다.
import json, sys
import numpy as np
from pathlib import Path
from PIL import Image, ImageDraw, ImageFilter

작품 = Path(__file__).resolve().parent.parent; 폴더 = 작품 / "03_장면_이미지"; W, H = 2048, 1152
설정 = json.loads((폴더 / "배치.json").read_text(encoding="utf-8"))

def 열기(n, c):
    im = Image.open(작품 / f"00_입력/그림/{n}.png").convert("RGB")
    if c.get("회전"): im = im.rotate(c["회전"], expand=True)                     # 시계 반대 방향 각도
    if c.get("자르기"): x0, y0, x1, y1 = c["자르기"]; im = im.crop((round(x0 * im.width / 1000), round(y0 * im.height / 1000), round(x1 * im.width / 1000), round(y1 * im.height / 1000)))
    return im

def 종이색(im): return tuple(int(v) for v in np.percentile(np.asarray(im.resize((400, 300)), np.float32), 85, axis=(0, 1)))     # 배치도의 빈 곳은 종이색으로 둔다. 하늘색 등으로 칠하면 옅은 색이 변한다

def 펼치기(im, c):
    """요소마다 가로·세로 위치 비율을 지키며 따로 놓는다. 그림 가장자리에 닿은 요소는 화면 가장자리에 붙인다."""
    색 = tuple(c.get("바탕색") or 종이색(im))
    판 = im.resize((W, H), Image.LANCZOS).filter(ImageFilter.GaussianBlur(9)) if c.get("배경") == "늘려흐림" else Image.new("RGB", (W, H), 색)
    for 이름, e in c["요소"].items():
        점 = e.get("다각형") or [[e["상자"][0], e["상자"][1]], [e["상자"][2], e["상자"][1]], [e["상자"][2], e["상자"][3]], [e["상자"][0], e["상자"][3]]]
        점 = [(x * im.width / 1000, y * im.height / 1000) for x, y in 점]; xs, ys = zip(*점)
        b = [max(int(min(xs)) - 8, 0), max(int(min(ys)) - 8, 0), min(int(max(xs)) + 8, im.width), min(int(max(ys)) + 8, im.height)]
        a = Image.new("L", (b[2] - b[0], b[3] - b[1]), 0); d = ImageDraw.Draw(a); q = [(x - b[0], y - b[1]) for x, y in 점]
        d.ellipse((min(x for x, _ in q), min(y for _, y in q), max(x for x, _ in q), max(y for _, y in q)), fill=255) if e.get("모양") == "타원" else d.polygon(q, fill=255)
        f = H / im.height * e.get("배율", 1.1); w, h = round(a.width * f), round(a.height * f)
        x = round((min(xs) + max(xs)) / 2 / im.width * W - w / 2); y = round(((min(ys) + max(ys)) / 2 / im.height + e.get("세로이동", 0)) * H - h / 2)
        if b[0] == 0: x = 0
        if b[2] == im.width: x = W - w
        if b[1] == 0: y = 0
        if b[3] == im.height: y = H - h
        g = np.asarray(im.crop(b).resize((w, h), Image.LANCZOS), np.float32); al = np.asarray(a.resize((w, h)).filter(ImageFilter.GaussianBlur(6)), np.float32)[..., None] / 255
        if e.get("종이지우기"): g = np.clip(g / np.percentile(g, 88, axis=(0, 1)) * np.float32(색), 0, 255)          # 흰 종이를 바탕색으로
        x0, y0, x1, y1 = max(x, 0), max(y, 0), min(x + w, W), min(y + h, H); sl = slice(y0 - y, y1 - y), slice(x0 - x, x1 - x)
        o = np.asarray(판.crop((x0, y0, x1, y1)), np.float32); n = g[sl] if e.get("덮기") else np.minimum(o, g[sl])
        판.paste(Image.fromarray((n * al[sl] + o * (1 - al[sl])).astype("uint8")), (x0, y0))
        if w > W or h > H or x < 0 or y < 0 or x + w > W or y + h > H: print(f"  [알림] '{이름}'이 화면 밖으로 잘림")
    return 판

def 가운데(im, c):
    """그림 전체를 한 덩어리로 가운데 둔다. 이어 그리기(배율 1.0~1.2)와 줄여서 가운데(0.6)에 쓴다."""
    s = c.get("배율", 1.0); h = round(H * s); w = round(im.width * h / im.height); o = im.resize((w, h), Image.LANCZOS)
    a = Image.new("L", (w, h), 0); 위 = 14 if s < 1 else 0; ImageDraw.Draw(a).rectangle((14 if w < W else 0, 위, w - (14 if w < W else 0), h - 위), fill=255)
    판 = Image.new("RGB", (W, H), tuple(c.get("바탕색") or 종이색(im))); 판.paste(o, ((W - w) // 2, round((H - h) / 2 + c.get("세로이동", 0) * H)), a.filter(ImageFilter.GaussianBlur(7)) if w < W or s < 1 else a); return 판

칸 = []; (폴더 / "배치도").mkdir(exist_ok=True)
for n in sys.argv[1:] or sorted(설정):
    c = 설정[n]; im = 열기(n, c); print(n, c["방식"]); r = 펼치기(im, c) if c["방식"] == "펼치기" else 가운데(im, c); r.save(폴더 / f"배치도/{n}.png")
    t = Image.new("RGB", (1200, 380), "white"); o = im.copy(); o.thumbnail((500, 370)); t.paste(o, (10, 5)); t.paste(r.resize((658, 370)), (530, 5)); ImageDraw.Draw(t).text((14, 8), n, fill="red"); 칸.append(t)
판 = Image.new("RGB", (1200, 380 * len(칸)), "white")
for i, t in enumerate(칸): 판.paste(t, (0, 380 * i))
판.save(폴더 / "배치도/확인용_원본과비교.png"); print("배치도/확인용_원본과비교.png 를 눈으로 확인한다")
