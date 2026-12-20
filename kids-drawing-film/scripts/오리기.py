# 시트와 장면에서 주인공·소품을 투명 조각으로 오리는 스크립트. 사용법: python 도구/오리기.py [조각 이름...]
# 설정은 06_컷_재료/조각.json. 결과는 06_컷_재료/조각/, 자리는 조각위치.json, 눈으로 볼 판은 조각_모아보기.png
import json, sys
import cv2, numpy as np
from pathlib import Path

작품 = Path(__file__).resolve().parent.parent; 재료 = 작품 / "06_컷_재료"
읽기 = lambda p: cv2.imdecode(np.fromfile(str(작품 / p), np.uint8), 1)
def 쓰기(p, a): cv2.imencode(".png", a)[1].tofile(str(p))
원 = lambda n: cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (n, n))
def 채우기(m): cs, _ = cv2.findContours(m, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE); r = np.zeros_like(m); cv2.drawContours(r, cs, -1, 1, -1); return r
def 큰것(m, k): n, lab, st, _ = cv2.connectedComponentsWithStats(m); return n - 1, lab, st, 1 + np.argsort(-st[1:, 4])[:k]

def 시트(c):
    """한 가지 색 바탕 위에 떨어져 놓인 그림들을 바탕색과의 차이로 오린다. 이름은 왼쪽 위부터 읽는 순서."""
    a = 읽기(c["그림"]); 실 = cv2.cvtColor(cv2.GaussianBlur(a, (0, 0), 1.5).astype(np.float32) / 255, cv2.COLOR_BGR2LAB); h, w = a.shape[:2]
    테 = np.concatenate([실[:40].reshape(-1, 3), 실[-40:].reshape(-1, 3), 실[:, :40].reshape(-1, 3), 실[:, -40:].reshape(-1, 3)]); 바탕 = np.median(테, 0)
    d = np.sqrt((((실 - 바탕) * np.float32([c.get("밝기비중", .7), 1.6, 1.6])) ** 2).sum(2)); 기준 = c.get("기준") or max(float(np.percentile(np.sqrt((((테 - 바탕) * np.float32([.7, 1.6, 1.6])) ** 2).sum(1)), 99.5)) * 1.6, 12)
    빛 = cv2.GaussianBlur(a, (0, 0), 1.5).astype(np.float32); 색 = np.median(np.concatenate([빛[:40].reshape(-1, 3), 빛[-40:].reshape(-1, 3)]), 0); 비 = (빛 @ 색) / (색 @ 색)      # 그림자 = 바탕색을 그대로 어둡게 한 색
    어두운바탕 = 색.max() < 110; 그림자 = (비 < 1) & (비 > (0 if 어두운바탕 else .35)) & (np.linalg.norm(빛 - 비[..., None] * 색, axis=2) < 14); d[그림자] = 0
    m = cv2.morphologyEx(cv2.morphologyEx((d > 기준).astype(np.uint8), cv2.MORPH_OPEN, 원(9) if 어두운바탕 else 원(5)), cv2.MORPH_CLOSE, 원(15) if 어두운바탕 else 원(3)); 이름 = c["이름"]; n, lab, st, 큰 = 큰것(m, len(이름))
    if len(큰) < len(이름): raise SystemExit(f"{c['그림']}: {len(이름)}개를 찾아야 하는데 {len(큰)}개만 찾음. 시트를 다시 만들거나 '기준'을 바꾼다(지금 {기준:.0f})")
    if n > len(이름) and st[:, 4][1:].size and sorted(st[1:, 4])[-len(이름) - 1] > st[큰[-1], 4] * .2: print(f"  [알림] {c['그림']}: 이름보다 덩어리가 많음. 조각이 나뉘었는지 확인")
    줄높이 = np.median(st[큰, 3]); 순 = sorted(큰, key=lambda i: st[i, 1] + st[i, 3] / 2); 줄들 = [[순[0]]]
    for i in 순[1:]: 줄들[-1].append(i) if abs((st[i, 1] + st[i, 3] / 2) - (st[줄들[-1][0], 1] + st[줄들[-1][0], 3] / 2)) < 줄높이 * .5 else 줄들.append([i])
    결과 = {}
    for i, 이 in zip([i for 줄 in 줄들 for i in sorted(줄, key=lambda i: st[i, 0])], 이름):
        f = 채우기((lab == i).astype(np.uint8))
        if not 어두운바탕:                                   # 팔과 몸 사이처럼 바탕이 비치는 구멍은 뚫는다. 어두운 바탕은 눈과 구별되지 않아 메운 채로 둔다
            구멍 = cv2.morphologyEx(((f > 0) & (d <= 기준)).astype(np.uint8), cv2.MORPH_OPEN, 원(7)); kn, kl, ks, _ = cv2.connectedComponentsWithStats(구멍); f[cv2.dilate(np.isin(kl, [q for q in range(1, kn) if ks[q, 4] > 120]).astype(np.uint8), 원(5)) > 0] = 0
        al = cv2.GaussianBlur(cv2.erode(f, 원(5)).astype(np.float32), (0, 0), 1.4); x, y, ww, hh = [int(v) for v in st[i, :4]]; 그 = a.copy()
        if not 어두운바탕:                                   # 가장자리에 비친 바탕색을 뺀다(초록 바탕이면 가장자리의 초록 기운)
            c0 = int(색.argmax()); 둘 = [q for q in range(3) if q != c0]; 테두리 = (cv2.distanceTransform(f, cv2.DIST_L2, 5) < 12) & (cv2.dilate(f, 원(9)) > 0); 그[..., c0][테두리] = np.minimum(그[..., c0], 그[..., 둘].max(2))[테두리]
        결과[이] = (np.dstack([그, (al * 255).astype(np.uint8)])[y:y + hh, x:x + ww], [x, y, ww, hh])
    if c.get("같은몸", True) and len(이름) > 1:
        크 = np.array([r[1][2:] for r in 결과.values()]); 차 = (크.max(0) / 크.min(0) - 1).max()
        if 차 > .05: print(f"  [알림] {c['그림']}: 몸 크기가 {차:.0%} 다름. 표정을 바꿀 때 몸이 커졌다 작아진다")
    return 결과

def 차이(c):
    """장면에 놓인 소품을 배경판과의 차이로 오린다. 자리(좌표)가 그대로 남아 같은 곳에 되돌려 놓기 좋다."""
    a = 읽기(c["그림"]); H, W = a.shape[:2]; 여 = c.get("여유", 40); x0, y0, x1, y1 = c["상자"]; x0, y0, x1, y1 = max(x0 - 여, 0), max(y0 - 여, 0), min(x1 + 여, W), min(y1 + 여, H); k수 = c.get("조각수", 1)
    s = a[y0:y1, x0:x1]; h, w = s.shape[:2]; 반 = (w // 2, h // 2); q = cv2.resize(s, 반, interpolation=cv2.INTER_AREA); b = cv2.resize(읽기(c["판"])[y0:y1, x0:x1], 반, interpolation=cv2.INTER_AREA)
    d = np.abs(cv2.GaussianBlur(q, (0, 0), 2).astype(int) - cv2.GaussianBlur(b, (0, 0), 2)).sum(2); k = cv2.morphologyEx(cv2.morphologyEx((d > c.get("기준", 45)).astype(np.uint8), cv2.MORPH_CLOSE, 원(31)), cv2.MORPH_OPEN, 원(7))
    _, lab, _, 큰 = 큰것(k, k수); k = np.isin(lab, 큰).astype(np.uint8); m = np.full(q.shape[:2], cv2.GC_BGD, np.uint8)
    m[cv2.dilate(k, 원(15)) > 0] = cv2.GC_PR_BGD; m[k > 0] = cv2.GC_PR_FGD; m[cv2.erode(k, 원(41)) > 0] = cv2.GC_FGD
    cv2.grabCut(q, m, None, np.zeros((1, 65)), np.zeros((1, 65)), 5, cv2.GC_INIT_WITH_MASK); f = cv2.morphologyEx(cv2.morphologyEx(np.isin(m, (1, 3)).astype(np.uint8), cv2.MORPH_OPEN, 원(5)), cv2.MORPH_CLOSE, 원(9))
    _, lab, _, 큰 = 큰것(f, k수); al = cv2.GaussianBlur(cv2.resize(cv2.erode(채우기(np.isin(lab, 큰).astype(np.uint8)), 원(3)).astype(np.float32), (w, h)), (0, 0), 1.6)
    if c.get("뺄색"):                                       # 예: [{"색상": [15, 40], "채도": [90, 255]}, {"밝기": [0, 92]}] 처럼 HSV 범위에 드는 곳을 뺀다. 같이 딸려 온 이웃 물체나 햇살 사이의 천을 뺄 때 쓴다
        hsv = cv2.cvtColor(cv2.GaussianBlur(s, (0, 0), 1), cv2.COLOR_BGR2HSV); ok = np.ones(s.shape[:2], bool)
        for 범위 in c["뺄색"]: ok &= ~np.all([(hsv[..., "색상 채도 밝기".split().index(이름)] >= a0) & (hsv[..., "색상 채도 밝기".split().index(이름)] <= a1) for 이름, (a0, a1) in 범위.items()], axis=0)
        g = cv2.morphologyEx(cv2.morphologyEx(((al > .5) & ok).astype(np.uint8), cv2.MORPH_OPEN, 원(5)), cv2.MORPH_CLOSE, 원(9)); n, lab, st, _ = cv2.connectedComponentsWithStats(채우기(g)); 가장큼 = st[1:, 4].max(); al = np.minimum(al, cv2.GaussianBlur(np.isin(lab, [i for i in range(1, n) if st[i, 4] > max(300, 가장큼 * (.02 if k수 > 1 else .004))]).astype(np.float32), (0, 0), 1.4))
    ys, xs = np.where(al > .02); X0, X1, Y0, Y1 = int(xs.min()), int(xs.max()) + 1, int(ys.min()), int(ys.max()) + 1
    return {c["이름"]: (np.dstack([s, (np.clip(al, 0, 1) * 255).astype(np.uint8)])[Y0:Y1, X0:X1], [x0 + X0, y0 + Y0, X1 - X0, Y1 - Y0])}

def 동그라미(c):                                            # 공이나 손처럼 동그란 작은 것. 중심과 반지름으로 오린다
    x, y, r = c["중심"][0], c["중심"][1], c["반지름"]; R = r + 30; a = 읽기(c["그림"])[y - R:y + R, x - R:x + R]; yy, xx = np.mgrid[:2 * R, :2 * R]
    return {c["이름"]: (np.dstack([a, (np.clip(r - np.hypot(xx - R, yy - R) + .5, 0, 1) * 255).astype(np.uint8)]), [x - R, y - R, 2 * R, 2 * R])}

if __name__ == "__main__":
    고른 = set(sys.argv[1:]); 자리파일 = 재료 / "조각위치.json"; 자리 = json.loads(자리파일.read_text(encoding="utf-8")) if 자리파일.exists() else {}; 조각들 = []
    for c in json.loads((재료 / "조각.json").read_text(encoding="utf-8")):
        이름 = c["이름"] if isinstance(c["이름"], list) else [c["이름"]]
        if 고른 and not 고른 & set(이름): continue
        for n, (a, p) in {"시트": 시트, "차이": 차이, "동그라미": 동그라미}[c["방법"]](c).items(): 쓰기(재료 / f"조각/{n}.png", a); 자리[n] = p; 조각들.append((n, a)); print(n, p)
    자리파일.write_text(json.dumps(자리, ensure_ascii=False, indent=1), encoding="utf-8")
    from PIL import Image, ImageDraw, ImageFont                # 남은 바탕이 잘 보이게 자홍색 위에 올려 본다
    글꼴 = ImageFont.truetype("malgun.ttf", 24); 판 = Image.new("RGB", (4 * 500, 360 * ((len(조각들) + 3) // 4)), (255, 0, 200))
    for i, (n, a) in enumerate(조각들):
        t = Image.fromarray(cv2.cvtColor(a, cv2.COLOR_BGRA2RGBA)); t.thumbnail((480, 310)); x, y = i % 4 * 500 + 10, i // 4 * 360 + 40; 판.paste(t, (x, y), t); ImageDraw.Draw(판).text((x, y - 34), n, fill="white", font=글꼴)
    판.save(재료 / "조각_모아보기.png"); print("06_컷_재료/조각_모아보기.png 를 눈으로 확인한다")
