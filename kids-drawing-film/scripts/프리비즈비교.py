# 컷마다 확정한 프리비즈(위)와 지금 고른 영상(아래)을 붙여 순간 그림 5장과 비교 영상을 만드는 스크립트
# 사용법(작업 폴더에서): python 도구/프리비즈비교.py [컷 …]   컷을 적으면 그 컷의 순간 그림만, 안 적으면 전체비교.mp4까지 → 08_컷_영상/프리비즈비교/
import io, json, os, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
os.chdir(Path(__file__).resolve().parent.parent); 나 = Path("08_컷_영상/프리비즈비교"); 나.mkdir(parents=True, exist_ok=True); W, H, 띠 = 854, 480, 64; 글꼴 = lambda s: ImageFont.truetype("C:/Windows/Fonts/malgunbd.ttf", s)
할 = json.loads(Path("08_컷_영상/클링/할일.json").read_text(encoding="utf-8")); 줄 = {c["번호"]: c for c in json.loads(Path("05_대본/스토리라인.json").read_text(encoding="utf-8"))["컷"]}
def 파일(n): x = 할[str(n)]; return Path(f"08_컷_영상/프리비즈/컷{n:02d}.mp4"), Path(f"08_컷_영상/클링/원본/후보/컷{n:02d}_{x.get('고른후보', 1)}.mp4"), x.get("파일시작", 0), x["초"]
def 컷(n):
    a, b, s, L = 파일(n); im = Image.new("RGB", (W, 띠), "#1b1b1b"); t = ImageDraw.Draw(im)
    t.text((12, 4), f"컷 {n}", font=글꼴(30), fill="yellow"); t.text((110, 16), 줄[n]["글"], font=글꼴(20), fill="white"); im.save(나 / f"띠{n:02d}.png")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(a), "-ss", str(s), "-i", str(b), "-loop", "1", "-i", str(나 / f"띠{n:02d}.png"), "-filter_complex", f"[0:v]fps=24,scale={W}:{H},setsar=1,tpad=stop_mode=clone:stop_duration=2[a];[1:v]fps=24,scale={W}:{H},setsar=1,tpad=stop_mode=clone:stop_duration=2[b];[2:v]fps=24,setsar=1[c];[c][a][b]vstack=3,format=yuv420p[v];[1:a]aresample=48000,apad[s]", "-map", "[v]", "-map", "[s]", "-t", str(L), "-c:v", "libx264", "-crf", "22", "-c:a", "aac", "-ac", "2", str(나 / f"컷{n:02d}.mp4")], check=True)
    판 = Image.new("RGB", (5 * 384, 2 * 216 + 30), "#1b1b1b"); ImageDraw.Draw(판).text((6, 2), f"컷 {n}  {줄[n]['글']}", font=글꼴(20), fill="yellow")
    for r, (p, o) in enumerate(((a, 0), (b, s))):
        for i in range(5):
            u = o + min(.05 + i * (L - .2) / 4, L - .1); g = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{u:.2f}", "-i", str(p), "-frames:v", "1", "-f", "image2pipe", "-c:v", "png", "-"], capture_output=True).stdout
            판.paste(Image.open(io.BytesIO(g)).convert("RGB").resize((382, 214)), (i * 384, 30 + r * 216))
    return 판
if __name__ == "__main__":
    고른 = [int(x) for x in sys.argv[1:]]; 번호 = 고른 or sorted(줄); 이름 = f"순간_컷{'-'.join(map(str, 고른))}" if 고른 else "순간"
    with ThreadPoolExecutor(4) as e: 판들 = list(e.map(컷, 번호))
    for k in range(0, len(판들), 4):
        M = 판들[k:k + 4]; im = Image.new("RGB", (M[0].width, sum(m.height + 8 for m in M)), "white"); y = 0
        for m in M: im.paste(m, (0, y)); y += m.height + 8
        나감 = 나 / f"{이름}_{k // 4 + 1}.jpg"; im.save(나감, quality=85); print(나감.as_posix())
    for p in 나.glob("띠*.png"): p.unlink()
    if 고른: sys.exit()
    (나 / "목록.txt").write_text("".join(f"file '컷{n:02d}.mp4'\n" for n in 번호), encoding="utf-8")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", str(나 / "목록.txt"), "-c:v", "libx264", "-crf", "25", "-c:a", "aac", "-movflags", "+faststart", str(나 / "전체비교.mp4")], check=True)
    print("08_컷_영상/프리비즈비교/전체비교.mp4")
