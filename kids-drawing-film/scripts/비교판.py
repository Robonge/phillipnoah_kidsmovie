# 아이 원본 그림과 AI가 만든 그림을 나란히 놓아 사람에게 보여줄 비교판을 만드는 스크립트(작업 폴더에서 실행)
# python <스킬>/scripts/비교판.py 시안 01      01_스타일시안/시안1_솜_OpenAI.png, 시안1_솜_나노바나나.png … 를 읽는다. 01은 시안에 쓴 대표 그림 번호 → 01_스타일시안/시안_비교.jpg
# python <스킬>/scripts/비교판.py 인물            02_주인공_기준/등장인물.json을 읽어 얼굴을 고정한 시트를 처음 나온 아이 그림 옆에 놓는다 → 02_주인공_기준/등장인물_비교.jpg
# python <스킬>/scripts/비교판.py 장면 [번호…]  03_장면_이미지/01.png … 를 원본 옆에 놓는다. 번호를 적으면 그 장면만 → 03_장면_이미지/장면_비교.jpg
# python <스킬>/scripts/비교판.py 장소            미리보기.json의 장소마다 프리비즈 밑그림 옆에 빈 장소 그림을 놓는다 → 03_장면_이미지/빈장소_비교.jpg
import json, re, sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

W, H, 글칸, 틈 = 960, 540, 60, 16
try: 글꼴 = ImageFont.truetype("malgunbd.ttf", 38)
except OSError: 글꼴 = ImageFont.load_default(38)

def 원본칸():                        # 원본 사진 비율에 맞춘 칸 너비. 모든 줄에서 같게 한다
    비 = [Image.open(p).size for p in Path("00_입력/그림").glob("*.png")]; return int(H * min(max(max(w / h for w, h in 비), .75), 16 / 9)) if 비 else H

def 판만들기(줄들, 저장):               # 줄들: [[(이름, 그림 경로 또는 None, 칸 너비), …], …]
    너비 = max(sum(w + 틈 for _, _, w in 줄) for 줄 in 줄들) + 틈; 판 = Image.new("RGB", (너비, (H + 글칸 + 틈) * len(줄들) + 틈), "white"); d = ImageDraw.Draw(판)
    for r, 줄 in enumerate(줄들):
        x, y = 틈, 틈 + r * (H + 글칸 + 틈)
        for 이름, p, w in 줄:
            d.text((x + 4, y + 6), 이름, fill="black", font=글꼴); d.rectangle([x, y + 글칸, x + w - 1, y + 글칸 + H - 1], fill="#e9e7e1")
            if p: im = Image.open(p).convert("RGB"); im.thumbnail((w, H), Image.LANCZOS); 판.paste(im, (x + (w - im.width) // 2, y + 글칸 + (H - im.height) // 2))
            else: d.text((x + 30, y + 글칸 + 30), "만들지 못함", fill="black", font=글꼴)
            x += w + 틈
    판.save(저장, quality=91); print("비교판:", 저장)

def 시안(번호):
    원 = Path(f"00_입력/그림/{번호}.png"); 묶음 = {}
    if not 원.exists(): sys.exit(f"[막힘] 대표 그림이 없음: {원}")
    for p in Path("01_스타일시안").glob("시안*_*.png"):
        m = re.fullmatch(r"시안(\d+)_(.+)_(OpenAI|나노바나나)", p.stem)
        if m: 묶음.setdefault((int(m[1]), m[2]), {})[m[3]] = p
    if not 묶음: sys.exit("[막힘] 01_스타일시안에 시안1_방식_OpenAI.png 같은 파일이 없음")
    엔진 = [e for e in ("OpenAI", "나노바나나") if any(e in 짝 for 짝 in 묶음.values())]; 줄들, n, 빠짐 = [], 0, 0
    for (_, 방식), 짝 in sorted(묶음.items()):
        줄 = [("아이 그림", 원, 원본칸())]
        for e in 엔진: n += 1; 줄.append((f"{n}번  {방식} · {e}", 짝.get(e), W)); print(f"{n}번 = {짝[e].as_posix()}" if e in 짝 else f"[알림] {n}번({방식} · {e}) 없음"); 빠짐 |= e not in 짝
        줄들.append(줄)
    판만들기(줄들, Path("01_스타일시안/시안_비교.jpg")); return 빠짐

인물표 = Path("02_주인공_기준/등장인물.json")
def 인물():
    if not 인물표.exists(): sys.exit(f"[막힘] {인물표.as_posix()}이 없음")
    표 = json.loads(인물표.read_text(encoding="utf-8")); 정보 = next((q for q in Path("00_입력").glob("정보.txt")), None); 빠짐, 묶음 = 0, {}
    if 정보:
        for 줄 in 정보.read_text(encoding="utf-8-sig").splitlines():
            if 줄.startswith("다른 등장인물:"):
                for 이 in [x.strip() for x in re.split("[,/]", 줄.split(":", 1)[1]) if x.strip() not in ("", "없음")]:
                    if not any(x["이름"] in 이 or 이 in x["이름"] for x in 표): print(f"[고칠 것] 정보.txt의 '{이}'가 등장인물.json에 없음. 얼굴도 없고 말도 하지 않으면 그대로 둔다"); 빠짐 = 1
    for x in 표: 묶음.setdefault(x["기준"], []).append(x)
    줄들 = []
    for 기준, 사람들 in 묶음.items():
        새 = Path("02_주인공_기준") / 기준; 줄 = [(f"{x.get('번호', '')} {x['이름']}  아이 그림 {int(x['그림'])}번", Path(f"00_입력/그림/{x['그림']}.png"), 원본칸()) for x in 사람들]
        if not 새.exists(): print(f"[고칠 것] {', '.join(x['이름'] for x in 사람들)}의 기준 그림이 없음: {기준}"); 빠짐 = 1
        줄들.append(줄 + [(f"{', '.join((x.get('번호', '') + ' ' + x['이름']).strip() for x in 사람들)}  고정할 모습", 새 if 새.exists() else None, W)])
    판만들기(줄들, Path("02_주인공_기준/등장인물_비교.jpg")); return 빠짐

def 장면(고른):
    if not 인물표.exists(): print("[고칠 것] 등장인물.json이 없음. 얼굴을 고정하지 않고 장면을 만들었는지 확인한다(③)")
    번호들 = 고른 or sorted(p.stem for p in Path("00_입력/그림").glob("*.png")); 줄들, 빠짐 = [], 0
    이야기 = Path("05_대본/스토리라인.json"); 차례 = list(dict.fromkeys(c["그림"] for c in json.loads(이야기.read_text(encoding="utf-8"))["컷"])) if 이야기.exists() else []
    번호들 = sorted(번호들, key=lambda n: 차례.index(n) if n in 차례 else 99)                            # 그림 번호와 이야기 순서가 다른 작품이 있어 이야기 순서로 놓는다
    for n in 번호들:
        원, 새 = Path(f"00_입력/그림/{n}.png"), Path(f"03_장면_이미지/{n}.png")
        if not 원.exists(): sys.exit(f"[막힘] 원본 그림이 없음: {원}")
        if not 새.exists(): print(f"[알림] {n}번 장면 없음"); 빠짐 = 1
        줄들.append([(f"{f'이야기 {차례.index(n) + 1}번째 · ' if n in 차례 else ''}그림 {int(n)}번", 원, 원본칸()), (f"그림 {int(n)}번  만든 장면", 새 if 새.exists() else None, W)])
    판만들기(줄들, Path(f"03_장면_이미지/장면_비교{'_' + '_'.join(고른) if 고른 else ''}.jpg")); return 빠짐

def 장소():
    표 = json.loads(Path("05_대본/미리보기.json").read_text(encoding="utf-8")); 줄들, 빠짐 = [], 0
    for 곳 in dict.fromkeys(c["장소"] for c in 표["컷"]):
        밑, 새 = Path(f"03_장면_이미지/빈장소/밑그림_{곳}.png"), Path(표["장소"][곳].get("기준그림") or f"03_장면_이미지/빈장소/{곳}.png")
        if not 새.exists(): print(f"[알림] {곳}의 빈 장소 그림 없음"); 빠짐 = 1
        줄들.append([(f"{곳}  프리비즈", 밑 if 밑.exists() else None, W), (f"{곳}  빈 장소", 새 if 새.exists() else None, W)])
    판만들기(줄들, Path("03_장면_이미지/빈장소_비교.jpg")); return 빠짐

if __name__ == "__main__":
    a = [x.zfill(2) if x.isdigit() else x for x in sys.argv[1:]]
    if a[:1] == ["시안"] and len(a) == 2: sys.exit(시안(a[1]))
    if a == ["인물"]: sys.exit(인물())
    if a == ["장소"]: sys.exit(장소())
    if a[:1] == ["장면"]: sys.exit(장면(a[1:]))
    sys.exit("쓰는 법은 이 파일 첫머리를 본다")
