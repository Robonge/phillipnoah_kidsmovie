# 배경판 위에 오린 조각(주인공, 소품)을 얹어 카메라·움직임·표정을 프레임마다 그리는 공용 모듈
import json, subprocess, sys
import cv2, numpy as np
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from 대본 import 대본읽기, 소리파일, 대사필터, 대사시작, 대사사이

W, H, FPS = 1920, 1080, 24
SW, SH = 2720, 1536            # 장면 이미지 크기. 모든 위치는 이 좌표로 적는다
K = W / SW                     # 장면 좌표 → 화면 배율(카메라 1배일 때)
작품 = Path(__file__).resolve().parent.parent
재료 = 작품 / "06_컷_재료"
판, 추가, 얼굴 = 재료 / "배경판", 재료 / "추가장면", 재료 / "표정"

def 읽기(p, 알파=False):
    return cv2.imdecode(np.fromfile(str(p), np.uint8), cv2.IMREAD_UNCHANGED if 알파 else cv2.IMREAD_COLOR)

sn = lambda t, p, ph=0.0: float(np.sin(2 * np.pi * (t / p + ph)))
def 사이(t, a, b):              # a초~b초 사이를 0→1로 부드럽게
    x = min(max((t - a) / (b - a), 0.0), 1.0); return x * x * (3 - 2 * x)
def 나감(t, a, b):              # 빠르게 출발해 천천히 멈춘다
    x = min(max((t - a) / (b - a), 0.0), 1.0); return 1 - (1 - x) ** 3
섞 = lambda a, b, k: a + (b - a) * k

class 조각:
    """투명 그림 한 장. 화면배율은 이 조각이 화면에 그려질 때의 가장 큰 배율(장면 좌표 기준)."""
    def __init__(s, 그림, 화면배율=1.0, 색=(1, 1, 1), 원크기=1.0):
        a = 그림 if isinstance(그림, np.ndarray) else 읽기(재료 / "조각" / f"{그림}.png", True)
        s.w, s.h = a.shape[1] * 원크기, a.shape[0] * 원크기      # 장면 좌표에서의 크기
        k = min(화면배율 * K * 원크기 * 1.1, 1.5); s.k = k / 원크기                  # 조각 픽셀 / 장면 좌표
        a = cv2.resize(a, None, fx=k, fy=k, interpolation=cv2.INTER_AREA if k < 1 else cv2.INTER_CUBIC).astype(np.float32)
        p = s.p = int(70 * s.k) + 2; a = cv2.copyMakeBorder(a, p, p, p, p, cv2.BORDER_CONSTANT, value=(0, 0, 0, 0))
        al = a[..., 3:] / 255; s.rgb = a[..., :3] * np.float32(색) * al; s.al = al[..., 0]
        s.그 = cv2.GaussianBlur(s.al, (0, 0), max(13 * s.k, .5))

class 화면:
    def __init__(s, 배경, 확대=1.0, 중심=(SW / 2, SH / 2), 위여유=0):
        """배경은 배경준비()로 만든 그림. 확대와 중심이 카메라다. 중심은 화면 밖이 보이지 않게 막는다."""
        hw, hh = W / 2 / K / 확대, H / 2 / K / 확대
        s.z, s.u = 확대 * K, (min(max(중심[0], hw), SW - hw), min(max(중심[1], hh - 위여유), SH - hh))
        img, k = 배경; m = s.z / k
        M = np.float32([[m, 0, W / 2 - s.u[0] * s.z], [0, m, H / 2 - s.u[1] * s.z]])
        s.M = M; s.f = cv2.warpAffine(img, M, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT).astype(np.float32)
    def 자리(s, x, y): return (x - s.u[0]) * s.z + W / 2, (y - s.u[1]) * s.z + H / 2
    def _입히기(s, L, M, 그림자):
        h, w = L.al.shape; c = M @ np.float32([[0, w, w, 0], [0, 0, h, h], [1, 1, 1, 1]])
        x0, y0 = int(max(c[0].min() - 2, 0)), int(max(c[1].min() - 2, 0)); x1, y1 = int(min(c[0].max() + 2, W)), int(min(c[1].max() + 2, H))
        if x1 <= x0 or y1 <= y0: return
        N = M.copy(); N[0, 2] -= x0; N[1, 2] -= y0; r = s.f[y0:y1, x0:x1]; g = (x1 - x0, y1 - y0)
        if 그림자 is not None: r *= 1 - 그림자 * cv2.warpAffine(L.그, N, g, flags=cv2.INTER_LINEAR)[..., None]
        else:
            al = cv2.warpAffine(L.al, N, g, flags=cv2.INTER_LINEAR)[..., None]; r *= 1 - al * s.투명; r += cv2.warpAffine(L.rgb, N, g, flags=cv2.INTER_LINEAR) * s.투명
    def 놓기(s, L, x, y, 크기=1.0, 회전=0.0, 가로=1.0, 세로=1.0, 축=(.5, .5), 그림자=.34, 높이=1.0, 투명=1.0):
        """x, y는 축이 놓일 장면 좌표. 축 (.5, 1)은 조각 아래 가운데. 높이가 클수록 그림자가 멀어진다."""
        px, py = L.p + 축[0] * L.w * L.k, L.p + 축[1] * L.h * L.k; a = np.deg2rad(회전); q = 크기 * s.z / L.k
        A = np.float32([[np.cos(a), -np.sin(a)], [np.sin(a), np.cos(a)]]) @ np.diag(np.float32([q * 가로, q * 세로]))
        cx, cy = s.자리(x, y); s.투명 = 투명
        def M(dx, dy): return np.column_stack([A, [cx + dx - A[0] @ [px, py], cy + dy - A[1] @ [px, py]]]).astype(np.float32)
        if 그림자: s._입히기(L, M(22 * 높이 * s.z, 26 * 높이 * s.z), 그림자 * 투명)
        s._입히기(L, M(0, 0), None)
    def 빛(s, x, y, 반지름, 세기, 색=(90, 170, 255)):      # 둥글게 번지는 빛. 색은 BGR
        cx, cy = s.자리(x, y); r = 반지름 * s.z; x0, x1, y0, y1 = int(max(cx - r, 0)), int(min(cx + r, W)), int(max(cy - r, 0)), int(min(cy + r, H))
        if x1 <= x0 or y1 <= y0 or 세기 <= 0: return
        yy, xx = np.ogrid[y0:y1, x0:x1]; g = np.clip(1 - ((xx - cx) ** 2 + (yy - cy) ** 2) / r ** 2, 0, 1)[..., None] ** 2 * 세기
        q = s.f[y0:y1, x0:x1]; q += (255 - q) * g * (np.float32(색) / 255)
    def 끝(s): return np.clip(s.f, 0, 255).astype(np.uint8)

def 배경준비(그림, 최대확대=1.1, 색=None):
    a = 그림 if isinstance(그림, np.ndarray) else 읽기(그림); k = min(K * 최대확대 * 1.05, 1.4)
    b = cv2.resize(a, None, fx=k, fy=k, interpolation=cv2.INTER_AREA if k < 1 else cv2.INTER_CUBIC)
    if 색: b = np.clip(b * np.float32(색), 0, 255).astype(np.uint8)
    return b, k

def 물결(배경, t, 진폭=10, 파장=620, 속도=1.5):              # 천과 리본이 바람에 출렁인다
    b, k = 배경; h, w = b.shape[:2]; y, x = np.mgrid[0:h, 0:w].astype(np.float32); a = 진폭 * k; q = 2 * np.pi / (파장 * k)
    return cv2.remap(b, x + a * np.sin(q * x * .6 + q * y * .4 - 2 * np.pi * t * 속도 * .6).astype(np.float32), y + a * np.sin(q * x - 2 * np.pi * t * 속도).astype(np.float32), cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT), k

def 노란실(a):                                          # 주변 천보다 뚜렷하게 노란 곳
    f = a.astype(np.float32); y = np.minimum(f[..., 1], f[..., 2]) - f[..., 0]; 둘레 = cv2.resize(cv2.medianBlur(np.clip(cv2.resize(y, None, fx=.25, fy=.25, interpolation=cv2.INTER_AREA) + 128, 0, 255).astype(np.uint8), 31), (a.shape[1], a.shape[0])).astype(np.float32) - 128
    return ((y - 둘레 > 30) & (f[..., 2] > 130)).astype(np.uint8)

def 별찾기(그림):                                          # 자수 별의 (중심 x, 중심 y, 크기). 막대나 천 끝처럼 별 모양이 아닌 것은 뺀다
    a = 읽기(그림); f = a.astype(int); m = cv2.morphologyEx((노란실(a) & (f[..., 2] - f[..., 1] < 48)).astype(np.uint8), cv2.MORPH_CLOSE, np.ones((11, 11), np.uint8)); n, _, st, _ = cv2.connectedComponentsWithStats(m); 결과 = []
    for x, y, w, h, s in st[1:]:
        if 24 < min(w, h) and max(w, h) < 240 and .45 < w / h < 2.3 and .12 < s / (w * h) < .75 and s > 160: 결과.append((x + w / 2, y + h / 2, float(max(w, h))))
    return 결과

def 별판(그림, k, 별들, 달=None, 마스크=None):                        # 밤에도 어두워지지 않을 별(번호)과 달(255)의 자리. 배경준비()와 같은 배율 k로 만든다
    a = 읽기(그림); f = a.astype(int); m = (노란실(a) & (f[..., 2] - f[..., 1] < 55)) if 마스크 is None else 마스크; 번호 = np.zeros(m.shape, np.uint8)
    for n, (x, y, r) in enumerate(별들[:250]):
        x0, x1, y0, y1 = [max(int(q), 0) for q in (x - r * .6, x + r * .6, y - r * .6, y + r * .6)]; 번호[y0:y1, x0:x1][m[y0:y1, x0:x1] > 0] = n + 1
    if 달: yy, xx = np.ogrid[:m.shape[0], :m.shape[1]]; 번호[(a[..., 2].astype(int) - a[..., 0] > 55) & ((xx - 달[0]) ** 2 + (yy - 달[1]) ** 2 < 달[2] ** 2)] = 255
    return cv2.resize(번호, None, fx=k, fy=k, interpolation=cv2.INTER_NEAREST)

def 별빛(s, 별들, t, 켜짐=None, 세기=.75):                  # 별마다 다른 박자로 반짝인다. 켜짐(i)은 그 별이 켜지는 시각
    for i, (x, y, r) in enumerate(별들):
        k = 1.0 if 켜짐 is None else 사이(t, 켜짐(i), 켜짐(i) + .35)
        pop = 0 if 켜짐 is None else max(0, 1 - abs(t - 켜짐(i) - .3) / .3) * .6
        s.빛(x, y, min(r, 52) * (1.0 + pop), k * (세기 * (.45 + .35 * sn(t, 1.3 + (i * 37 % 10) / 9, i * .37)) + pop), (150, 225, 255))

def 말(이름, 시작=대사시작):                             # 대사 소리 크기(0~1)를 시각 함수로 돌려준다. 말할 때 몸이 같이 움직인다
    p = 소리파일(이름)
    x = np.frombuffer(subprocess.run(["ffmpeg", "-v", "error", "-i", str(p), *대사필터(p), "-f", "f32le", "-ar", "24000", "-ac", "1", "-"], capture_output=True, check=True).stdout, np.float32)
    n = 24000 // FPS; e = np.sqrt((x[:len(x) // n * n].reshape(-1, n) ** 2).mean(1)); e = np.convolve(e / (e.max() + 1e-9), [.25, .5, .25], "same")
    길이 = len(x) / 24000
    if p.parent.name == "임시무음": e = np.abs(np.sin(np.arange(len(e)) * .55)) * .8                # 소리가 아직 없어도 말하는 동안 몸이 움직이게 한다
    f = lambda t: float(np.interp(t - 시작, np.arange(len(e)) / FPS, e, 0, 0)); f.시작, f.끝 = 시작, 시작 + 길이; return f

def 대사(컷):                                             # 그 컷의 대사를 순서대로 말() 함수 목록으로. 합본에서 들릴 시각과 같다
    목록, s = [], 대사시작
    for 줄 in 컷표[컷].get("대사", []): m = 말(줄["파일"], s); 목록.append(m); s = m.끝 + 대사사이
    return 목록

def 저장(경로, 길이, 그리기):
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
        "-vf", "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
        "-c:v", "libx264", "-crf", "16", "-preset", "fast", str(경로)], stdin=subprocess.PIPE)
    for i in range(round(길이 * FPS)): p.stdin.write(그리기(i / FPS).tobytes())
    p.stdin.close()
    if p.wait(): raise RuntimeError(f"{경로} 저장 실패")

# ---- 여러 작품에서 되풀이해 쓰는 움직임 ----

컷표 = {c["번호"]: c for c in 대본읽기()["컷"]}

def 떠다님(t, 폭=24, 주기=2.7):     # 위아래 높이와 몸이 눌렸다 펴지는 정도. y, 가로, 세로를 돌려준다
    s = sn(t, 주기); return -폭 * s, 1 - .018 * s, 1 + .022 * s

def 표정들(*이름, 배율=1.0, 색=(1, 1, 1), 원크기=1.0):      # 표정마다 조금씩 다른 몸 폭을 첫 표정에 맞춘다
    폭 = {n: 읽기(재료 / "조각" / f"{n}.png", True).shape[1] for n in 이름}; return {n: 조각(n, 배율, 색, 원크기 * 폭[이름[0]] / 폭[n]) for n in 이름}

def 인물(v, 얼, 이름, x, y, 크기, 회전=0, 가로=1, 세로=1, 소리=0, **k):
    """표정 이름이 (앞, 뒤, 비율)이면 비율이 .5를 넘는 순간 한 프레임에 바꾼다(서서히 섞으면 입과 윤곽이 두 겹으로 비친다). 말소리가 크면 몸이 통통 튄다."""
    a = dict(크기=크기, 회전=회전, 가로=가로 * (1 + .02 * 소리), 세로=세로 * (1 - .03 * 소리)); a.update(k); y -= 10 * 소리
    if isinstance(이름, tuple): 이름 = 이름[0] if 이름[2] < .5 else 이름[1]
    v.놓기(얼[이름], x, y, **a)

def 덩어리나누기(이름):             # 한 장에 여러 개가 든 조각을 하나씩 나눈다 → [(조각 그림, 중심 x, 중심 y)]
    a = 읽기(재료 / "조각" / f"{이름}.png", True); X, Y, _, _ = json.loads((재료 / "조각위치.json").read_text(encoding="utf-8"))[이름]
    n, lab, st, _ = cv2.connectedComponentsWithStats((a[..., 3] > 20).astype(np.uint8)); 결과 = []
    for i in range(1, n):
        x, y, w, h, s = st[i]
        if s < 2000: continue
        c = a[y:y + h, x:x + w].copy(); c[..., 3][lab[y:y + h, x:x + w] != i] = 0; 결과.append((c, X + x + w / 2, Y + y + h / 2))
    return 결과

def 얼굴바꾸기(앞그림, 뒤그림, 중심, 반지름, 배율, 여유=1.5):
    """배경에 그려진 큰 얼굴(나무, 달)의 표정을 얼굴 둘레만 바꾼다. 비율(0~1)을 주면 배경을 돌려주는 함수. .5에서 한 번에 바뀐다."""
    b0, b1 = 배경준비(앞그림, 배율), 배경준비(뒤그림, 배율); h, w = b0[0].shape[:2]; yy, xx = np.mgrid[:h, :w]
    자리 = np.clip(여유 - np.hypot((xx / b0[1] - 중심[0]) / 반지름[0], (yy / b0[1] - 중심[1]) / 반지름[1]), 0, 1)[..., None].astype(np.float32); 뒤 = (b0[0] * (1 - 자리) + b1[0] * 자리).astype(np.uint8)
    return lambda q: (b0[0] if q < .5 else 뒤, b0[1])

def 바람선(v, t, 세기=1.0):          # 얇은 흰 바람 줄이 오른쪽으로 지나간다
    g = np.zeros((H // 2, W // 2), np.uint8)
    for i in range(9):
        속 = 1500 + i * 173 % 700; x = (i * 397 + t * 속) % (W // 2 + 900) - 500; y = 40 + i * 61 % (H // 2 - 70); L = 190 + i * 53 % 160
        p = np.array([[x + s * L, y + 13 * np.sin(s * 5 + i + t * 4)] for s in np.linspace(0, 1, 24)], np.int32); cv2.polylines(g, [p], False, 255, 2, cv2.LINE_AA)
    g = cv2.resize(cv2.GaussianBlur(g, (0, 0), 1.2), (W, H)).astype(np.float32)[..., None] / 255 * .55 * 세기; v.f += (255 - v.f) * g

def 밤하늘(v, 밤, 번호판, 켜짐, 달):  # 하늘을 어둡고 푸르게. 달(x, y, 반지름)과 켜진 별(켜짐[번호], 0~1)은 밝게 남긴다. 주인공을 얹기 전에 부른다
    표 = np.zeros(256, np.float32); 표[1:1 + len(켜짐)] = 켜짐; 표[255] = 1; 남 = cv2.warpAffine(표[번호판], v.M, (W, H), flags=cv2.INTER_LINEAR)[..., None]
    어둠 = np.float32([1 - .40 * 밤, 1 - .60 * 밤, 1 - .68 * 밤]); v.f *= 어둠 + (np.float32([.95, 1.08, 1.12]) - 어둠) * 남 * 밤
    v.빛(달[0], 달[1], 420, .16 * 밤, (110, 215, 255))

# ---- 실행 ----

def 실행(컷들, 파일):
    """컷들은 {번호: 함수}. 함수는 길이(초)를 받아 f(t) → 화면을 돌려준다.
    python 컷만들기.py 전부 / python 컷만들기.py 3 7 / python 컷만들기.py 미리보기 저장.png 3 7"""
    인자 = sys.argv[1:]
    if not 인자: sys.exit(실행.__doc__)
    if 인자[0] == "미리보기":
        줄 = []
        for c in map(int, 인자[2:]):
            d = 컷표[c]["길이"]; f = 컷들[c](d); r = [cv2.resize(f(d * q), (480, 270), interpolation=cv2.INTER_AREA) for q in (.04, .35, .65, .95)]
            for q, a in zip((.04, .35, .65, .95), r): cv2.putText(a, f"{c} {d * q:.1f}s", (8, 24), 0, .7, (0, 0, 255), 2)
            줄.append(np.hstack(r))
        cv2.imencode(".png", np.vstack(줄))[1].tofile(인자[1]); return
    번호 = sorted(컷들) if 인자[0] == "전부" else [int(c) for c in 인자]
    빠짐 = sorted(set(컷표) - set(컷들)) if 인자[0] == "전부" else [c for c in 번호 if c not in 컷들]
    if 빠짐: sys.exit(f"아직 코드를 쓰지 않은 컷: {빠짐}")
    if len(번호) == 1: c = 번호[0]; 저장(작품 / "08_컷_영상" / f"컷{c:02d}.mp4", 컷표[c]["길이"], 컷들[c](컷표[c]["길이"])); print("컷", c, flush=True); return
    with ThreadPoolExecutor(4) as ex: 결과 = list(ex.map(lambda c: (c, subprocess.run([sys.executable, str(파일), str(c)]).returncode), 번호))
    실패 = [c for c, r in 결과 if r]; print("실패한 컷", 실패) if 실패 else print("모두 저장"); sys.exit(bool(실패))
