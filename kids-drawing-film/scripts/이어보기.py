# 앞 컷의 마지막 화면과 다음 컷의 첫 화면을 나란히 놓아 시선·크기·옷 색·드나드는 방향이 이어지는지 보는 스크립트. 사용법: python 도구/이어보기.py 그림 (클링에 보내기 전 시작·끝 그림) | 클링 (받은 컷 영상)
import io, json, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

작품 = Path(__file__).resolve().parent.parent; w, h, 띠 = 440, 248, 30; 글꼴 = ImageFont.truetype("malgunbd.ttf", 18); 빈 = Image.new("RGB", (w, h), "#dddddd")

def 장면(p, 끝):                             # 영상의 첫 화면이나 마지막 화면
    if not p.exists(): return 빈
    L = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(p)], capture_output=True, text=True).stdout)
    b = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{max(L - .12, 0) if 끝 else 0:.2f}", "-i", str(p), "-frames:v", "1", "-f", "image2pipe", "-c:v", "png", "-"], capture_output=True).stdout; return Image.open(io.BytesIO(b)).convert("RGB").resize((w, h))

def 실제(방식, c, 끝):
    if 방식 == "클링": return 장면(작품 / f"08_컷_영상/클링/컷{c:02d}.mp4", 끝)
    p = 작품 / f"08_컷_영상/클링/그림/컷{c:02d}_{'끝' if 끝 else '첫'}.png"
    return Image.open(p).convert("RGB").resize((w, h)) if p.exists() else 빈

def 줄(x):
    방식, a, b = x; R = Image.new("RGB", (w * 4 + 24, h + 띠), "white"); D = ImageDraw.Draw(R); 이름 = "그림" if 방식 == "그림" else "영상"
    for i, (im, 글) in enumerate(((실제(방식, a, True), f"컷 {a} 끝 ({이름})"), (실제(방식, b, False), f"컷 {b} 처음 ({이름})"), (장면(작품 / f"05_대본/미리보기/컷{a:02d}.mp4", True), f"컷 {a} 끝 (미리보기)"), (장면(작품 / f"05_대본/미리보기/컷{b:02d}.mp4", False), f"컷 {b} 처음 (미리보기)"))):
        X = i * (w + 4) + (12 if i > 1 else 0); R.paste(im, (X, 띠)); D.text((X + 4, 15), 글, font=글꼴, fill="#c00000" if i < 2 else "#555555", anchor="lm")
    return R

if __name__ == "__main__":
    방식 = sys.argv[1] if len(sys.argv) > 1 else "클링"; 컷 = [c["번호"] for c in json.loads((작품 / "05_대본/스토리라인.json").read_text(encoding="utf-8"))["컷"]]
    with ThreadPoolExecutor(6) as ex: 줄들 = list(ex.map(줄, [(방식, a, b) for a, b in zip(컷, 컷[1:])]))
    for p in (작품 / "08_컷_영상").glob(f"이어보기_{방식}_*.jpg"): p.unlink()
    for k in range(0, len(줄들), 7): L = 줄들[k:k + 7]; im = Image.new("RGB", (L[0].width, sum(r.height for r in L)), "white"); [im.paste(r, (0, i * r.height)) for i, r in enumerate(L)]; im.save(작품 / f"08_컷_영상/이어보기_{방식}_{k // 7 + 1}.jpg", quality=88); print(f"08_컷_영상/이어보기_{방식}_{k // 7 + 1}.jpg")
