# 컷 영상에 대사·자막·효과음·배경음악을 얹어 잇는 스크립트. 사용법: python 도구/합본.py 비교 [번호...] (아스트라와 클링을 위아래로) / 검수 (고른 컷만 이어 번호를 붙임) / 완성 (제목부터 엔딩까지)
import re, subprocess, sys, wave
import numpy as np
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
from 대본 import 대본읽기, 소리파일, 대사필터, 대사시작, 대사사이, 컷영상

작품 = Path(__file__).resolve().parent.parent; W, H, FPS, SR = 1920, 1080, 24, 48000
대본 = 대본읽기(); 컷목록 = {c["번호"]: (c["길이"], c.get("대사", []), c.get("효과음", [])) for c in 대본["컷"]}
제목길이, 원안길이, 입체길이 = 3.6, 1.9, 2.1
흰페이드, 디졸브, 검정페이드, 로고페이드, 로고유지, 로고폭 = 1.0, .1, .5, 1.0, 1.8, 684      # 정해진 편집 규격(초, 픽셀). 모든 작품에 똑같이 쓴다
n = lambda s: round(s * FPS)
db = lambda x: 10 ** (x / 20)

def 소리(p):
    r = subprocess.run(["ffmpeg", "-v", "error", "-i", str(p), *대사필터(p), "-f", "f32le", "-ar", str(SR), "-ac", "2", "-"], capture_output=True, check=True); return np.frombuffer(r.stdout, np.float32).reshape(-1, 2).copy()
def 맞춤(x, 목표, 최대=-1.0):              # 평균 크기를 목표(dB)로 맞추되 순간 최대치를 넘지 않게 한다
    r = np.sqrt((x ** 2).mean()) + 1e-9; x = x * db(목표) / r; m = db(최대); return np.where(np.abs(x) > m * .7, np.sign(x) * (m * .7 + m * .3 * np.tanh((np.abs(x) - m * .7) / (m * .3))), x)
def 가장자리(x, s=.06):
    k = min(int(s * SR), len(x) // 2); x = x.copy(); x[:k] *= np.linspace(0, 1, k)[:, None]; x[-k:] *= np.linspace(1, 0, k)[:, None]; return x
def 얹기(mix, x, s): i = int(s * SR); x = x[:len(mix) - i]; mix[i:i + len(x)] += x
def 찾기(폴더, 이름):
    for p in sorted((작품 / "07_소리" / 폴더).glob(f"{이름}.*")): return p
    raise FileNotFoundError(f"07_소리/{폴더}에 {이름} 파일이 없음")

파일이름 = lambda s: re.sub(r'[\\/:*?"<>|]', '', s).strip().replace(' ', '_')                     # 제목에서 파일 이름에 못 쓰는 글자만 뺀다
없는소리 = set()
def 있나(폴더, 이름):                       # 준비되지 않은 소리는 빼고 만든다
    if any((작품 / "07_소리" / 폴더).glob(f"{이름}.*")): return True
    없는소리.add(f"{폴더}/{이름}"); return False

효과 = {}
def 효과음(이름, 시작, 길이, 크기):          # 시작이 "정점-2.2"이면 가장 큰 소리가 나기 2.2초 전부터 쓴다
    if 이름 not in 효과:
        x = 소리(찾기("효과음", 이름)); e = np.convolve((x ** 2).mean(1)[::480], np.ones(50), "same"); 효과[이름] = x, float(np.argmax(e)) / 100
    x, 정점 = 효과[이름]
    if isinstance(시작, str): 시작 = max(정점 + float(시작[2:]), 0)
    x = x[int(시작 * SR):int((시작 + 길이) * SR)]; return 가장자리(맞춤(x, 크기, -12), .12 if 길이 > 2 else .03)

def 컷소리(mix, 시작표):                   # 대사와 효과음을 시간표에 놓고 자막 시간표를 돌려준다
    자막표 = []
    for c, (d, 대사, 효) in 컷목록.items():
        for e in [e for e in 효 if 있나("효과음", e["이름"])]: a = e.get("시작", 0); 얹기(mix, 효과음(e["이름"], e.get("파일시작", 0), min(e.get("길이", d), d - a), e["크기"]), 시작표[c] + a)
        s = 시작표[c] + 대사시작
        for 줄 in 대사:
            y = 맞춤(소리(소리파일(줄["파일"])), -19, -2); 얹기(mix, 가장자리(y, .01), s); L = len(y) / SR; 자막표.append((s, s + L + .25, 줄["글"])); s += L + 대사사이
        if 대사 and s - 대사사이 > 시작표[c] + d: sys.exit(f"컷 {c}: 대사가 컷보다 {s - 대사사이 - 시작표[c] - d:.2f}초 김. 대본.json의 길이를 늘리고 그 컷을 다시 만든다")
    return 자막표

try: 글꼴 = ImageFont.truetype("NotoSansKR-VF.ttf", 50); 글꼴.set_variation_by_axes([500])
except OSError: 글꼴 = ImageFont.truetype("malgunbd.ttf", 50)                  # Noto Sans KR이 없으면 맑은 고딕을 쓴다
def 자막(t):
    if 글꼴.getlength(t) > W * .9: print("  [알림] 자막이 화면보다 김:", t)
    im = Image.new("RGBA", (W, 120), (0, 0, 0, 0)); ImageDraw.Draw(im).text((W / 2, 60), t, font=글꼴, fill="white", anchor="mm", stroke_width=4, stroke_fill="black"); a = np.asarray(im).astype(np.float32); return a[..., :3], a[..., 3:] / 255

def 영상(c, 길이, 방식=None, 크기=(W, H)):
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-i", str(컷영상(c, 방식)), "-vf", f"scale={크기[0]}:{크기[1]}:in_color_matrix=bt709", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], stdout=subprocess.PIPE); f = None; 본 = 0
    for _ in range(n(길이)):
        b = p.stdout.read(크기[0] * 크기[1] * 3)
        if len(b) == 크기[0] * 크기[1] * 3: f = np.frombuffer(b, np.uint8).reshape(크기[1], 크기[0], 3); 본 += 1
        if f is None: sys.exit(f"컷 {c} 영상을 읽지 못함")
        yield f
    if 본 < n(길이): print(f"  [알림] 컷 {c} 영상이 {(n(길이) - 본) / FPS:.2f}초 짧아 마지막 화면을 멈춰 씀. 컷을 다시 만든다")
    p.stdout.close(); p.kill()

def 인코더(mix, 출력, 크기=(W, H)):
    tmp = 출력.with_suffix(".wav")
    with wave.open(str(tmp), "wb") as w: w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes((np.clip(mix, -1, 1) * 32767).astype("<i2").tobytes())
    return tmp, subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{크기[0]}x{크기[1]}", "-r", str(FPS), "-i", "-", "-i", str(tmp),
        "-vf", "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-c:v", "libx264", "-crf", "18", "-preset", "fast",
        "-af", "loudnorm=I=-16:TP=-1.5:LRA=11", "-ar", "48000", "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", str(출력)], stdin=subprocess.PIPE)

def 마무리(tmp, enc, 출력, 폰판=True):
    enc.stdin.close(); 실패 = enc.wait(); tmp.unlink()
    if 실패: sys.exit("영상 저장 실패")
    if not 폰판: print(출력.name); return
    폰 = 출력.with_name(출력.stem + "_휴대폰용.mp4"); subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(출력), "-vf", "scale=1280:-2", "-c:v", "libx264", "-crf", "26", "-preset", "fast", "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart", str(폰)], check=True); print(출력.name, "/", 폰.name); 없는소리 and print("[알림] 준비되지 않아 뺀 소리:", ", ".join(sorted(없는소리)))

def 자막얹기(v, T, 자막표, 그림, y0=int(H * .9) - 60):
    for s, e, t in 자막표:
        if s <= T < e: rgb, al = 그림[t]; v[y0:y0 + len(al)] = (v[y0:y0 + len(al)] * (1 - al) + rgb * al + .5).astype(np.uint8)
    return v

def 검수():
    t, 시작표 = 0, {}
    for c, (d, _, _) in 컷목록.items(): 시작표[c] = t; t += n(d) / FPS
    출력 = 작품 / "09_합본/컷_검수용.mp4"; mix = np.zeros((int(t * SR), 2), np.float32); 자막표 = 컷소리(mix, 시작표); 그림 = {g: 자막(g) for _, _, g in 자막표}; tmp, enc = 인코더(mix, 출력); 큰 = ImageFont.truetype("malgunbd.ttf", 44)
    for c, (d, _, _) in 컷목록.items():
        im = Image.new("RGB", (120, 64), "white"); ImageDraw.Draw(im).text((60, 32), f"컷 {c}", font=큰, fill="black", anchor="mm"); 표 = np.asarray(im)
        for i, v in enumerate(영상(c, d)): v = 자막얹기(v.copy(), 시작표[c] + i / FPS, 자막표, 그림); v[20:84, 20:140] = 표; enc.stdin.write(v.tobytes())
    마무리(tmp, enc, 출력); print("길이", round(t, 2)); [print(f"{s:6.2f} {e:6.2f} {g}") for s, e, g in 자막표]

def 비교(번호):                              # 같은 컷을 위(A 아스트라)와 아래(B 클링)에 놓고 같은 소리와 자막을 얹는다. 휴대폰에서 바로 볼 수 있게 세로로 쌓는다
    w, h, 띠 = 1080, 608, 60; 글 = ImageFont.truetype("malgunbd.ttf", 34); 컷들 = [c for c in 컷목록 if not 번호 or c in 번호]
    없는A = [c for c in 컷들 if not 컷영상(c, "아스트라").exists()]
    if 없는A: sys.exit(f"아스트라 컷이 없음: {없는A}")
    for c in [c for c in 컷목록 if c not in 컷들]: del 컷목록[c]
    t, 시작표 = 0, {}
    for c in 컷들: 시작표[c] = t; t += n(컷목록[c][0]) / FPS
    출력 = 작품 / f"09_합본/컷_비교{'_' + '_'.join(map(str, 컷들)) if 번호 else ''}.mp4"; mix = np.zeros((int(t * SR), 2), np.float32); 자막표 = 컷소리(mix, 시작표); tmp, enc = 인코더(mix, 출력, (w, (h + 띠) * 2))
    def 작은자막(g): rgb, al = 자막(g); a = np.asarray(Image.fromarray(np.concatenate([rgb, al * 255], 2).astype(np.uint8)).resize((w, 68), Image.LANCZOS)).astype(np.float32); return a[..., :3], a[..., 3:] / 255
    그림 = {g: 작은자막(g) for _, _, g in 자막표}; 얹 = lambda v, T: 자막얹기(v.copy(), T, 자막표, 그림, int(h * .9) - 34)
    def 이름띠(s): im = Image.new("RGB", (w, 띠), "white"); ImageDraw.Draw(im).text((16, 띠 / 2), s, font=글, fill="black", anchor="lm"); return np.asarray(im)
    for c in 컷들:
        d = 컷목록[c][0]; B = 컷영상(c, "클링").exists(); 확정 = (작품 / f"08_컷_영상/클링/원본/컷{c:02d}_확정.mp4").exists()
        위, 아래 = 이름띠(f"컷 {c}   A 아스트라"), 이름띠(f"컷 {c}   B 클링" + ("" if 확정 else " (초안이라 조금 흐림)" if B else " (만들지 못함)"))
        for i, (a, b) in enumerate(zip(영상(c, d, "아스트라", (w, h)), 영상(c, d, "클링", (w, h)) if B else [np.full((h, w, 3), 200, np.uint8)] * n(d))):
            T = 시작표[c] + i / FPS; enc.stdin.write(np.vstack([위, 얹(a, T), 아래, 얹(b, T)]).tobytes())
    마무리(tmp, enc, 출력, 폰판=False); print("길이", round(t, 2)); [print(f"{시작표[c]:6.2f}초부터 컷 {c}") for c in 컷들]

def 이미지(p):
    im = Image.open(p).convert("RGB"); k = max(W / im.width, H / im.height); im = im.resize((round(im.width * k), round(im.height * k)), Image.LANCZOS); x, y = (im.width - W) // 2, (im.height - H) // 2
    return np.asarray(im.crop((x, y, x + W, y + H))).astype(np.float32)

def 배경음악(mix, 시각):
    """시각은 ["컷18", -1]처럼 [기준, 더할 초]. 점은 [기준, 더할 초, 크기 변화 dB 또는 null(무음)]. 첫 점부터 마지막 점까지만 들린다."""
    for b in [b for b in 대본.get("배경음악", []) if 있나("배경음악", b["이름"])]:
        x = 맞춤(소리(찾기("배경음악", b["이름"])), b["크기"]); 놓 = 시각(b["자리"]); T = [시각(p) for p in b["점"]]; G = [0 if p[2] is None else db(p[2]) for p in b["점"]]; s = max(놓, T[0], 0)
        if any(q < p for p, q in zip(T, T[1:])): sys.exit(f"배경음악 {b['이름']}: 점의 시각 순서가 뒤바뀜 {[round(v, 2) for v in T]}")
        x = x[int((s - 놓) * SR):int((T[-1] - 놓) * SR)]; 얹기(mix, x * np.interp(np.arange(len(x)) / SR + s, T, G)[:, None], s)
        if 놓 + 0 > T[0] + .01: print(f"  [알림] 배경음악 {b['이름']}이 첫 점보다 {놓 - T[0]:.1f}초 늦게 시작함")
        if s + len(x) / SR < T[-1] - .2: print(f"  [알림] 배경음악 {b['이름']}이 {T[-1] - s - len(x) / SR:.1f}초 먼저 끝남")

def 완성():
    초안뿐 = [c["번호"] for c in 대본["컷"] if c.get("영상") == "클링" and not (작품 / f"08_컷_영상/클링/원본/컷{c['번호']:02d}_확정.mp4").exists()]
    if 초안뿐: sys.exit(f"클링 컷 가운데 1080p로 확정하지 않은 것이 있음: {초안뿐}")
    변환 = 대본["변환장면"]; 본편번호 = n(제목길이) + len(변환) * (n(원안길이) + n(입체길이)); 번호, 시작표 = 본편번호, {}
    for c, (d, _, _) in 컷목록.items(): 시작표[c] = 번호 / FPS; 번호 += n(d)
    끝번호 = 번호; 본편시작, 본편끝 = 본편번호 / FPS, 끝번호 / FPS; 전체 = 본편끝 + 로고페이드 + 로고유지
    기준 = {"처음": 0, "본편": 본편시작, "본편끝": 본편끝, "끝": 전체, **{f"컷{c}": s for c, s in 시작표.items()}}
    mix = np.zeros((int(전체 * SR), 2), np.float32); 자막표 = 컷소리(mix, 시작표); 배경음악(mix, lambda p: 기준[p[0]] + p[1])
    출력 = 작품 / f"09_합본/{파일이름(대본['제목'])}_완성초안.mp4"; tmp, enc = 인코더(mix, 출력); 그림 = {g: 자막(g) for _, _, g in 자막표}
    쓰기 = lambda f: enc.stdin.write(np.ascontiguousarray(f).tobytes()); 섞기 = lambda a, b, k: (a * (1 - k) + b * k + .5).astype(np.uint8)
    흰 = np.full((H, W, 3), 255, np.float32); 제목 = 이미지(작품 / "04_제목_화면/제목화면.png"); hf = n(흰페이드 / 2)
    for i in range(n(제목길이)): r = n(제목길이) - i; 쓰기(섞기(제목, 흰, 1 - r / hf) if r < hf else 제목.astype(np.uint8))
    for j, v0 in enumerate(변환):
        o = 이미지(작품 / f"04_제목_화면/원안화면/{v0['그림']}_원안.png"); z = max(n(디졸브), 1)
        for i in range(n(원안길이)): 쓰기(섞기(흰, o, i / hf) if j == 0 and i < hf else o.astype(np.uint8))
        for i, v in enumerate(영상(v0["컷"], 입체길이)): 쓰기(섞기(o, v.astype(np.float32), (i + 1) / (z + 1)) if i < z else v)
    번호 = 본편번호
    for c, (d, _, _) in 컷목록.items():
        for v in 영상(c, d):
            v = 자막얹기(v.copy(), 번호 / FPS, 자막표, 그림); r = 끝번호 - 번호
            if r <= n(검정페이드): v = (v * ((r - 1) / n(검정페이드))).astype(np.uint8)
            쓰기(v); 번호 += 1
    L = Image.open(작품 / "04_제목_화면/엔딩로고.png").convert("RGBA"); L = L.resize((로고폭, round(L.height * 로고폭 / L.width)), Image.LANCZOS)
    로고 = np.zeros((H, W, 3), np.float32); a = np.asarray(L).astype(np.float32); y, x = (H - L.height) // 2, (W - 로고폭) // 2; 로고[y:y + L.height, x:x + 로고폭] = a[..., :3] * a[..., 3:] / 255
    for i in range(n(로고페이드 + 로고유지)): 쓰기((로고 * min((i + 1) / n(로고페이드), 1)).astype(np.uint8))
    마무리(tmp, enc, 출력); print("본편", round(본편시작, 2), "~", round(본편끝, 2), "전체", round(전체, 2))

if __name__ == "__main__": {"비교": lambda: 비교([int(c) for c in sys.argv[2:]]), "검수": 검수, "완성": 완성}[sys.argv[1]]()
