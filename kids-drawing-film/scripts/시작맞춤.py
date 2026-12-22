# 프리비즈 첫 화면으로 시작 그림의 밑그림을 뽑고, 그린 시작 그림이 프리비즈와 겹치는지 보는 도구
# python 도구/시작맞춤.py 뽑기 [컷…]                       프리비즈 첫 화면을 08_컷_영상/시작그림/컷NN_프리비즈첫.png로 뽑는다(시작 그림의 밑그림)
# python 도구/시작맞춤.py 겹치기 [컷…]                     시작 그림(컷NN_첫.png)과 프리비즈 첫 화면을 반씩 겹친 컷NN_겹침.jpg를 만든다
# python 도구/시작맞춤.py 검수판 [컷…]                     프리비즈 첫 화면(위)과 시작 그림(아래)을 컷마다 놓은 시작그림_검수_N.jpg를 만든다. 사용자가 이것을 보고 시작 그림을 확인한다
# python 도구/시작맞춤.py 빈장소                           장소마다 물건이 가장 많이 보이는 컷의 카메라로, 인물과 들고 다니는 소품을 뺀 밑그림을 03_장면_이미지/빈장소/밑그림_장소.png로 그린다
import subprocess, sys
from pathlib import Path
from PIL import Image, ImageDraw
sys.path.insert(0, str(Path(__file__).resolve().parent))
import 미리보기 as M

그림 = M.작품 / "08_컷_영상/시작그림"
def 첫화면(c): return M.작품 / f"08_컷_영상/프리비즈/컷{c:02d}.mp4"

def 뽑기(c):
    그림.mkdir(parents=True, exist_ok=True); p = 그림 / f"컷{c:02d}_프리비즈첫.png"
    if not 첫화면(c).exists(): print(f"[막힘] 컷 {c}: 프리비즈가 없음(python 도구/미리보기.py 클링 {c})"); return 1
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(첫화면(c)), "-frames:v", "1", str(p)], check=True); print(p.relative_to(M.작품).as_posix()); return 0

def 겹치기(c):
    a, b = 그림 / f"컷{c:02d}_첫.png", 그림 / f"컷{c:02d}_프리비즈첫.png"
    if 뽑기(c) or not a.exists(): print(f"[막힘] 컷 {c}: {a.name} 없음"); return 1
    im = Image.blend(Image.open(a).convert("RGB").resize((1280, 720)), Image.open(b).convert("RGB").resize((1280, 720)), .5)
    p = 그림 / f"컷{c:02d}_겹침.jpg"; im.save(p, quality=88); print(p.relative_to(M.작품).as_posix(), "· 인물의 자리나 키가 상자와 다르면 시작 그림을 고친다(프리비즈는 그대로)"); return 0

def 검수판(번호):
    w, h, 띠 = 640, 360, 46; 나쁨 = 0; 칸들 = []
    for c in 번호:
        나쁨 |= 뽑기(c); 칸 = Image.new("RGB", (w, 띠 + h * 2), "#e9e7e1"); D = ImageDraw.Draw(칸); D.text((10, 5), f"컷 {c}", font=M.글꼴(30), fill="black")
        for i, p in enumerate((그림 / f"컷{c:02d}_프리비즈첫.png", 그림 / f"컷{c:02d}_첫.png")):
            if p.exists(): 칸.paste(Image.open(p).convert("RGB").resize((w, h), Image.LANCZOS), (0, 띠 + i * h))
            else: D.text((w / 2, 띠 + i * h + h / 2), "아직 없음", font=M.글꼴(30), fill="#77746c", anchor="mm"); print(f"[알림] 컷 {c}: {p.name} 없음"); 나쁨 = 1
        칸들.append(칸)
    for p in 그림.parent.glob("시작그림_검수_*.jpg"): p.unlink()
    for n, i in enumerate(range(0, len(칸들), 6), 1):
        묶음 = 칸들[i:i + 6]; 판 = Image.new("RGB", (3 * w + 24, ((len(묶음) + 2) // 3) * (띠 + 2 * h + 12)), "white")
        for j, 칸 in enumerate(묶음): 판.paste(칸, (j % 3 * (w + 12), j // 3 * (칸.height + 12)))
        p = 그림.parent / f"시작그림_검수_{n}.jpg"; 판.save(p, quality=88); print(p.relative_to(M.작품).as_posix())
    return 나쁨

def 빈장소():
    d, _ = M.읽기(); 컷들 = M.풀기(d); 곳들 = M.작품 / "03_장면_이미지/빈장소"; 곳들.mkdir(parents=True, exist_ok=True)
    for 곳 in d["장소"]:
        후보 = [c for c in 컷들 if c["장소"] == 곳]
        if not 후보: continue
        c = min(후보, key=lambda c: len(M.안보이는물건(d, c)[0])); 들린 = {k for q in 후보 for k, 점 in q["길"].items() if k not in d["인물"] and any(p.get("따라") for p in 점)}
        p = 곳들 / f"밑그림_{곳}.png"; Image.fromarray(M.그리기(d, {**c, "숨김": [*c.get("숨김", []), *d["인물"], *들린]}, 0)[0]).save(p); print(p.relative_to(M.작품).as_posix(), f"(컷 {c['번호']}의 카메라)")
    return 0

if __name__ == "__main__":
    명령, a = (sys.argv[1] if len(sys.argv) > 1 else ""), sys.argv[2:]
    if 명령 == "빈장소": sys.exit(빈장소())
    if 명령 == "검수판": sys.exit(검수판([int(c) for c in a] or [c["번호"] for c in M.읽기()[0]["컷"]]))
    if 명령 in ("뽑기", "겹치기") and a: sys.exit(max((뽑기 if 명령 == "뽑기" else 겹치기)(int(c)) for c in a))
    sys.exit(__doc__ or "사용법은 파일 맨 위를 본다")
