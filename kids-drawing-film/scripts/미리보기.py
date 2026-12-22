# 그림을 그리기 전에 상자 인형으로 전체 이야기를 미리 보는 영상을 만드는 스크립트(크레딧 0). 블렌더가 있으면 그림자까지 그리고 없으면 이 파일이 직접 그린다. 사용법: python 도구/미리보기.py [검사 | 빠르게 | 컷번호 …] (빠르게: 고치는 동안 블렌더 없이 그린다)
# python 도구/미리보기.py [검사 | 빠르게 | 클링] [컷번호 …]   클링: 확정한 컷을 글자 없는 클링 4.0 참고 영상으로 만든다
import io, json, re, shutil, subprocess, sys, tempfile
import numpy as np
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from pathlib import Path
from PIL import Image, ImageColor, ImageDraw, ImageFont

클링판 = "클링" in sys.argv               # 클링 4.0에 줄 참고 영상: 글자 없이 24fps로 08_컷_영상/프리비즈/에 만든다
작품 = Path(__file__).resolve().parent.parent; 폴더 = 작품 / ("08_컷_영상/프리비즈" if 클링판 else "05_대본/미리보기"); W, H, FPS = 1280, 720, (24 if 클링판 else 12)          # 클링 4.0은 720p보다 작은 바탕 영상을 받지 않는다
빛 = np.array([-.35, -.55, .76])                                          # 왼쪽 앞 위에서 비춘다
# 좌표: x 오른쪽, y 앞(화면 안쪽), z 위. 단위는 미터. 방향은 도(0 = 안쪽을 봄, 90 = 오른쪽을 봄, 180 = 우리를 봄)

def 읽기():
    d = json.loads((작품 / "05_대본/미리보기.json").read_text(encoding="utf-8")); s = {c["번호"]: c for c in json.loads((작품 / "05_대본/스토리라인.json").read_text(encoding="utf-8"))["컷"]}; return d, s

def 사이(점들, t, 열쇠):                    # t초의 값. 점 사이는 고르게 잇고, 처음 전과 마지막 뒤에는 그대로 둔다
    있 = [p for p in 점들 if 열쇠 in p]
    if not 있: return None
    if t <= 있[0]["t"]: return 있[0][열쇠]
    for a, b in zip(있, 있[1:]):
        if t <= b["t"]: k = (t - a["t"]) / max(b["t"] - a["t"], 1e-6); return (np.array(a[열쇠], float) * (1 - k) + np.array(b[열쇠], float) * k).tolist()
    return 있[-1][열쇠]

def 풀기(d):
    """컷마다 모든 인물과 물건의 자리를 정한다. 적지 않은 것은 같은 장소의 앞 컷이 끝난 자리에 그대로 있다."""
    인물, 물건, 결과 = {}, {}, []           # 인물[번호] = (장소, 점), 물건[(장소, 이름)] = 점
    for c in d["컷"]:
        곳, L, 처음물건 = c["장소"], c["길이"], {k[1]: v for k, v in 물건.items() if k[0] == c["장소"]}; 앞자리 = {k: v for k, v in 인물.items()}; 길 = {}
        for k, 점 in c.get("움직임", {}).items():
            옛 = (인물[k][1] if k in 인물 and 인물[k][0] == 곳 else {}) if k in d["인물"] else 처음물건.get(k, {}); 점 = [dict(p) for p in 점]
            if 점[0]["t"] > 0: 점 = [{**옛, "t": 0}] + 점
            elif 옛: 점[0] = {**{x: y for x, y in 옛.items() if x not in ("따라", "벌림", "봄")}, **점[0]}
            길[k] = 점
        for k, (p곳, 점) in 인물.items():
            if p곳 == 곳 and k not in 길: 길[k] = [{**점, "t": 0}]
        for k, 점 in 처음물건.items():
            if k not in 길: 길[k] = [{**점, "t": 0}]
        for k, 점 in 길.items():
            끝 = {x: v for x in ("자리", "방향", "높이", "띄움") if (v := 사이(점, L, x)) is not None}; 끝 |= {x: 점[-1][x] for x in ("따라", "벌림", "봄") if x in 점[-1]}
            if k in d["인물"]:
                if 점[-1].get("따라") in d["인물"]: 끝["자리"] = 상태({"길": 길, "길이": L}, k, L)[0][:2]          # 안겨 간 인물은 내려놓은 자리에서 다시 시작한다
                인물[k] = (곳, 끝)
            else: 물건[(곳, k)] = 끝
        for k in c.get("나감", []): 인물.pop(k, None)
        결과.append({**c, "길": 길, "앞자리": 앞자리})
    return 결과

def 상태(c, k, t, 깊이=0):                   # (자리 x y z, 방향, 높이 비율)
    점 = c["길"][k]; 지금 = next((p for p in reversed(점) if p["t"] <= t + 1e-6), 점[0]); 높이 = 사이(점, t, "높이"); 높이 = 1 if 높이 is None else 높이; 띄움 = 사이(점, t, "띄움") or 0
    if (주 := 지금.get("따라")) and 깊이 < 3:
        (x, y, z), 방, _ = 상태(c, 주, t, 깊이 + 1); 뒤 = next((p for p in 점 if p["t"] > t + 1e-6), {}); 벌 = 지금.get("벌림", [0, .3, .8])
        if 뒤.get("따라") == 주 and "벌림" in 뒤: r = (t - 지금["t"]) / max(뒤["t"] - 지금["t"], 1e-6); 벌 = [a + (b - a) * r for a, b in zip(벌, 뒤["벌림"])]      # 같은 인물을 따라가면 벌림도 고르게 이어진다
        옆, 앞, 위 = 벌; r = np.radians(방); return [x + 옆 * np.cos(r) + 앞 * np.sin(r), y - 옆 * np.sin(r) + 앞 * np.cos(r), z + 위], 방, 높이
    x, y = 사이(점, t, "자리"); 봄 = 지금.get("봄"); 방 = 사이(점, t, "방향")
    if isinstance(봄, str) and 봄 in c["길"] and 깊이 < 3: 봄 = 상태(c, 봄, t, 깊이 + 1)[0][:2]
    if 봄 == "우리": 봄 = 카메라(c, t)[0][:2].tolist()
    if isinstance(봄, (list, tuple)) and np.hypot(봄[0] - x, 봄[1] - y) > .05: 방 = np.degrees(np.arctan2(봄[0] - x, 봄[1] - y))
    elif 방 is None or 지금.get("봄") == "가는쪽":
        a, b = np.array(사이(점, max(t - .1, 0), "자리")), np.array(사이(점, min(t + .1, c["길이"]), "자리")); v = b - a; 방 = np.degrees(np.arctan2(*v)) if np.hypot(*v) > .01 else (방 or 180)
    return [x, y, 띄움], 방, 높이

def 카메라(c, t):
    k = c["카메라"]; 끝 = {**k, **k.get("끝", {})}; r = t / c["길이"]; return [np.array(k[x], float) * (1 - r) + np.array(끝[x], float) * r for x in ("자리", "봄", "화각")]

def 상자(자리, 크기, 방향, 색, 번호, 안=(0, 0, 0)):      # 바닥 가운데가 '자리'. '안'은 돌리기 전에 옮길 거리
    w, d, h = 크기; r = np.radians(방향); 돌림 = np.array([[np.cos(r), np.sin(r), 0], [-np.sin(r), np.cos(r), 0], [0, 0, 1]]); 색 = np.array(ImageColor.getrgb(색), float)
    P = np.array([[x, y, z] for z in (0, h) for x, y in ((-w / 2, -d / 2), (w / 2, -d / 2), (w / 2, d / 2), (-w / 2, d / 2))]) + 안; P = P @ 돌림.T + 자리
    for 면, n in (((0, 1, 5, 4), (0, -1, 0)), ((1, 2, 6, 5), (1, 0, 0)), ((2, 3, 7, 6), (0, 1, 0)), ((3, 0, 4, 7), (-1, 0, 0)), ((4, 5, 6, 7), (0, 0, 1)), ((3, 2, 1, 0), (0, 0, -1))):
        n = 돌림 @ np.array(n, float); yield P[list(면)], n, 색 * (.72 + .28 * max(n @ 빛, 0) / .76 if n @ 빛 > 0 else .62), 번호

def 물건자리(c, o, t):                       # 움직임에 적힌 물건은 그 자리로, 아니면 장소에 적힌 자리로 [x, y, z], 방향
    자리, 방 = list(o["자리"]) + [0] * (3 - len(o["자리"])), o.get("방향", 0)
    if o.get("이름") in c["길"]:
        점 = c["길"][o["이름"]]; 지금 = next((p for p in reversed(점) if p["t"] <= t + 1e-6), 점[0])
        if 지금.get("따라"): 자리, 방, _ = 상태(c, o["이름"], t)
        else:
            v = 사이(점, t, "자리"); 자리 = (list(v) + [자리[2]])[:3] if v else 자리; 자리[2] += 사이(점, t, "띄움") or 0; r = 사이(점, t, "방향"); 방 = 방 if r is None else r
    return 자리, 방

def 면들(d, c, t, 번호표={}):
    곳 = d["장소"][c["장소"]]; 숨김 = set(c.get("숨김", []))
    for o in 곳["물건"] + c.get("더함", []):
        if o.get("이름") in 숨김: continue
        자리, 방 = 물건자리(c, o, t)
        for k in range(o.get("개수", 1)):    # "개수"와 "간격"이 있으면 창살처럼 나란히 놓는다
            옆 = (o["크기"][0] / 2 if o.get("축") == "왼쪽" else -o["크기"][0] / 2 if o.get("축") == "오른쪽" else 0) + o.get("옆", 0) + k * o.get("간격", 0); yield from 상자(자리, o["크기"], 방, o["색"], 번호표.get(o.get("이름"), 0), (옆, 0, 0))
    for i, (k, p) in enumerate(d["인물"].items(), 1):
        if k not in c["길"] or k in 숨김: continue
        자리, 방, 높 = 상태(c, k, t); h = p["키"]; 몸 = h * .62 * 높; 머리 = h * .38; 폭 = h * .34
        yield from 상자(자리, (폭, 폭 * .75, 몸), 방, p["색"], i); 위 = [자리[0], 자리[1], 자리[2] + 몸]
        yield from 상자(위, (머리 * .95, 머리 * .85, 머리), 방, p["색"], i)
        yield from 상자([위[0], 위[1], 위[2] + 머리 * .3], (머리 * .5, 머리 * .2, 머리 * .25), 방, "#222222", i, (0, 머리 * .5, 0))      # 얼굴이 어느 쪽을 보는지 알려 주는 검은 코

def 그리기(d, c, t, w=W, h=H, 번호표={}):
    """(그림, 누가 어느 화소에 보이는지)"""
    자리, 봄, 화각 = 카메라(c, t); 앞 = 봄 - 자리; 앞 /= np.linalg.norm(앞); 오 = np.cross(앞, [0, 0, 1]); 오 /= np.linalg.norm(오); R = np.array([오, np.cross(오, 앞), 앞]); f = w / 2 / np.tan(np.radians(화각) / 2)
    곳 = d["장소"][c["장소"]]; im = np.empty((h, w, 3), np.uint8); im[:] = ImageColor.getrgb(곳.get("하늘", "#cfe6f5")); 깊 = np.zeros((h, w), np.float32); 누 = np.zeros((h, w), np.uint8)
    for P, n, 색, 번호 in 면들(d, c, t, 번호표):
        P = (P - 자리) @ R.T; n = R @ n; k = n @ P[0]
        if k > -1e-4: continue               # 뒤를 보는 면
        if P[:, 2].min() < .05:              # 카메라 바로 앞을 지나는 면은 자른다
            Q = []
            for a, b in zip(P, np.roll(P, -1, 0)):
                if a[2] >= .05: Q.append(a)
                if (a[2] >= .05) != (b[2] >= .05): Q.append(a + (b - a) * (.05 - a[2]) / (b[2] - a[2]))
            if len(Q) < 3: continue
            P = np.array(Q)
        X, Y = w / 2 + f * P[:, 0] / P[:, 2], h / 2 - f * P[:, 1] / P[:, 2]; x0, x1, y0, y1 = int(max(X.min(), 0)), int(min(X.max() + 2, w)), int(max(Y.min(), 0)), int(min(Y.max() + 2, h))
        if x0 >= x1 or y0 >= y1: continue
        x, y = np.arange(x0, x1) + .5, (np.arange(y0, y1) + .5)[:, None]; 안 = np.ones((y1 - y0, x1 - x0), bool)
        넓이 = np.sign((X * np.roll(Y, -1) - np.roll(X, -1) * Y).sum())
        for a in range(len(X)): b = (a + 1) % len(X); 안 &= ((X[b] - X[a]) * (y - Y[a]) - (Y[b] - Y[a]) * (x - X[a])) * 넓이 >= 0
        z = ((n[0] * (x - w / 2) + n[1] * (h / 2 - y)) / f + n[2]) / k; 안 &= z > 깊[y0:y1, x0:x1]     # 1/거리. 클수록 가깝다
        깊[y0:y1, x0:x1][안] = z[안]; im[y0:y1, x0:x1][안] = 색.clip(0, 255); 누[y0:y1, x0:x1][안] = 번호
    return im, 누

def 글꼴(n): return ImageFont.truetype("malgunbd.ttf", n)
def 블렌더():                               # ~/Apps에 푼 것이나 설치된 것 가운데 가장 새것
    찾음 = [*sorted(Path.home().glob("Apps/blender-*/blender.exe")), *sorted(Path("C:/Program Files/Blender Foundation").glob("*/blender.exe"))]; return 찾음[-1] if 찾음 else shutil.which("blender")

def 블렌더로(d, 컷들, 곳):                    # 컷마다 상자 꼭짓점 자리를 적어 블렌더 네 개가 나눠 그리게 한다
    for c in 컷들:
        T = [i / FPS for i in range(round(c["길이"] * FPS))]; 점 = []
        for t in T: 면 = [x[0] for x in 면들(d, c, t)]; 점.append([np.vstack([면[i + 5][::-1], 면[i + 4]]) for i in range(0, len(면), 6)])
        색 = [o["색"] for o in d["장소"][c["장소"]]["물건"] + c.get("더함", []) if o.get("이름") not in set(c.get("숨김", [])) for _ in range(o.get("개수", 1))] + [x for k, p in d["인물"].items() if k in c["길"] and k not in c.get("숨김", []) for x in (p["색"], p["색"], "#222222")]
        자리, 봄, 화각 = zip(*(카메라(c, t) for t in T)); np.savez(곳 / f"컷{c['번호']:02d}.npz", 점=np.array(점), 색=np.array([ImageColor.getrgb(x) for x in 색]) / 255, 자리=자리, 봄=봄, 화각=화각, 하늘=np.array(ImageColor.getrgb(d["장소"][c["장소"]].get("하늘", "#cfe6f5"))) / 255)
    긴순 = sorted(컷들, key=lambda c: -c["길이"]); 묶음 = [긴순[i::4] for i in range(4)]
    def 돌리기(q): return subprocess.run([str(블렌더()), "--background", "--factory-startup", "--python-exit-code", "1", "--python", str(Path(__file__).with_name("블렌더그리기.py")), "--", *[str(곳 / f"컷{c['번호']:02d}.npz") for c in q]], capture_output=True, text=True, encoding="utf-8", errors="replace")
    with ThreadPoolExecutor(4) as ex: 결과 = list(ex.map(돌리기, [q for q in 묶음 if q]))
    if 나쁨 := [x for x in 결과 if x.returncode]: sys.exit("블렌더 오류:\n" + (나쁨[0].stderr or 나쁨[0].stdout)[-1500:])

def 프레임(d, c, t, 시작, 글, 그린것=None):
    im, 누 = 그리기(d, c, t); im = Image.open(그린것).convert("RGB") if 그린것 else Image.fromarray(im); D = ImageDraw.Draw(im); f = 글꼴(26)
    if 클링판: return im
    for i, (k, p) in enumerate(d["인물"].items(), 1):
        y, x = np.nonzero(누 == i)
        if len(x) > 60: 말 = f"{k} {p['이름']}"; D.text((min(max(x.mean(), 60), W - 60), max(y.min() - 6, 66)), 말, font=f, fill="black", anchor="mb", stroke_width=4, stroke_fill="white")
    T = 시작 + t; D.rectangle((0, 0, 267, 51), fill="black"); D.text((15, 25), f"컷 {c['번호']} · {int(T // 60)}:{T % 60:04.1f}", font=글꼴(30), fill="white", anchor="lm"); D.rectangle((0, H - 57, W, H), fill="black"); D.text((W / 2, H - 28), 글, font=글꼴(28), fill="white", anchor="mm"); return im

def 컷만들기(x):
    d, c, 시작, 글, 곳 = x; 나감 = 폴더 / f"컷{c['번호']:02d}.mp4"; n = round(c["길이"] * FPS)
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-crf", "20", "-preset", "fast", "-pix_fmt", "yuv420p", "-r", "24", str(나감)], stdin=subprocess.PIPE)
    for i in range(n): p.stdin.write(프레임(d, c, i / FPS, 시작, 글, 곳 and 곳 / f"컷{c['번호']:02d}/{i:04d}.png").tobytes())
    p.stdin.close()
    if p.wait(): sys.exit(f"컷 {c['번호']} 저장 실패")
    return c["번호"]

def 보임(d, c, t):                          # {번호: (화면 가로 자리 0~1, 화면에서 차지하는 몫)}
    _, 누 = 그리기(d, c, t, 320, 180); 결과 = {}
    for i, k in enumerate(d["인물"], 1):
        x = np.nonzero(누 == i)[1]
        if len(x) > 12: 결과[k] = (x.mean() / 320, len(x) / 57600)
    return 결과

def 안보이는물건(d, c):                      # 장소의 물건 가운데 컷 내내 화면에 안 나오는 것, 물건 가짓수. 클링.py가 장소 그림을 넣어도 되는지 볼 때 쓴다
    이름들 = list(dict.fromkeys(o["이름"] for o in d["장소"][c["장소"]]["물건"] if o.get("이름"))); 표 = {n: i for i, n in enumerate(이름들, 1)}; 빈 = {**c, "숨김": [*c.get("숨김", []), *d["인물"]]}
    몫 = np.max([np.bincount(그리기(d, 빈, c["길이"] * k / 4, 320, 180, 표)[1].ravel(), minlength=len(표) + 1) for k in range(5)], 0) / 57600; return [n for n, i in 표.items() if 몫[i] < .002], len(표)

def 물리검사(d, 컷들):
    """원칙 2: 사라지거나 저절로 움직이는 것, 벽을 지나는 것, 공중에 뜬 것, 화면 밖에서 벌어지는 일을 찾는다. 일부러 그런 것은 물건의 "스스로"나 컷의 "허용"에 까닭을 적는다."""
    받 = lambda 말, 있, 없: 말 + (있 if "가" <= 말[-1] <= "힣" and (ord(말[-1]) - 0xAC00) % 28 else 없)
    고칠, 이름, 틈 = [], (lambda k: 받(f"{k} {d['인물'][k]['이름']}" if k in d["인물"] else k, "이", "가")), 1 / 24
    표 = 작품 / "02_주인공_기준/등장인물.json"; 방식 = {a["번호"]: a.get("이동") for a in json.loads(표.read_text(encoding="utf-8"))} if 표.exists() else {}
    뜨는 = {k for k, p in d["인물"].items() if (p.get("이동") or 방식.get(k)) in ("날개", "헤엄", "떠다님")}; 끝자리, 뜬높이 = {}, {}
    for c in 컷들:
        n, L, 허용 = c["번호"], c["길이"], c.get("허용", {}); T = np.arange(0, L + 1e-6, 틈); 곳 = d["장소"][c["장소"]]; 숨김 = set(c.get("숨김", [])); 잰 = {}      # 잰[(누구, 무엇)] = 시각들
        물건 = 곳["물건"] + c.get("더함", []); 판 = {}; 폭 = lambda o: o["크기"][0] + (o.get("개수", 1) - 1) * o.get("간격", 0); 인 = [k for k in d["인물"] if k in c["길"]]
        for o in 물건:
            if o.get("이름") in c["길"] and (o["이름"] not in 판 or 폭(o) > 폭(판[o["이름"]])): 판[o["이름"]] = o      # 이름이 같은 조각은 가장 넓은 것으로 잰다
        자취 = {k: [상태(c, k, t) for t in T] for k in 인}; 물자취 = {k: [물건자리(c, o, t) for t in T] for k, o in 판.items()}
        따라 = lambda k, t: next((p for p in reversed(c["길"][k]) if p["t"] <= t + 1e-6), c["길"][k][0]).get("따라")
        def 적기(k, 말, t):
            if 허용.get(k) is None: 잰.setdefault((k, 말), []).append(t)
        def 안쪽(q, o, 자, 방, 더):          # 점 q가 물건 바닥면 안에 있나(더: 넓힐 폭)
            r = np.radians(방); v = np.array(q[:2]) - 자[:2]; 옆, 앞 = v @ [np.cos(r), -np.sin(r)], v @ [np.sin(r), np.cos(r)]; w, 깊, _ = o["크기"]; 가 = (w / 2 if o.get("축") == "왼쪽" else -w / 2 if o.get("축") == "오른쪽" else 0) + o.get("옆", 0)
            return any(abs(옆 - 가 - i * o.get("간격", 0)) < w / 2 + 더 for i in range(o.get("개수", 1))) and abs(앞) < 깊 / 2 + 더
        눈들 = [카메라(c, t) for t in T]
        def 화면안(q, 눈):
            자, 봄, 화각 = 눈; 앞 = 봄 - 자; 앞 = 앞 / np.linalg.norm(앞); 오 = np.cross(앞, [0, 0, 1]); 오 /= np.linalg.norm(오); v = np.array(q, float) - 자; z = v @ 앞; f = 1 / np.tan(np.radians(화각) / 2)
            return z > .05 and abs(v @ 오 / z * f) < 1 and abs(v @ np.cross(오, 앞) / z * f) < H / W
        for k in 인:
            키 = d["인물"][k]["키"]
            for i, t in enumerate(T):
                (x, y, z), _, 높 = 자취[k][i]
                if i and (멀 := np.linalg.norm(np.array(자취[k][i][0]) - 자취[k][i - 1][0])) > .5: 적기(k, " 한순간에 다른 곳으로 옮겨짐", t)
                if 따라(k, t): continue
                if z < -.3: 적기(k, " 땅 밑으로 사라짐", t)
                옮김 = i and np.hypot(x - 자취[k][i - 1][0][0], y - 자취[k][i - 1][0][1]) > .008
                받침 = False
                for o in 물건:
                    자, 방 = (물자취[o["이름"]][i] if o.get("이름") in 판 and o is 판[o["이름"]] else 물건자리(c, o, t)); 밑, 위 = 자[2], 자[2] + o["크기"][2]
                    if z > .15 and not 받침 and abs(위 - z) < .25 and 안쪽((x, y), o, 자, 방, .25): 받침 = True
                    if 옮김 and o.get("이름") not in 숨김 and not o.get("통과") and max(폭(o), o["크기"][1]) > .2 and 위 > z + .3 and 위 - 밑 > .3 and 밑 < z + 키 * 높 * .6 and 안쪽((x, y), o, 자, 방, .02): 적기(k, " " + 받(str(o.get("이름")), "을", "를") + " 뚫고 지나감", t)
                if z <= .15 or i == 0 and abs(뜬높이.get(k, 9) - z) > .03: 뜬높이.pop(k, None)
                if z > .15 and k not in 뜨는 and not 받침 and k not in 뜬높이:      # 앞 컷에서 알린 높이를 물려받은 것은 다시 알리지 않는다
                    받침 = any(j != k and np.hypot(자취[j][i][0][0] - x, 자취[j][i][0][1] - y) < .4 and 0 < z - 자취[j][i][0][2] < d["인물"][j]["키"] for j in 인)
                    if not 받침 and i == 0: 적기(k, " 공중에 뜬 채 시작함", t)
                    if not 받침 and i >= 14 and all(abs(자취[k][i - j][0][2] - z) < .03 for j in range(15)): 적기(k, " 받치는 것 없이 떠 있음", t)
            if (k, " 받치는 것 없이 떠 있음") in 잰: 뜬높이[k] = 자취[k][-1][0][2]
            밖 = [not 화면안((x, y, z + 키 * 높 * .6), 눈) for ((x, y, z), _, 높), 눈 in zip(자취[k], 눈들)]; 안때 = [i for i, b in enumerate(밖) if not b]
            if 안때 and k not in 허용:
                for a, b in zip(안때, 안때[1:]):
                    if (b - a) * 틈 > .4: 고칠.append(f"컷 {n}: {이름(k)} 화면 밖으로 나갔다가 다시 들어옴({T[a]:.1f}~{T[b]:.1f}초). 카메라를 넓히거나 길을 바꾼다")
        for k, o in 판.items():
            if o.get("스스로") or k in 허용 or k in 숨김: continue
            for i in range(1, len(T)):
                (자, 방), (전, 전방) = 물자취[k][i], 물자취[k][i - 1]; t = T[i]; 간 = np.linalg.norm(np.array(자) - 전); 돌 = abs((방 - 전방 + 180) % 360 - 180)
                if 자[2] < -.3 and 전[2] >= -.3 or 간 > .5: 적기(k, " 한순간에 사라지거나 다른 곳으로 옮겨짐", t); continue
                if 따라(k, t) or (간 < .004 and 돌 < .4): continue
                r = np.radians(방); w, 두 = 폭(o), o["크기"][1] / 2; 가 = (w / 3, w) if o.get("축") == "왼쪽" else (-w, -w / 3) if o.get("축") == "오른쪽" else (-w / 2, w / 2); 축, 앞 = np.array([np.cos(r), -np.sin(r)]), np.array([np.sin(r), np.cos(r)])
                거 = [np.hypot(v @ 축 - np.clip(v @ 축, *가), v @ 앞 - np.clip(v @ 앞, -두, 두)) - d["인물"][j]["키"] * .17 for j in 인 for v in [np.array(자취[j][i][0][:2]) - 자[:2]]]
                if min(거, default=9) > .5: 적기(k, " 닿은 인물 없이 저절로 움직임", t)
                elif o.get("축") and not 화면안([*(np.array(자[:2]) + 축 * sum(가) / 2), 자[2] + o["크기"][2] / 2], 눈들[i]): 적기(k, " 화면 밖에서 여닫힘", t)
            옛, 든이 = 끝자리.get((c["장소"], k), (None, None))
            if 옛 is not None and not c.get("시간지남") and not (든이 and 든이 == 따라(k, 0)) and (멀 := np.linalg.norm(np.array(물자취[k][0][0]) - 옛)) > .7: 고칠.append(f"컷 {n}: {이름(k)} 앞에 있던 자리에서 {멀:.1f}m 떨어진 곳에서 시작함")
        for k in 판: 끝자리[(c["장소"], k)] = np.array(물자취[k][-1][0]), 따라(k, L)
        for (k, 말), ts in 잰.items():
            if len(ts) * 틈 > .12 or "한순간" in 말 or "시작" in 말 or "뚫고" in 말: 고칠.append(f"컷 {n}: {이름(k)}{말}({ts[0]:.1f}초" + (f"~{ts[-1]:.1f}초)" if ts[-1] - ts[0] > .15 else ")"))
    큰 = {}                                 # 들고 다니는 물건이 키의 0.35배를 넘으면 영상에서 판자로 보인다(열쇠가 노란 판으로 나왔다)
    for c in 컷들:
        for o in d["장소"][c["장소"]]["물건"] + c.get("더함", []):
            for q in c["길"].get(o.get("이름"), []):
                if (주 := q.get("따라")) in d["인물"] and (몫 := max(o["크기"]) / d["인물"][주]["키"]) > .35: 큰.setdefault(o["이름"], f"컷 {c['번호']}: {이름(o['이름'])} 든 인물 키의 {몫:.0%}로 큼. 실제 크기인지 본다")
    return 고칠, list(큰.values())

def 가림검사(d, 컷들, 줄거리):
    """이야기에 나오는 인물이 다른 인물 몸에 가려 오래 안 보이는지 본다. 시작 그림과 영상에서 빠지거나 하나 더 생기는 까닭이 된다. 덤불이나 벽에 숨은 것은 세지 않는다."""
    볼 = []
    for c in 컷들:
        나올 = [k for k in 줄거리[c["번호"]].get("인물", []) if k in d["인물"] and k in c["길"] and k not in c.get("괜찮음", [])]; T = np.arange(0, c["길이"], .25); 가림 = {k: 0 for k in 나올}
        if len(나올) < 2: continue
        for t in T:
            누 = 그리기(d, c, t, 320, 180)[1]
            for k in 나올:
                i = list(d["인물"]).index(k) + 1; 혼 = (그리기(d, {**c, "숨김": [*c.get("숨김", []), *(j for j in d["인물"] if j != k)]}, t, 320, 180)[1] == i).sum(); 가림[k] += 혼 > 60 and (누 == i).sum() < .35 * 혼
        볼 += [f"컷 {c['번호']}: {k} {d['인물'][k]['이름']} {n * .25:.1f}초 동안 다른 인물에 가려 거의 안 보임. 자리나 카메라를 옮긴다" for k, n in 가림.items() if n * .25 >= .75]
    return 볼

def 검사(d, 컷들, 줄거리):
    """컷 안에 나올 인물이 보이는지, 앞뒤 컷의 자리·방향이 이어지는지 본다."""
    고칠, 볼 = [], []; 이름 = lambda k: f"{k} {d['인물'][k]['이름']}"; 앞 = None
    if [c["번호"] for c in 컷들] != sorted(줄거리): 고칠.append("스토리라인과 컷 번호가 다름")
    for c in 컷들:
        n, L = c["번호"], c["길이"]; 순간 = [보임(d, c, L * k / 4) for k in range(5)]; 본 = set().union(*순간); 나올 = [k for k in 줄거리[n].get("인물", []) if k in d["인물"]]; 곳 = d["장소"][c["장소"]]; 괜찮 = c.get("괜찮음", [])      # 일부러 가리거나 뒤에 둔 인물
        고칠 += [f"컷 {n}: {이름(k)}가 나와야 하는데 화면에 보이지 않음" for k in 나올 if k not in 본 and k not in 괜찮]
        볼 += [f"컷 {n}: {이름(k)}가 스토리라인에는 없는데 화면에 보임" for k in 본 if k not in 나올 and k not in 괜찮]
        for k in d["인물"]:
            if k not in c["길"] or c["길"][k][0].get("따라"): continue      # 안겨 가는 인물은 안은 인물만 본다
            옛 = c["앞자리"].get(k); 지금 = 상태(c, k, 0)[0][:2]
            if 옛 and 옛[0] == c["장소"] and not c.get("시간지남") and "자리" in 옛[1] and (멀 := np.hypot(*(np.array(옛[1]["자리"]) - 지금))) > 1: 볼.append(f"컷 {n}: {이름(k)}가 앞에 있던 자리에서 {멀:.1f}m 떨어진 곳에서 시작함")
            if k not in 본 and k not in 나올 and k not in 괜찮 and (안 := 곳.get("안")) and 안[0] <= 지금[0] <= 안[2] and 안[1] <= 지금[1] <= 안[3]: 볼.append(f"컷 {n}: {이름(k)}가 화면에는 없지만 아직 같은 곳 안에 있음")
        for k in c["길"]:                  # 이동 빠르기(키/초): 0.3~1 걷기, 1~1.8 빠른 걸음, 1.8~ 달리기. 클링.py의 '걸음'과 같은 문턱. 이야기가 느긋한데 빠르면 영상에서 발을 안 딛고 미끄러진다
            if k not in d["인물"] or c["길"][k][0].get("따라"): continue
            v = max((np.hypot(*(np.array(상태(c, k, t + .5)[0][:2]) - 상태(c, k, t)[0][:2])) / .5 for t in np.arange(0, L - .49, .25)), default=0) / d["인물"][k].get("키", 1)
            이야기 = " ".join(str(줄거리[n].get(x, "")) for x in ("감정", "글", "몸짓"))
            if v >= 1 and re.search("느긋|천천히|살금|어슬렁|터벅|산책|조심조심", 이야기): 고칠.append(f"컷 {n}: 이야기는 느긋한데 {이름(k)}가 {'달리기' if v >= 1.8 else '빠른 걸음'} 빠르기(키당 {v:.1f}/초). 시간을 늘리거나 거리를 줄인다")
        if 앞 and 앞[0]["장소"] == c["장소"]:
            둘 = [k for k in 앞[1][-1] if k in 순간[0]]
            볼 += [f"컷 {앞[0]['번호']}→{n}: {이름(a)}와 {이름(b)}의 왼쪽·오른쪽이 뒤바뀜" for i, a in enumerate(둘) for b in 둘[i + 1:] if min(abs(x := 앞[1][-1][a][0] - 앞[1][-1][b][0]), abs(y := 순간[0][a][0] - 순간[0][b][0])) > .04 and x * y < 0]
            for k in 둘:
                a, b = (s[-1][k][0] - s[0][k][0] if k in s[0] and k in s[-1] else 0 for s in (앞[1], 순간))
                if min(abs(a), abs(b)) > .12 and a * b < 0: 볼.append(f"컷 {앞[0]['번호']}→{n}: {이름(k)}가 가는 방향이 뒤집힘")
            for k in d["인물"]:                # 화면 방향이 같아 보여도 실제로는 온 길을 되돌아가는 경우
                if k not in c["길"] or k not in 앞[0]["길"] or any(q["길"][k][0].get("따라") for q in (앞[0], c)): continue
                a, b = (np.array(상태(q, k, q["길이"])[0][:2]) - 상태(q, k, 0)[0][:2] for q in (앞[0], c))
                if min(np.hypot(*a), np.hypot(*b)) > 1 and a @ b / np.hypot(*a) / np.hypot(*b) < -.6: 볼.append(f"컷 {앞[0]['번호']}→{n}: {이름(k)}가 온 길을 거꾸로 감")
        앞 = (c, 순간)
    a, b = 물리검사(d, 컷들); 고칠 += a; 볼 += b
    볼 += 가림검사(d, 컷들, 줄거리)
    for x in 고칠: print("[고칠 것]", x)
    for x in 볼: print("[확인]", x)
    print(f"미리보기 검사: 고칠 것 {len(고칠)}개, 확인할 것 {len(볼)}개"); return bool(고칠)

def 모음(컷들):                              # 컷마다 처음·가운데·끝 세 순간
    w, h = 400, 225; 줄 = []
    for c in 컷들:
        R = Image.new("RGB", (w * 3 + 8, h + 4), "white"); p = 폴더 / f"컷{c['번호']:02d}.mp4"
        for i, t in enumerate((0, c["길이"] / 2, c["길이"] - .12)): b = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{t:.2f}", "-i", str(p), "-frames:v", "1", "-f", "image2pipe", "-c:v", "png", "-"], capture_output=True).stdout; R.paste(Image.open(io.BytesIO(b)).resize((w, h)), (i * (w + 4), 0))
        줄.append(R)
    for 쪽 in range(0, len(줄), 7): L = 줄[쪽:쪽 + 7]; im = Image.new("RGB", (L[0].width, sum(r.height for r in L)), "white"); [im.paste(r, (0, i * r.height)) for i, r in enumerate(L)]; im.save(폴더 / f"모음_{쪽 // 7 + 1}.jpg", quality=88)

if __name__ == "__main__":
    d, 줄거리 = 읽기(); 컷들 = 풀기(d); 폴더.mkdir(parents=True, exist_ok=True); 문제 = 검사(d, 컷들, 줄거리)
    if sys.argv[1:] == ["검사"]: sys.exit(문제)
    시작, s = {}, 0
    for c in 컷들: 시작[c["번호"]] = s; s += c["길이"]
    빠르게 = "빠르게" in sys.argv; 고른 = {int(x) for x in sys.argv[1:] if x not in ("빠르게", "클링")} or set(시작); 할것 = [c for c in 컷들 if c["번호"] in 고른 or (not 클링판 and not (폴더 / f"컷{c['번호']:02d}.mp4").exists())]       # 클링 판은 고른 컷만(안 고르면 전부)
    with tempfile.TemporaryDirectory() as 임시:
        곳 = Path(임시) if 블렌더() and (클링판 or not 빠르게) else None
        if 곳: 블렌더로(d, 할것, 곳)
        with ProcessPoolExecutor(6) as ex: print("블렌더로" if 곳 else "블렌더 없이", "만든 컷:", *ex.map(컷만들기, [(d, c, 시작[c["번호"]], 줄거리[c["번호"]]["글"], 곳) for c in 할것]))
    if 클링판: print(f"08_컷_영상/프리비즈/ · 클링 바탕 영상 {len(할것)}개 (1280×720, 24fps, 글자 없음)"); sys.exit(문제)
    목록 = 폴더 / "목록.txt"; 목록.write_text("".join(f"file '컷{c['번호']:02d}.mp4'\n" for c in 컷들), encoding="utf-8"); 나감 = 작품 / "05_대본/전체_미리보기.mp4"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", str(목록), "-c", "copy", "-movflags", "+faststart", str(나감)], check=True); 목록.unlink(); 모음(컷들)
    print(f"05_대본/전체_미리보기.mp4 · 컷 {len(컷들)}개 · {s:g}초")
    if s > 30:                               # 길면 5컷씩 나눠 보여 준다. 사용자가 묶음마다 보고 고칠 컷을 말한다
        for 옛 in (작품 / "05_대본").glob("미리보기_컷*.mp4"): 옛.unlink()
        묶음 = [컷들[i:i + 5] for i in range(0, len(컷들), 5)]
        if len(묶음) > 1 and len(묶음[-1]) < 3: 끝 = 묶음.pop(); 묶음[-1] = 묶음[-1] + 끝      # 끝에 남은 한두 컷은 앞 묶음에 붙인다
        for q in 묶음:
            이름 = f"미리보기_컷{q[0]['번호']:02d}-{q[-1]['번호']:02d}.mp4"; 목록.write_text("".join(f"file '컷{c['번호']:02d}.mp4'\n" for c in q), encoding="utf-8")
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", str(목록), "-c", "copy", "-movflags", "+faststart", str(작품 / "05_대본" / 이름)], check=True); print(f"05_대본/{이름} · {sum(c['길이'] for c in q):g}초")
        목록.unlink()
    sys.exit(문제)
